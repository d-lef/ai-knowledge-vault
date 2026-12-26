"""drive_save end to end against a fake Telegram and a fake Google Drive (docs/design.md):
the one-time consent link, the code exchanged for a lasting token, then a job that
copies a stretch of a chat into a Drive folder at full size, skipping what is
already there, while the tool itself returns at once.

Run with the project's virtualenv: python tests/test_drive.py
"""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

import httpx  # noqa: E402

import gdrive  # noqa: E402
import tg  # noqa: E402

BIG = 11 * 1024 * 1024
BASE = "https://tg.example"


def doc(i, name, size):
    f = SimpleNamespace(name=name, ext="." + name.rsplit(".", 1)[1], size=size, mime_type="image/jpeg", duration=None)
    return SimpleNamespace(id=i, photo=None, document=object(), sticker=None, media=object(), action=None, file=f,
                           body=bytes([i]) * size)


class FakeTelegram:
    def __init__(self, msgs):
        self.msgs = {m.id: m for m in msgs}

    async def get_messages(self, entity, ids):
        return [self.msgs.get(i) for i in ids]

    async def iter_messages(self, entity, min_id=0, max_id=0, reverse=False, **_):
        for i in sorted(self.msgs):
            if i > min_id and (not max_id or i < max_id):
                yield self.msgs[i]

    async def download_media(self, m, file):
        Path(file).write_bytes(m.body)
        return file


class FakeGoogle:
    def __init__(self):
        self.folders, self.uploaded, self.sessions = {}, {}, {}
        self.existing = {"DSC_0003.jpg"}
        self.room = None          # bytes left in the Google account; None: no limit
        self.full_after = None    # uploads accepted before Google says the storage is full

    def handler(self, req: httpx.Request) -> httpx.Response:
        u = req.url
        if str(u).startswith(gdrive.TOKEN):
            form = parse_qs(req.content.decode())
            if form["grant_type"] == ["authorization_code"]:
                assert form["redirect_uri"] == [BASE + "/google/callback"], form
                return httpx.Response(200, json={"access_token": "at1", "refresh_token": "rt1", "expires_in": 3600})
            return httpx.Response(200, json={"access_token": "at2", "expires_in": 3600})
        assert req.headers.get("authorization", "").startswith("Bearer ") or "session" in u.path, u
        if u.path == "/drive/v3/about":
            q = {} if self.room is None else {"limit": "1000000000", "usage": str(1000000000 - self.room)}
            return httpx.Response(200, json={"storageQuota": q})
        if u.path == "/drive/v3/files" and req.method == "GET":
            q = u.params["q"]
            if "mimeType" in q:
                hit = [{"id": i, "webViewLink": f"https://drive/{i}"} for i, n in self.folders.items() if f"'{n}'" in q]
                return httpx.Response(200, json={"files": hit})
            return httpx.Response(200, json={"files": [{"name": n} for n in self.existing]})
        if u.path == "/drive/v3/files" and req.method == "POST":
            body = json.loads(req.content)
            fid = f"f{len(self.folders) + 1}"
            self.folders[fid] = body["name"]
            return httpx.Response(200, json={"id": fid, "webViewLink": f"https://drive/{fid}"})
        if u.path == "/upload/drive/v3/files":
            if self.full_after is not None and len(self.uploaded) >= self.full_after:
                return httpx.Response(403, json={"error": {"code": 403, "errors": [
                    {"reason": "storageQuotaExceeded", "message": "The user's Drive storage quota has been exceeded."}]}})
            body = json.loads(req.content)
            sid = f"session{len(self.sessions)}"
            self.sessions[sid] = body["name"]
            assert int(req.headers["x-upload-content-length"]) > 0
            return httpx.Response(200, headers={"location": f"https://upload.example/{sid}"})
        if u.host == "upload.example":
            data = b"".join(req.stream) if not req.content else req.content
            self.uploaded[self.sessions[u.path.strip("/")]] = data
            return httpx.Response(200, json={"id": "x"})
        return httpx.Response(404, json={"path": u.path})


