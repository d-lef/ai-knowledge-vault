"""chats: loose name matching both ways, every candidate, and each person's
activity so an old account of the same person is plain (docs/design.md §5.22).

Run with the project's virtualenv: python tests/test_chats.py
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

from telethon import types  # noqa: E402

import tg  # noqa: E402

NOW = datetime.now(timezone.utc)


def person(uid, name, status=None):
    return types.User(id=uid, first_name=name, status=status)


def dialog(entity, name, last, out=False):
    msg = types.Message(id=1, peer_id=types.PeerUser(entity.id), date=last, message="x", out=out)
    return SimpleNamespace(entity=entity, name=name, id=entity.id, unread_count=0, date=last, message=msg)


OLD = person(1, "Mom", types.UserStatusLastMonth())
DEAD = person(2, "Mom", None)
LIVE = person(3, "mom", types.UserStatusOnline(expires=NOW + timedelta(minutes=5)))
SASHKA = person(4, "Sashka", types.UserStatusRecently())
GROUP = types.Chat(id=9, title="Momentum club", photo=types.ChatPhotoEmpty(),
                   participants_count=5, date=NOW, version=1)
DIALOGS = [dialog(LIVE, "mom", NOW - timedelta(hours=1)),
           dialog(OLD, "Mom", NOW - timedelta(days=42), out=True),
           dialog(DEAD, "Mom", NOW - timedelta(days=400)),
           dialog(SASHKA, "Sashka", NOW - timedelta(days=3)),
           SimpleNamespace(entity=GROUP, name="Momentum club", id=-9, unread_count=0, date=NOW,
                           message=None)]
HISTORY = {3: [NOW - timedelta(hours=h) for h in range(1, 41)] + [NOW - timedelta(days=60)],
           1: [NOW - timedelta(days=42), NOW - timedelta(days=80)],
           2: [NOW - timedelta(days=400)],
           4: [NOW - timedelta(days=3)]}


class FakeTelegram:
    async def get_messages(self, entity, limit=None, **_):
        return [SimpleNamespace(date=d) for d in HISTORY[entity.id]][:limit]


def wire():
    fake = FakeTelegram()

    async def client():
        return fake

    async def dialogs(c, fresh=False):
        return DIALOGS

    tg.client, tg._dialogs = client, dialogs


def test_matching_both_ways():
    assert tg._matches("mom", "Mommy") and tg._matches("Mommy", "mom")
    assert tg._matches("MOM", "mom") and tg._matches("sasha", "Sashka")
    assert tg._matches("ёлка", "Елка") and tg._matches("@alex_r", "", "alex_r")
    assert not tg._matches("dad", "Mommy")
    assert not tg._matches("sam", "Sasha")  # two shared letters are not enough


async def test_every_candidate_with_activity():
    wire()
    out = await tg.chats("Mom")
    lines = out.split("\n")
    assert "3 people match" in lines[0], lines[0]
    assert sum(1 for x in lines if x.startswith("person:")) == 3, out
    live = lines[lines.index(next(x for x in lines if "id 3" in x)) + 1]
    assert "online now" in live and "from them" in live and "40 messages in 30 days, 41 in 90" in live, live
    old = lines[lines.index(next(x for x in lines if "id 1" in x)) + 1]
    assert "within a month" in old and "from the user" in old and "0 messages in 30 days, 2 in 90" in old, old
    dead = lines[lines.index(next(x for x in lines if "id 2" in x)) + 1]
    assert "long ago" in dead and "0 messages in 30 days, 0 in 90" in dead, dead
    assert "group: Momentum club" in out, out          # the group matches by its first word, no activity
    assert "Sashka" not in out, out


async def test_no_activity_without_a_query():
    wire()
    out = await tg.chats()
    assert "messages in 30 days" not in out and "people match" not in out, out


async def test_one_person_no_warning():
    wire()
    out = await tg.chats("sasha")
    assert "Sashka" in out and "messages in 30 days" in out and "people match" not in out, out


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    fails = 0
    for t in tests:
        try:
            r = t()
            if asyncio.iscoroutine(r):
                await r
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            fails += 1
            print("FAIL", t.__name__, repr(e))
    print(f"\n{len(tests) - fails} passed, {fails} failed")
    sys.exit(1 if fails else 0)


asyncio.run(main())
