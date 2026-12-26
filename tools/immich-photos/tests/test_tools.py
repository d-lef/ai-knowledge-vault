"""Every tool end to end against a fake Immich (httpx MockTransport).
Run: .venv/bin/python tests/test_tools.py"""

import asyncio
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MCP_DATA_DIR", "/tmp/immich-mcp-test")

import httpx  # noqa: E402
import PIL.Image  # noqa: E402
import pillow_heif  # noqa: E402

from starlette.testclient import TestClient  # noqa: E402

import immich  # noqa: E402
import server  # noqa: E402

A1 = {"id": "a1", "type": "IMAGE", "localDateTime": "2025-07-03T10:00:00.000Z",
      "originalFileName": "IMG_1.JPG", "originalMimeType": "image/jpeg",
      "exifInfo": {"city": "Lisbon", "country": "Portugal", "latitude": 45.25, "longitude": 19.84},
      "people": [{"id": "p1", "name": "Rex"}], "owner": {"name": "Alex"}}
A2 = {"id": "a2", "type": "VIDEO", "duration": 12000, "localDateTime": "2025-07-04T11:00:00.000Z",
      "originalFileName": "IMG_2.MOV", "exifInfo": {}, "people": []}
A3 = {"id": "a3", "type": "IMAGE", "localDateTime": "2025-07-05T10:00:00.000Z", "originalFileName": "IMG_3.HEIC",
      "originalMimeType": "image/heic", "exifInfo": {}, "people": []}
pillow_heif.register_heif_opener()
_b = io.BytesIO()
PIL.Image.new("RGB", (400, 300), (10, 200, 90)).save(_b, "HEIF")
HEIC = _b.getvalue()
seen: list[tuple[str, str, dict]] = []


def handler(req: httpx.Request) -> httpx.Response:
    p = req.url.path.removeprefix("/api")
    body = json.loads(req.content) if req.content else {}
    seen.append((req.method, p, body))
    assert req.headers["x-api-key"] == "k"
    j = lambda d: httpx.Response(200, json=d)  # noqa: E731
    if p == "/users/me":
        return j({"name": "Alex", "email": "d@x"})
    if p == "/assets/statistics":
        return j({"images": 10, "videos": 2})
    if p == "/partners":
        return j([{"name": "Sam", "inTimeline": True}])
    if p == "/people":
        return j({"total": 1, "people": [{"id": "p1", "name": "Rex"}, {"id": "p2", "name": ""}]})
    if p == "/search/person":
        return j([{"id": "p1", "name": "Rex"}] if "rex" in req.url.params["name"].lower() else [])
    if p.startswith("/people/") and p.endswith("/statistics"):
        return j({"assets": 42})
    if p in ("/search/smart", "/search/metadata"):
        return j({"assets": {"items": [A1, A2], "total": 2, "count": 2, "nextPage": "2"}})
    if p in ("/assets/a3", "/assets/a3/original"):
        return j(A3) if p.endswith("a3") else httpx.Response(200, content=HEIC, headers={"content-type": "image/heic"})
    if p == "/assets/a1":
        return j(A1)
    if p == "/assets/a2":
        return j(A2)
    if p.startswith("/assets/") and p.endswith("/thumbnail"):
        return httpx.Response(200, content=b"\xff\xd8jpeg", headers={"content-type": "image/jpeg"})
    if p == "/assets/a1/original":
        return httpx.Response(200, content=b"ORIGINAL", headers={"content-type": "image/heic"})
    if p == "/albums":
        return j([] if req.url.params.get("shared") else [{"id": "al1", "albumName": "Trip to the mountains", "assetCount": 5, "startDate": "2025-01-01", "endDate": "2025-01-05"}])
    if p == "/search/cities":
        return j([A1])
    if p == "/timeline/buckets":
        return j([{"timeBucket": "2025-07-01", "count": 3}, {"timeBucket": "2024-01-01", "count": 1}])
    return httpx.Response(404, json={"message": f"no fake for {p}"})


