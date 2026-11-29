"""Voice messages as text, so every surface can read what was said.

A voice note, a round video or an audio file used to reach Claude as
`[voice: audio/ogg, 1.0 MB, 264s]` — it knew something was said and not what.
Now `chat_read` and `search` put the words under the message (docs/design.md §5.12).

Only on demand: a message is transcribed when a tool shows it to Claude, never
in the background, and at most PER_CALL new ones per call so a chat full of
voice notes still opens quickly. Each is transcribed once; the text is kept in
`transcripts.db` in the instance's folder. That file is a cache, not a record —
deleting it only means the next read transcribes again — so it is in no repo
and no backup.

Where the words come from, cheapest first:
1. Groq's Whisper, on its free tier (GROQ_API_KEY).
2. OpenAI (OPENAI_API_KEY), paid, about $0.003 a minute — only when Groq fails,
   and at most PAID_DAILY dollars a day per account (spend is counted in the
   same file). Groq has no cap here; its own free-tier limit is the cap.
A source whose key is missing is skipped. Telegram's own transcription is not
used: it needs Premium, which neither account has or plans to (2026-11-15).
"""

import logging
import os
import sqlite3
import time
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

DB = Path(os.getenv("MCP_DATA_DIR", "data")).resolve() / "transcripts.db"
PER_CALL = 3            # new transcriptions in one tool call
MAX_SECONDS = 30 * 60   # longer than this is not transcribed
PAID_DAILY = float(os.getenv("TRANSCRIBE_PAID_DAILY", "1.0"))  # dollars of OpenAI a day
PAID_PER_MINUTE = 0.003  # gpt-4o-mini-transcribe


def is_speech(msg) -> bool:
    return bool(msg.voice or msg.video_note or msg.audio)


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS transcripts (chat_id INTEGER, msg_id INTEGER, "
                "text TEXT, source TEXT, seconds INTEGER, at REAL, PRIMARY KEY (chat_id, msg_id))")
    con.execute("CREATE TABLE IF NOT EXISTS paid (day TEXT PRIMARY KEY, dollars REAL)")
    return con


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _paid_today() -> float:
    with _db() as con:
        row = con.execute("SELECT dollars FROM paid WHERE day=?", (_today(),)).fetchone()
    return row[0] if row else 0.0


def _pay(dollars: float) -> None:
    with _db() as con:
        con.execute("INSERT INTO paid VALUES (?, ?) ON CONFLICT(day) DO UPDATE SET "
                    "dollars = dollars + excluded.dollars", (_today(), dollars))


def _stem(word: str) -> str:
    """The word without its ending, near enough: two letters off, at least
    three and at most six kept. "книгой" -> "книг", "телефоном" -> "телефо"."""
    return word[:max(3, min(len(word) - 2, 6))]


def find(query: str, chat_id: int | None = None, limit: int = 30) -> list[tuple[int, int]]:
    """Transcribed voice messages whose words match the query, newest first.

    Telegram's own search never sees what was only spoken, so `search` and
    `chat_read(search=...)` add these. Every word must match, on its stem, so
    Russian endings do not matter ("книгой" finds "книга" and "книгу")."""
    words = [_stem(w) for w in query.lower().split() if w]
    if not words:
        return []
    sql, args = "SELECT chat_id, msg_id, text FROM transcripts", []
    if chat_id is not None:
        sql, args = sql + " WHERE chat_id=?", [chat_id]
    with _db() as con:
        rows = con.execute(sql + " ORDER BY msg_id DESC", args).fetchall()
    hits = [(a, b) for a, b, t in rows if all(w in t.lower() for w in words)]
    return hits[:limit]


def _cached(keys: list[tuple[int, int]]) -> dict:
    if not keys:
        return {}
    with _db() as con:
        rows = con.execute(
            "SELECT chat_id, msg_id, text FROM transcripts WHERE " +
            " OR ".join("(chat_id=? AND msg_id=?)" for _ in keys),
            [x for k in keys for x in k]).fetchall()
    return {(a, b): t for a, b, t in rows}


def _store(key, text: str, source: str, seconds: int) -> None:
    with _db() as con:
        con.execute("INSERT OR REPLACE INTO transcripts VALUES (?,?,?,?,?,?)",
                    (*key, text, source, seconds, time.time()))


async def _whisper(url: str, key: str, model: str, audio: bytes, name: str) -> str | None:
    async with httpx.AsyncClient(timeout=120) as h:
        r = await h.post(url, headers={"Authorization": f"Bearer {key}"},
                         data={"model": model}, files={"file": (name, audio)})
    r.raise_for_status()
    return (r.json().get("text") or "").strip() or None


async def _one(c, msg, secs: int) -> tuple[str, str] | str:
    """(text, source), or the reason there is none."""
    audio = await c.download_media(msg, file=bytes)
    name = "audio.ogg" if (msg.voice or not msg.file or not msg.file.ext) else "audio" + msg.file.ext
    if msg.video_note:
        name = "video.mp4"
    capped = False
    for source, url, env, model in (
        ("groq", "https://api.groq.com/openai/v1/audio/transcriptions", "GROQ_API_KEY", "whisper-large-v3"),
        ("openai", "https://api.openai.com/v1/audio/transcriptions", "OPENAI_API_KEY", "gpt-4o-mini-transcribe"),
    ):
        key = os.getenv(env)
        if not key:
            continue
        cost = max(secs, 1) / 60 * PAID_PER_MINUTE if source == "openai" else 0.0
        if cost and _paid_today() + cost > PAID_DAILY:
            capped = True
            continue
        try:
            text = await _whisper(url, key, model, audio, name)
            if cost:
                _pay(cost)
            if text:
                return text, source
        except Exception as e:
            logger.warning("%s transcription failed: %s", source, e)
    if capped:
        return (f"[not transcribed: the free service is busy and today's ${PAID_DAILY:g} "
                f"of paid transcription is spent; try again later or tomorrow]")
    return "[could not be transcribed]"


async def fill(c, msgs) -> dict:
    """{(chat_id, msg_id): transcript, or a note in brackets} for every speech message."""
    speech = [m for m in msgs if is_speech(m)]
    known = _cached([(m.chat_id, m.id) for m in speech])
    out, done = {}, 0
    for m in speech:
        key = (m.chat_id, m.id)
        secs = int(m.file.duration or 0) if m.file else 0
        if key in known:
            out[key] = known[key]
        elif secs > MAX_SECONDS:
            out[key] = f"[longer than {MAX_SECONDS // 60} minutes: not transcribed]"
        elif done >= PER_CALL:
            out[key] = "[not transcribed yet: read again to transcribe it]"
        else:
            done += 1
            got = await _one(c, m, secs)
            if isinstance(got, tuple):
                _store(key, got[0], got[1], secs)
                out[key] = got[0]
            else:
                out[key] = got
    return out
