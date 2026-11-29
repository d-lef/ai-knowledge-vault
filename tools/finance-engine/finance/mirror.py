"""A copy of Zenmoney, kept by `POST /v8/diff/`, in a file of its own.

It is a cache. Zenmoney is the ledger, and deleting the file costs one full
pull (a few MB and a few seconds). That is why its tables are made here on
first use rather than by a migration: there is nothing in them to carry
forward. Keep it apart from any database that holds records of your own.

What Zenmoney's API is like:
- one endpoint; you send the `serverTimestamp` of your last answer and get what
  changed since, with a new one to keep;
- timestamps are seconds, and a client clock that is far off is refused;
- a deletion arrives either as `deleted: true` on a transaction or as an entry
  in `deletion`, and both have to be handled;
- a transaction missing any property is refused: send whole objects.
"""

import json
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path

from finance import config

API = "https://api.zenmoney.ru/v8/diff/"

# What is kept. Companies (1,700 banks), countries, reminders and Zenmoney's
# own budgets are not: nothing reads them, and the plan is ours.
KEPT = ("instrument", "user", "account", "tag", "merchant")

# A read is served from the copy if it was refreshed this recently.
FRESH_FOR = 10 * 60


class ZenError(Exception):
    """Zenmoney could not be read. The message is fit to show the user."""


def _token() -> str:
    token = getattr(config, "ZENMONEY_TOKEN", None)
    if not token:
        raise ZenError("There is no Zenmoney token. ZENMONEY_TOKEN is not set — "
                       "get one at https://zerro.app/token.")
    return token


