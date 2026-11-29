"""send(files=...) against a fake Telegram: a photo Telegram fails to process is
sent again scaled down, and a send that stops partway names the messages that
already went out, so nobody resends them (docs/design.md §5.11).

Run with the project's virtualenv: python tests/test_send_files.py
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

T0 = datetime(2026, 11, 21, 22, 55, tzinfo=timezone.utc)
DIR = Path(tempfile.mkdtemp())


class FakeTelegram:
    def __init__(self, fail=None):
        self.fail = fail or {}       # file name -> exception, raised every time it is sent
        self.sent, self.next_id = [], 100

    async def send_file(self, entity, file, caption="", **_):
        name = Path(file).name
        if name in self.fail:
            raise self.fail[name]
        self.next_id += 1
        self.sent.append((name, caption))
        return types.Message(id=self.next_id, peer_id=types.PeerUser(1), date=T0,
                             message=caption, out=True)

    async def send_message(self, entity, text, **_):
        self.next_id += 1
        return types.Message(id=self.next_id, peer_id=types.PeerUser(1), date=T0,
                             message=text, out=True)


def wire(fake, shrink=True):
    async def client():
        return fake

    async def resolve(raw):
        return types.User(id=1, first_name="Someone")

    async def none(*a, **k):
        return []

    async def local(ref):
        p = DIR / ref
        p.write_bytes(b"x")
        return p

    async def smaller(p):
        if not shrink:
            return None
        out = p.with_name(p.stem + ".1600.jpg")
        out.write_bytes(b"y")
        return out

    tg.client, tg._resolve, tg._topics = client, resolve, none
    tg._local_file, tg._smaller_photo = local, smaller


def image_error():
    return errors.ImageProcessFailedError(request=None)


async def test_failing_photo_goes_scaled_down():
    fake = FakeTelegram(fail={"b.jpg": image_error()})
    wire(fake)
    out = await tg.send("x", "caption", files=["a.jpg", "b.jpg", "c.jpg"])
    assert [n for n, _ in fake.sent] == ["a.jpg", "b.1600.jpg", "c.jpg"], fake.sent
    assert fake.sent[0][1] == "caption" and "3 message(s) (#101, #102, #103)" in out, out
    assert not (DIR / "b.1600.jpg").exists()


async def test_partway_failure_names_what_went_out():
    fake = FakeTelegram(fail={"b.jpg": image_error()})
    wire(fake, shrink=False)
    try:
        await tg.send("x", "caption", files=["a.jpg", "b.jpg", "c.jpg"])
    except tg.ToolError as e:
        msg = str(e)
    else:
        raise AssertionError("must report the failure")
    assert "Stopped partway. 1 message(s) already went out" in msg and "(#101)" in msg, msg
    assert "file 2 of 3 (b.jpg)" in msg and "Do not send again" in msg, msg


async def test_first_file_failing_is_a_plain_error():
    fake = FakeTelegram(fail={"a.pdf": image_error()})
    wire(fake)
    try:
        await tg.send("x", files=["a.pdf"])
    except errors.ImageProcessFailedError:
        pass
    else:
        raise AssertionError("nothing went out, so the error is passed on as it is")
    assert not fake.sent


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        await t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    asyncio.run(main())
