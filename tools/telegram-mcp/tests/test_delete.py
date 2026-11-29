"""delete end to end against a fake Telegram: only the account's own messages go,
others' are refused, the read-back decides what counts as deleted, and leftover
photos of the same album are named (docs/design.md §5.14).

Run with the project's virtualenv: python tests/test_delete.py
"""

import asyncio
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from telethon import types  # noqa: E402

import tg  # noqa: E402

PEER = types.PeerChannel(5)
T0 = datetime(2026, 11, 21, 10, 0, tzinfo=timezone.utc)


def msg(i, out=False, album=None):
    return types.Message(id=i, peer_id=PEER, date=T0, message=f"text {i}", out=out,
                         grouped_id=album)


class FakeTelegram:
    def __init__(self, msgs, stubborn=()):
        self.msgs = {m.id: m for m in msgs}
        self.stubborn = set(stubborn)     # ids Telegram silently keeps
        self.deleted = []

    async def get_messages(self, entity, ids):
        return [self.msgs.get(i) for i in ids]

    async def delete_messages(self, entity, ids, revoke=True):
        self.deleted.append((list(ids), revoke))
        for i in ids:
            if i not in self.stubborn:
                self.msgs.pop(i, None)


def wire(fake, entity=None):
    async def client():
        return fake

    async def resolve(raw):
        return entity or types.Channel(id=5, title="Group", photo=types.ChatPhotoEmpty(),
                                       date=T0, megagroup=True)

    tg.client, tg._resolve = client, resolve


async def test_deletes_own_refuses_others():
    fake = FakeTelegram([msg(10, out=True), msg(11), msg(12, out=True)])
    wire(fake)
    out = await tg.delete("x", [10, 11, 12, 99])
    assert fake.deleted == [([10, 12], True)], fake.deleted
    assert "#10, #12" in out and "for everyone" in out, out
    assert "#11: not sent by this account" in out, out
    assert "#99: no such message" in out, out
    assert 11 in fake.msgs


async def test_nothing_of_mine():
    fake = FakeTelegram([msg(11)])
    wire(fake)
    out = await tg.delete("x", [11])
    assert out.startswith("Nothing deleted.") and not fake.deleted, out


async def test_read_back_decides():
    fake = FakeTelegram([msg(10, out=True), msg(12, out=True)], stubborn={12})
    wire(fake)
    out = await tg.delete("x", [10, 12])
    assert "Deleted from" in out and "#10." in out, out
    assert "#12: Telegram did not delete it." in out, out


async def test_album_leftovers_named():
    fake = FakeTelegram([msg(20, out=True, album=7), msg(21, out=True, album=7),
                         msg(22, out=True, album=7), msg(23, out=True)])
    wire(fake)
    out = await tg.delete("x", [20])
    assert "same album: #21, #22." in out and "#23" not in out, out


async def test_only_my_side_in_a_private_chat():
    fake = FakeTelegram([msg(10, out=True)])
    wire(fake, types.User(id=1, first_name="Someone"))
    out = await tg.delete("x", [10], for_everyone=False)
    assert fake.deleted == [([10], False)] and "for this account only" in out, out


async def test_cap():
    wire(FakeTelegram([]))
    try:
        await tg.delete("x", list(range(1, tg.DELETE_CAP + 2)))
    except tg.ToolError as e:
        assert "nothing was deleted" in str(e)
    else:
        raise AssertionError("over the cap must refuse")


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        await t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    asyncio.run(main())