def _post(body: dict) -> dict:
    req = urllib.request.Request(
        API, data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {_token()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            answer = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise ZenError("Zenmoney refused the token (401). It has expired or been revoked — "
                           "get a new one at https://zerro.app/token and set it as "
                           "ZENMONEY_TOKEN.") from e
        raise ZenError(f"Zenmoney answered {e.code}: {e.read()[:200].decode('utf-8', 'replace')}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ZenError(f"Zenmoney could not be reached: {e}") from e
    # A refused request comes back as 200 or 400 with an `error` object.
    if isinstance(answer, dict) and answer.get("error"):
        raise ZenError(f"Zenmoney refused the request: {answer['error'].get('message') or answer['error']}")
    return answer


def path() -> Path:
    return Path(config.FINANCE_DB)


def connect() -> sqlite3.Connection:
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS fin_entity (
            kind    TEXT NOT NULL,
            id      TEXT NOT NULL,
            data    TEXT NOT NULL,
            PRIMARY KEY (kind, id)
        );
        CREATE TABLE IF NOT EXISTS fin_tx (
            id                 TEXT PRIMARY KEY,
            date               TEXT NOT NULL,
            deleted            INTEGER NOT NULL DEFAULT 0,
            hold               INTEGER,
            outcome            REAL NOT NULL DEFAULT 0,
            outcome_account    TEXT,
            outcome_instrument INTEGER,
            income             REAL NOT NULL DEFAULT 0,
            income_account     TEXT,
            income_instrument  INTEGER,
            tag                TEXT,
            payee              TEXT,
            comment            TEXT,
            created            INTEGER,
            changed            INTEGER,
            data               TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_fin_tx_date ON fin_tx(date);
        CREATE TABLE IF NOT EXISTS fin_state (key TEXT PRIMARY KEY, value TEXT);
    """)
    return conn


def _state(conn, key: str, default=None):
    row = conn.execute("SELECT value FROM fin_state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def _set_state(conn, key: str, value) -> None:
    conn.execute("INSERT OR REPLACE INTO fin_state (key, value) VALUES (?, ?)", (key, str(value)))


def apply(conn, answer: dict) -> dict:
    """Write one answer from Zenmoney into the copy. Returns what changed, by kind."""
    changed = {}
    for kind in KEPT:
        rows = answer.get(kind) or []
        for e in rows:
            conn.execute("INSERT OR REPLACE INTO fin_entity (kind, id, data) VALUES (?, ?, ?)",
                         (kind, str(e["id"]), json.dumps(e, ensure_ascii=False)))
        if rows:
            changed[kind] = len(rows)
    txs = answer.get("transaction") or []
    for t in txs:
        tags = t.get("tag") or []
        conn.execute(
            "INSERT OR REPLACE INTO fin_tx (id, date, deleted, hold, outcome, outcome_account, "
            "outcome_instrument, income, income_account, income_instrument, tag, payee, comment, "
            "created, changed, data) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (t["id"], t["date"], int(bool(t.get("deleted"))),
             None if t.get("hold") is None else int(bool(t["hold"])),
             t.get("outcome") or 0, t.get("outcomeAccount"), t.get("outcomeInstrument"),
             t.get("income") or 0, t.get("incomeAccount"), t.get("incomeInstrument"),
             tags[0] if tags else None, t.get("payee"), t.get("comment"),
             t.get("created"), t.get("changed"), json.dumps(t, ensure_ascii=False)))
    if txs:
        changed["transaction"] = len(txs)
    for d in answer.get("deletion") or []:
        if d.get("object") == "transaction":
            conn.execute("DELETE FROM fin_tx WHERE id = ?", (str(d["id"]),))
        elif d.get("object") in KEPT:
            conn.execute("DELETE FROM fin_entity WHERE kind = ? AND id = ?",
                         (d["object"], str(d["id"])))
    if answer.get("deletion"):
        changed["deletion"] = len(answer["deletion"])
    return changed


def sync(full: bool = False) -> dict:
    """Bring the copy up to date. Raises ZenError; the copy is left as it was."""
    conn = connect()
    try:
        since = 0 if full else int(_state(conn, "server_timestamp", 0) or 0)
        answer = _post({"currentClientTimestamp": int(time.time()), "serverTimestamp": since})
        conn.execute("BEGIN IMMEDIATE")
        if since == 0:
            conn.execute("DELETE FROM fin_entity")
            conn.execute("DELETE FROM fin_tx")
        changed = apply(conn, answer)
        _set_state(conn, "server_timestamp", answer["serverTimestamp"])
        _set_state(conn, "synced_at", int(time.time()))
        conn.commit()
        return changed
    finally:
        conn.close()


def write(transactions: list) -> dict:
    """Send entries to Zenmoney, and take in what it says is there now.

    Zenmoney wants every property of a transaction, and refuses a partial one.
    It also rewrites some of what it is sent — two entries
    that look like the halves of a transfer are merged into one — so what was
    stored is read back, not assumed.
    """
    conn = connect()
    try:
        since = int(_state(conn, "server_timestamp", 0) or 0)
        now = int(time.time())
        for t in transactions:
            t["changed"] = now
        answer = _post({"currentClientTimestamp": now, "serverTimestamp": since, "transaction": transactions})
        conn.execute("BEGIN IMMEDIATE")
        changed = apply(conn, answer)
        _set_state(conn, "server_timestamp", answer["serverTimestamp"])
        _set_state(conn, "synced_at", int(time.time()))
        conn.commit()
        return changed
    finally:
        conn.close()


def clear_missed(today: str) -> int:
    """Take what is overdue off Zenmoney's *Missed* list. Returns how many.

    Zenmoney plans ahead (your reminders, and its forecasts of pay, rent, a
    conversion) and shows whatever was planned for a day that has passed as
    missed until a transaction is tied to it. An entry written through the
    API is not tied to anything, so the list only ever grows. The budget is
    the plan file's, not Zenmoney's, so a plan of its own that the day has
    overtaken is marked as skipped. What is still ahead is left alone.
    """
    now = int(time.time())
    answer = _post({"currentClientTimestamp": now, "serverTimestamp": 0, "forceFetch": ["reminderMarker"]})
    overdue = [m for m in answer.get("reminderMarker") or [] if m.get("state") == "planned" and m["date"] < today]
    if overdue:
        _post({"currentClientTimestamp": now, "serverTimestamp": answer["serverTimestamp"],
               "reminderMarker": [{**m, "state": "deleted", "changed": now} for m in overdue]})
    return len(overdue)


def clear_decided() -> int:
    """Take every entry that has a category off Zenmoney's *New* list. Returns how many.

    The list is where you look for what nobody has decided. Zenmoney's own
    bank sync often brings entries in with a category already chosen and
    leaves each one under *New*. So whatever has a category, or is a
    transfer, on any account, is marked as viewed. The copy must be fresh
    when this is called.
    """
    conn = connect()
    try:
        rows = [json.loads(d) for (d,) in conn.execute("SELECT data FROM fin_tx WHERE deleted = 0")]
    finally:
        conn.close()
    decided = [t for t in rows if not t.get("viewed") and (t.get("tag") or t["incomeAccount"] != t["outcomeAccount"])]
    for t in decided:
        t["viewed"] = True
    for i in range(0, len(decided), 150):
        write(decided[i:i + 150])
    return len(decided)


def refresh() -> str:
    """Make the copy fresh enough to read, and say so when it is not.

    Returns "" when the copy is current, otherwise one sentence for the top of
    the answer. A read never fails because Zenmoney is unreachable: it answers
    from what it has and says how old that is.
    """
    conn = connect()
    synced_at = int(_state(conn, "synced_at", 0) or 0)
    conn.close()
    if time.time() - synced_at < FRESH_FOR:
        return ""
    try:
        sync()
        return ""
    except ZenError as e:
        if not synced_at:
            raise
        age = (time.time() - synced_at) / 3600
        how_old = f"{age * 60:.0f} minutes" if age < 1 else (f"{age:.0f} hours" if age < 48 else f"{age / 24:.0f} days")
        return f"[These numbers are {how_old} old: {e}]"