async def main():
    chat = [doc(2, "DSC_0001.jpg", BIG), doc(3, "DSC_0002.jpg", BIG + 3), doc(4, "DSC_0003.jpg", 10)]
    fake = FakeTelegram(chat)

    async def client():
        return fake

    async def resolve(raw):
        return object()

    tg.client, tg._resolve = client, resolve
    google = FakeGoogle()
    mk = lambda: gdrive.Drive(BASE, http=httpx.AsyncClient(transport=httpx.MockTransport(google.handler)))  # noqa: E731

    # 1. No Google app on the server: said plainly, nothing started.
    os.environ.pop("GOOGLE_CLIENT_ID", None)
    out = await tg.drive_save("Photographer", "Wedding", None, BASE, from_id=1, drive=mk())
    assert "not set up on this server" in out and not tg._jobs, out

    # 2. App set up, no consent yet: the answer is the Google link, with the narrow scope.
    os.environ["GOOGLE_CLIENT_ID"], os.environ["GOOGLE_CLIENT_SECRET"] = "cid", "sec"
    out = await tg.drive_save("Photographer", "Wedding", None, BASE, from_id=1, drive=mk())
    link = out.split("\n")[-1]
    q = parse_qs(urlparse(link).query)
    assert "tap Allow" in out and q["scope"] == [gdrive.SCOPE] and q["access_type"] == ["offline"], out
    assert q["redirect_uri"] == [BASE + "/google/callback"] and not tg._jobs

    # 3. She taps Allow: the code becomes a lasting token, kept privately; a stale link is refused.
    await gdrive.exchange("code1", q["state"][0], BASE,
                          http=httpx.AsyncClient(transport=httpx.MockTransport(google.handler)))
    tok = gdrive._token_file()
    assert json.loads(tok.read_text())["refresh_token"] == "rt1" and oct(tok.stat().st_mode)[-3:] == "600"
    try:
        await gdrive.exchange("code1", q["state"][0], BASE)
        raise AssertionError("a used link must not work twice")
    except ValueError:
        pass

    # 4. The job: returns at once, copies at full size, skips what the folder holds.
    out = await tg.drive_save("Photographer", "Wedding", None, BASE, from_id=1, drive=mk())
    assert out.startswith("Started job") and "3 file(s)" in out and "https://drive/f1" in out, out
    job = next(iter(tg._jobs.values()))
    await job["task"]
    assert google.folders == {"f1": "Wedding"}, google.folders
    assert google.uploaded["DSC_0001.jpg"] == chat[0].body and len(google.uploaded["DSC_0002.jpg"]) == BIG + 3
    assert "DSC_0003.jpg" not in google.uploaded and job["skipped"] == ["DSC_0003.jpg"], job
    st = tg.drive_status()
    assert "finished" in st and "2 saved (23 MB)" in st and "1 already there" in st and "https://drive/f1" in st, st
    assert not any(tg.FILES.glob("drive-*")), "the temporary copies are removed"

    # 5. Again into the same folder: the folder is found, not made twice.
    google.existing |= {"DSC_0001.jpg", "DSC_0002.jpg"}
    out = await tg.drive_save("Photographer", "Wedding", [2, 3], BASE, drive=mk())
    j2 = tg._jobs[out.split()[2].rstrip(":")]
    await j2["task"]
    assert len(google.folders) == 1 and len(j2["skipped"]) == 2 and not j2["saved"], j2

    # 6. A full Google Drive: refused before anything is copied when not one file fits ...
    google.existing, google.uploaded = set(), {}
    google.room = 5
    out = await tg.drive_save("Photographer", "New", None, BASE, from_id=1, drive=mk())
    assert out.startswith("NOT STARTED: Google Drive is full") and not google.uploaded, out

    # ... and stopped, said plainly, when it fills up partway; nothing is left on the server.
    google.room, google.full_after = BIG + 100, 1
    out = await tg.drive_save("Photographer", "New", None, BASE, from_id=1, drive=mk())
    assert "only part will fit" in out, out
    j3 = tg._jobs[out.split()[2].rstrip(":")]
    await j3["task"]
    st = tg.drive_status(j3["id"])
    assert len(j3["saved"]) == 1 and "STOPPED: Google Drive is full" in st and "the other 2 did not" in st, st
    assert not j3["failed"] and not any(tg.FILES.glob("drive-*")), (j3, list(tg.FILES.glob("drive-*")))
    print("test_drive: ok")


asyncio.run(main())