immich._client = httpx.AsyncClient(base_url="http://fake/api", headers={"x-api-key": "k"},
                                   transport=httpx.MockTransport(handler))


def text(out) -> str:
    return "\n".join(x for x in out if isinstance(x, str)) if isinstance(out, list) else out


async def main():
    s = await server.status()
    assert "Alex" in s and "10 photos" in s and "Sam" in s, s

    out = await server.search(query="dog on the beach", people=["Rex"], date_from="2025",
                              date_to="2025-07", kind="photo", previews=2)
    m, p, body = [x for x in seen if x[1] == "/search/smart"][-1]
    assert body["query"] == "dog on the beach" and body["personIds"] == ["p1"], body
    assert body["takenAfter"] == "2025-01-01T00:00:00.000Z" and body["takenBefore"] == "2025-08-01T00:00:00.000Z", body
    assert body["type"] == "IMAGE"
    t = text(out)
    assert "a1" in t and "Lisbon" in t and "with Rex" in t and "next=" in t, t
    assert sum(isinstance(x, server.Image) for x in out) == 2

    nxt = t.split("next=")[1].split()[0]
    await server.search(city="Lisbon", next=nxt, previews=0)
    m, p, body = seen[-1]
    assert p == "/search/metadata" and body["page"] == 2 and body["city"] == "Lisbon", body

    out = await server.search(people=["Nobody"])
    assert "no person named Nobody" in text(out), text(out)

    out = await server.search(album="mountains", text_in_photo="ticket", previews=0)
    m, p, body = seen[-1]
    assert body["albumIds"] == ["al1"] and body["ocr"] == "ticket", body

    out = await server.show(["a1", "missing"])
    assert "open in app" in text(out) and "1 id(s) not found" in text(out), text(out)

    i = await server.info("a1")
    assert "45.25000" in i and "Trip to the mountains" in i, i

    out = await server.similar("a1", previews=1)
    assert "a2" in text(out) and seen[-2][2].get("queryAssetId") == "a1" or any(x[2].get("queryAssetId") == "a1" for x in seen)

    ppl = await server.people()
    assert "Rex · 42 items" in ppl and "(unnamed)" not in ppl, ppl
    assert "Portugal: Lisbon" in await server.places()
    assert "Trip to the mountains · 5 items" in await server.albums()
    assert await server.timeline() == "2025: 3\n2024: 1"
    assert await server.timeline(2025) == "2025-07: 3"

    links = await server.file_link(["a1"])
    url = links.split()[-1]
    token = url.split("/files/")[1].split("/")[0]
    assert immich.link_asset(token) == "a1"
    assert immich.link_asset("nope") is None

    # A video's length in milliseconds (Immich v3) reads as a time, not a crash.
    assert "video 0:00:12" in text(await server.search(query="anything", previews=0))

    # A photo for the user: a JPEG at the original resolution; a video goes as a link.
    out = await server.show(["a3", "a2"], full_size=True)
    imgs = [x for x in out if isinstance(x, server.Image)]
    got = PIL.Image.open(io.BytesIO(imgs[0].data))
    assert len(imgs) == 1 and got.format == "JPEG" and got.size == (400, 300), text(out)
    assert "a video: send it as a file" in text(out), text(out)

    # A HEIC photo's link serves a full-resolution JPEG.
    url = (await server.file_link(["a3"])).split()[-1]
    assert url.endswith("/IMG_3.jpg"), url
    r = TestClient(server.app).get("/files/" + url.split("/files/")[1])
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg", r.status_code
    assert PIL.Image.open(io.BytesIO(r.content)).size == (400, 300)

    # A failing Immich comes back as text, not an exception.
    bad = await server.info("zzz")
    assert bad.startswith("Immich refused: HTTP 404"), bad
    print("test_tools: ok")


asyncio.run(main())
