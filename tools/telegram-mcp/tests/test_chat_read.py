"""chat_read end to end against a fake Telegram: which messages are unread,
unread_only, and that reading never acknowledges anything (docs/design.md §5.13).

Run with the project's virtualenv: python tests/test_chat_read.py
"""

import asyncio
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from telethon import functions, types  # noqa: E402

import tg  # noqa: E402

PEER = types.PeerUser(1)
T0 = datetime(2026, 11, 19, 10, 0, tzinfo=timezone.utc)


def msg(i, out=False, topic=None):
    reply = types.MessageReplyHeader(reply_to_msg_id=topic, forum_topic=True) if topic else None
    return types.Message(id=i, peer_id=PEER, date=T0 + timedelta(minutes=i), message=f"text {i}",
                         out=out, reply_to=reply)


class FakeTelegram:
    """Answers what chat_read asks; refuses anything that would mark a read."""

    def __init__(self, msgs, read_up_to, unread_count, unread_mark=False):
        self.msgs = sorted(msgs, key=lambda m: m.id, reverse=True)
        self.dialog = types.Dialog(
            peer=PEER, top_message=self.msgs[0].id, read_inbox_max_id=read_up_to,
            read_outbox_max_id=0, unread_count=unread_count, unread_mentions_count=0,
            unread_reactions_count=0, notify_settings=types.PeerNotifySettings(),
            unread_mark=unread_mark)

    async def __call__(self, req):
        if isinstance(req, functions.messages.GetPeerDialogsRequest):
            return SimpleNamespace(dialogs=[self.dialog])
        raise AssertionError(f"chat_read must not send {type(req).__name__}")

    async def get_input_entity(self, entity):
        return types.InputPeerUser(1, 0)

    def _pick(self, min_id=0, offset_id=0):
        return [m for m in self.msgs if m.id > min_id and (not offset_id or m.id < offset_id)]

    async def get_messages(self, entity, limit=20, offset_id=0, min_id=0, **_):
        return self._pick(min_id, offset_id)[:limit]

    async def iter_messages(self, entity, min_id=0, offset_id=0, reverse=False, limit=None, **_):
        found = self._pick(min_id, offset_id)
        for m in (found[::-1] if reverse else found)[:limit]:
            yield m

    async def send_read_acknowledge(self, *a, **k):
        raise AssertionError("chat_read must not mark anything read")


def wire(fake):
    async def client():
        return fake

    async def resolve(raw):
        return types.User(id=1, first_name="Someone")

    async def none(*a, **k):
        return []

    tg.client, tg._resolve, tg._topics, tg._scheduled = client, resolve, none, none


def lines(text):
    return [l for l in text.splitlines() if l.startswith("#") or "unread" in l.lower()]


async def test_marks_unread_incoming_only():
    # Read up to #12; after it: #13 incoming, #14 mine, #15 incoming.
    wire(FakeTelegram([msg(i, out=(i == 14)) for i in range(10, 16)], read_up_to=12, unread_count=2))
    got = lines(await tg.chat_read("x", limit=6))
    assert got[0].startswith("2 unread, from #13."), got
    unread = [l.split()[0] for l in got if l.endswith("· UNREAD")]
    assert unread == ["#15", "#13"], got
    assert not any(l.startswith("#14") and "UNREAD" in l for l in got)


async def test_unread_only():
    wire(FakeTelegram([msg(i, out=(i == 14)) for i in range(10, 16)], read_up_to=12, unread_count=2))
    got = lines(await tg.chat_read("x", unread_only=True))
    assert [l.split()[0] for l in got if l.startswith("#")] == ["#15", "#13"], got


async def test_nothing_unread():
    wire(FakeTelegram([msg(i) for i in range(10, 13)], read_up_to=12, unread_count=0))
    out = await tg.chat_read("x")
    assert "Nothing unread." in out and "UNREAD" not in out, out
    out = await tg.chat_read("x", unread_only=True)
    assert "No unread messages." in out, out


async def test_marked_unread_by_hand():
    wire(FakeTelegram([msg(i) for i in range(10, 13)], read_up_to=12, unread_count=0,
                      unread_mark=True))
    assert "marked this chat as unread" in await tg.chat_read("x")


async def test_forum_topics_have_their_own_marker():
    topics = [SimpleNamespace(id=1, read_inbox_max_id=3, unread_count=1),
              SimpleNamespace(id=20, read_inbox_max_id=30, unread_count=0)]
    fake = FakeTelegram([msg(1)], read_up_to=0, unread_count=9)
    is_unread, count, lowest, _ = await tg._unread(fake, None, topics, None)
    assert (count, lowest) == (1, 0)
    assert is_unread(msg(4)) and not is_unread(msg(25, topic=20)) and is_unread(msg(31, topic=20))
    is_unread, count, lowest, _ = await tg._unread(fake, None, topics, 20)
    assert (count, lowest) == (0, 30) and is_unread(msg(31, topic=20))


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        await t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    asyncio.run(main())
