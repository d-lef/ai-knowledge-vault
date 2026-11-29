"""edit against a fake Telegram: only the account's own messages, the caption
limit for a message with a file, and the read-back (docs/design.md §5.17).

Run with the project's virtualenv: python tests/test_edit.py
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

T0 = datetime(2026, 11, 21, 23, 0, tzinfo=timezone.utc)
PEER = types.PeerChannel(5)
PHOTO = types.MessageMediaPhoto(photo=types.Photo(
    id=1, access_hash=0, file_reference=b"", date=T0, sizes=[], dc_id=2))


def msg(i, text, out=True, media=None):
    return types.Message(id=i, peer_id=PEER, date=T0, message=text, out=out, media=media)


class FakeTelegram:
    def __init__(self, msgs, ignore=False):
        self.msgs = {m.id: m for m in msgs}
        self.ignore, self.edits = ignore, []

    async def get_messages(self, entity, ids):
        return self.msgs.get(ids)

    async def edit_message(self, entity, mid, text, parse_mode=(), **_):
        assert parse_mode is None, "text goes exactly as given, never parsed"
        self.edits.append((mid, text))
        if not self.ignore:
            old = self.msgs[mid]
            self.msgs[mid] = msg(mid, text, old.out, old.media)


def wire(fake):
    async def client():
        return fake

    async def resolve(raw):
        return types.Channel(id=5, title="Group", photo=types.ChatPhotoEmpty(), date=T0,
                             megagroup=True)

    tg.client, tg._resolve = client, resolve


async def refused(call, want, fake):
    try:
        await call
    except tg.ToolError as e:
        assert want in str(e), e
    else:
        raise AssertionError(f"expected a refusal: {want}")
    assert not fake.edits or fake.ignore


async def test_edits_own_and_returns_old_text():
    fake = FakeTelegram([msg(10, "old\ntext", media=PHOTO)])
    wire(fake)
    out = await tg.edit("x", 10, "  *new* text\n\nline  ")
    assert fake.edits == [(10, "*new* text\n\nline")], fake.edits
    assert out.startswith("Edited #10") and "Before:\n  old\n  text" in out, out


async def test_refuses_others_and_missing():
    fake = FakeTelegram([msg(11, "theirs", out=False)])
    wire(fake)
    await refused(tg.edit("x", 11, "mine now"), "not sent by this account", fake)
    await refused(tg.edit("x", 99, "a"), "No message #99", fake)
    await refused(tg.edit("x", 11, "   "), "use delete", fake)


async def test_caption_limit():
    fake = FakeTelegram([msg(10, "c", media=PHOTO), msg(12, "t")])
    wire(fake)
    await refused(tg.edit("x", 10, "a" * (tg.CAPTION_LIMIT + 1)), "a caption", fake)
    await tg.edit("x", 12, "a" * (tg.CAPTION_LIMIT + 1))
    assert len(fake.edits) == 1


async def test_unchanged_and_read_back():
    fake = FakeTelegram([msg(10, "same")])
    wire(fake)
    assert "Nothing changed" in await tg.edit("x", 10, "same") and not fake.edits
    fake = FakeTelegram([msg(10, "old")], ignore=True)
    wire(fake)
    await refused(tg.edit("x", 10, "new"), "does not read as asked", fake)


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        await t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    asyncio.run(main())
