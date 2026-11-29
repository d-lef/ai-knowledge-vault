"""pin and unpin against a fake Telegram: silent by default, read back from the
chat's pinned messages, one message at a time (docs/design.md §5.16).

Run with the project's virtualenv: python tests/test_pin.py
"""

import asyncio
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from telethon import errors, types  # noqa: E402

import tg  # noqa: E402

T0 = datetime(2026, 11, 21, 23, 0, tzinfo=timezone.utc)
ME = types.User(id=7, first_name="Me", is_self=True)
GROUP = types.Chat(id=5, title="Group", photo=types.ChatPhotoEmpty(), participants_count=3,
                   date=T0, version=1)


class FakeTelegram:
    def __init__(self, ids, pinned=(), refuse=False, ignore=False):
        self.ids, self.pinned = set(ids), set(pinned)
        self.refuse, self.ignore, self.calls = refuse, ignore, []

    async def get_messages(self, entity, ids=None, filter=None, **_):
        if filter is not None:
            return [types.Message(id=i, peer_id=types.PeerUser(7), date=T0, message="")
                    for i in sorted(self.pinned, reverse=True)]
        return (types.Message(id=ids, peer_id=types.PeerUser(7), date=T0, message="m")
                if ids in self.ids else None)

    async def pin_message(self, entity, message, notify=False, **_):
        self.calls.append(("pin", message, notify))
        if self.refuse:
            raise errors.ChatAdminRequiredError(request=None)
        if not self.ignore:
            self.pinned.add(message)

    async def unpin_message(self, entity, message=None, **_):
        assert message is not None, "unpin must never clear every pin"
        self.calls.append(("unpin", message))
        self.pinned.discard(message)


def wire(fake, entity):
    async def client():
        return fake

    async def resolve(raw):
        return entity

    tg.client, tg._resolve = client, resolve


async def refused(call, want):
    try:
        await call
    except tg.ToolError as e:
        assert want in str(e), e
    else:
        raise AssertionError(f"expected a refusal: {want}")


async def test_pin_silent_in_saved_messages():
    fake = FakeTelegram({10})
    wire(fake, ME)
    out = await tg.pin("me", 10)
    assert fake.calls == [("pin", 10, False)] and out.startswith("Pinned #10"), out
    assert "Everyone" not in out, out


async def test_pin_in_group_says_others_see_it():
    fake = FakeTelegram({10})
    wire(fake, GROUP)
    out = await tg.pin("x", 10, notify=True)
    assert fake.calls == [("pin", 10, True)] and "Everyone in the chat sees it" in out, out


async def test_refusals():
    wire(FakeTelegram(set()), GROUP)
    await refused(tg.pin("x", 9), "No message #9")
    wire(FakeTelegram({10}, refuse=True), GROUP)
    await refused(tg.pin("x", 10), "may not pin")
    wire(FakeTelegram({10}, ignore=True), GROUP)
    await refused(tg.pin("x", 10), "is not among")


async def test_unpin_one():
    fake = FakeTelegram({10, 11}, pinned={10, 11})
    wire(fake, ME)
    out = await tg.unpin("me", 10)
    assert fake.pinned == {11} and "Unpinned #10" in out, out
    await refused(tg.unpin("me", 10), "is not pinned")


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        await t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    asyncio.run(main())
