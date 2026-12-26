"""download end to end against a fake Telegram (docs/design.md §5.10): named messages or a
stretch of the chat, every file at full size, and for a batch one page and one
zip that brings every file out byte for byte, so many large originals can go
anywhere without passing through the chat.

Run with the project's virtualenv: python tests/test_download.py
"""

import asyncio
import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from starlette.testclient import TestClient  # noqa: E402

import server  # noqa: E402
import tg  # noqa: E402

BIG = 11 * 1024 * 1024          # an 11 MB original, over the cap other connectors have


def doc(i, name, size):
    f = SimpleNamespace(name=name, ext="." + name.rsplit(".", 1)[1], size=size, mime_type="image/jpeg", duration=None)
    return SimpleNamespace(id=i, photo=None, document=object(), sticker=None, gif=None, video_note=None,
                           voice=None, audio=None, video=None, media=object(), action=None, file=f,
                           body=bytes([i % 251]) * size)


def text(i):
    return SimpleNamespace(id=i, photo=None, document=None, sticker=None, media=None, action=None, file=None)


class FakeTelegram:
    def __init__(self, msgs):
        self.msgs = {m.id: m for m in msgs}
        self.ranges = []

    async def get_messages(self, entity, ids):
        return [self.msgs.get(i) for i in ids]

    async def iter_messages(self, entity, min_id=0, max_id=0, reverse=False, **_):
        self.ranges.append((min_id, max_id, reverse))
        for i in sorted(self.msgs, reverse=not reverse):
            if i > min_id and (not max_id or i < max_id):
                yield self.msgs[i]

    async def download_media(self, m, file):
        Path(file).write_bytes(m.body)
        return file


def wire(fake):
    async def client():
        return fake

    async def resolve(raw):
        return object()

    tg.client, tg._resolve = client, resolve


async def main():
    chat = [text(1), doc(2, "DSC_0001.jpg", BIG), text(3), doc(4, "DSC_0002.jpg", BIG + 7),
            doc(5, "DSC_0003.jpg", 1000), doc(6, "DSC_0001.jpg", 5)]
    fake = FakeTelegram(chat)
    wire(fake)

    out, shown = await tg.download("Photographer", None, "https://tg.example", from_id=2, to_id=5, previews=False)
    assert fake.ranges == [(1, 6, True)], fake.ranges
    assert "#2 " in out and "#4 " in out and "#5 " in out and "#6 " not in out and "#3" not in out, out
    assert "11.5 MB" in out and not shown, out
    assert "ALL 3 FILES" in out and "/files/" in out and ".zip" in out, out
    token = out.split("ALL 3 FILES")[1].split("/files/")[1].split(" ")[0]
    files = tg.batch_files(token)
    assert [f.name for f in files] == ["DSC_0001.jpg", "DSC_0002.jpg", "DSC_0003.jpg"], files
    assert files[0].stat().st_size == BIG, "the file is kept at full size"

    http = TestClient(server.app)
    page = http.get(f"/files/{token}")
    assert page.status_code == 200 and "3 files" in page.text and "Download all as one zip" in page.text, page.text[:300]
    assert f"/files/{token}/DSC_0002.jpg" in page.text, page.text
    z = http.get(f"/files/{token}.zip")
    assert z.status_code == 200 and z.headers["content-type"] == "application/zip", z.status_code
    with zipfile.ZipFile(io.BytesIO(z.content)) as arc:
        assert arc.namelist() == ["DSC_0001.jpg", "DSC_0002.jpg", "DSC_0003.jpg"], arc.namelist()
        assert arc.read("DSC_0002.jpg") == chat[3].body, "every file comes out of the zip byte for byte"
        assert arc.testzip() is None
    assert http.get("/files/" + "x" * 32).status_code == 404
    assert http.get("/files/" + "x" * 32 + ".zip").status_code == 404
    one = http.get(f"/files/{token}/DSC_0003.jpg")
    assert one.status_code == 200 and one.content == chat[4].body, "a single file still has its own link"

    # Named messages work as before, and a name used twice is kept apart.
    out, _ = await tg.download("Photographer", [2, 6, 3, 99], "https://tg.example")
    assert "DSC_0001_6.jpg" in out and "#3: no file" in out and "#99: no such message" in out, out

    # A stretch with no files says so; a call with neither ids nor a stretch says what to pass.
    for args in (dict(message_ids=None, from_id=1, to_id=1), dict(message_ids=None)):
        try:
            await tg.download("Photographer", base_url="https://tg.example", **args)
            raise AssertionError("should have refused")
        except tg.ToolError as e:
            assert "No files between" in str(e) or "from_id/to_id" in str(e), e

    # A long stretch stops at the cap and says where to go on.
    tg.RANGE_CAP = 2
    out, _ = await tg.download("Photographer", None, "https://tg.example", from_id=2)
    assert "Stopped at 2 files (up to #4)" in out and "from_id=5" in out, out
    print("test_download: ok")


asyncio.run(main())
