"""upload_link and the /upload route (docs/design.md §5.20): a file put from Claude's
sandbox lands in the outbox under a short-lived address, and the path the
server answers with is one send(files=...) accepts. Expired, unknown and
over-full addresses are refused; a name cannot climb out of the outbox.

Run with the project's virtualenv: python tests/test_upload.py
"""

import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from starlette.testclient import TestClient  # noqa: E402

import server  # noqa: E402
import tg  # noqa: E402

http = TestClient(server.app)


def address():
    reply = asyncio.run(server.upload_link())
    assert "Upload address" in reply and server._HOST in reply, reply
    url = reply.split("Upload address (30 minutes): ", 1)[1].split("\n", 1)[0]
    path = "/" + url.split("://", 1)[1].split("/", 1)[1]
    return path, path.rstrip("/").rsplit("/", 1)[1]


def sent_path(reply_text):
    return reply_text.split('send(files=["', 1)[1].split('"', 1)[0]


# 1. curl -T: raw PUT, name in the path; the answer is a path send takes.
path, token = address()
photo = b"\xff\xd8\xff" + os.urandom(5000)
r = http.put(path + "IMG_0412.jpg", content=photo)
assert r.status_code == 200 and r.text.startswith("telegram-mcp: saved 5003 bytes"), r.text
rel = sent_path(r.text)
p = asyncio.run(tg._local_file(rel))
assert p.read_bytes() == photo and p.name == "IMG_0412.jpg", p

# 2. multipart POST to the bare address (requests/python style).
r = http.post(path, files={"file": ("second photo.png", b"PNGDATA")})
assert r.status_code == 200, r.text
assert asyncio.run(tg._local_file(sent_path(r.text))).read_bytes() == b"PNGDATA"

# 3. A name that tries to leave the folder stays inside it.
r = http.put(path + "..%5C..%5C.env", content=b"x")   # ..\..\.env
assert r.status_code == 200, r.text
assert tg._inside(asyncio.run(tg._local_file(sent_path(r.text))), tg.UPLOADS / token)

# 4. Empty body, unknown token, expired token: refused, in words Claude can act on.
r = http.put(path + "empty.jpg", content=b"")
assert r.status_code == 400 and "empty" in r.text, r.text
r = http.put("/upload/" + "A" * 32 + "/x.jpg", content=b"x")
assert r.status_code == 404 and "upload_link again" in r.text, r.text
path2, token2 = address()
tg._upload_tokens[token2] = time.time() - 1
r = http.put(path2 + "late.jpg", content=b"x")
assert r.status_code == 404 and r.text.startswith("telegram-mcp: refused"), r.text

# 5. An address takes at most UPLOAD_FILES_CAP files.
path3, _ = address()
for i in range(tg.UPLOAD_FILES_CAP):
    assert http.put(f"{path3}f{i}.jpg", content=b"x").status_code == 200
r = http.put(path3 + "one_more.jpg", content=b"x")
assert r.status_code == 429, r.text

# 6. Old upload folders are swept when a new address is handed out.
old = tg.UPLOADS / token
past = time.time() - 2 * 86400
os.utime(old, (past, past))
address()
assert not old.exists()

print("test_upload: ok")
