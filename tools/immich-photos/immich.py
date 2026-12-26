"""The Immich side: one account's API key, the calls the tools make, and the
text Claude reads back. server.py is the MCP surface; this file knows Immich.

Works against Immich v3 and v4: search pages by `page` (v3) or `cursor` (v4),
and whichever the server returns is passed back as an opaque `next`.
"""

import asyncio
import base64
import json
import os
import secrets
import time
from pathlib import Path

import httpx

API = os.getenv("IMMICH_URL", "http://127.0.0.1:2283").rstrip("/") + "/api"
KEY = os.getenv("IMMICH_API_KEY", "")
WEB = os.getenv("IMMICH_WEB_URL", "http://127.0.0.1:2283").rstrip("/")
PUBLIC = os.getenv("MCP_URL", "http://127.0.0.1:8087").rstrip("/")
DATA = Path(os.getenv("MCP_DATA_DIR", "data")).resolve()
LINK_TTL = 7 * 24 * 3600

_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(base_url=API, headers={"x-api-key": KEY},
                                    timeout=httpx.Timeout(60, connect=10))
    return _client


class ImmichError(Exception):
    pass


def explain(e: Exception) -> str:
    if isinstance(e, httpx.HTTPStatusError):
        body = e.response.text[:300]
        return f"Immich refused: HTTP {e.response.status_code} {body}"
    if isinstance(e, httpx.HTTPError):
        return f"Immich did not answer ({type(e).__name__}). The photo server may be restarting; try again in a minute."
    return f"Error: {e}"


async def get(path: str, **params):
    r = await client().get(path, params={k: v for k, v in params.items() if v is not None})
    r.raise_for_status()
    return r.json()


async def post(path: str, body: dict):
    r = await client().post(path, json=body)
    r.raise_for_status()
    return r.json()


# ---------------------------------------------------------------- lookups


async def me() -> dict:
    return await get("/users/me")


async def find_people(names: list[str]) -> tuple[list[str], list[str]]:
    """Names to person ids. Returns (ids, names not found)."""
    ids, missing = [], []
    for n in names:
        hits = await get("/search/person", name=n, withHidden="false")
        exact = [p for p in hits if p.get("name", "").lower() == n.lower()]
        pick = exact or hits
        if pick:
            ids.append(pick[0]["id"])
        else:
            missing.append(n)
    return ids, missing


async def find_albums(names: list[str]) -> tuple[list[str], list[str]]:
    albums = await get("/albums")
    shared = await get("/albums", shared="true")
    every = {a["id"]: a for a in albums + shared}.values()
    ids, missing = [], []
    for n in names:
        m = [a for a in every if n.lower() in a.get("albumName", "").lower()]
        if m:
            ids.append(m[0]["id"])
        else:
            missing.append(n)
    return ids, missing


# ---------------------------------------------------------------- format


def _date(a: dict) -> str:
    return (a.get("localDateTime") or a.get("fileCreatedAt") or "")[:16].replace("T", " ")


def line(a: dict) -> str:
    ex = a.get("exifInfo") or {}
    place = ", ".join(x for x in (ex.get("city"), ex.get("country")) if x)
    people = ", ".join(p["name"] for p in (a.get("people") or []) if p.get("name"))
    kind = "video " + duration(a.get("duration")) if a.get("type") == "VIDEO" else "photo"
    bits = [a["id"], _date(a), kind]
    if place:
        bits.append(place)
    if people:
        bits.append("with " + people)
    if ex.get("description"):
        bits.append(f'"{ex["description"][:80]}"')
    bits.append(a.get("originalFileName", ""))
    return " · ".join(bits)


def duration(d) -> str:
    """A video's length as Immich gives it: "0:00:12.000" (v2) or milliseconds (v3)."""
    if isinstance(d, (int, float)):
        s = int(d) // 1000
        return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"
    return str(d or "").split(".")[0]


def web_link(asset_id: str) -> str:
    return f"{WEB}/photos/{asset_id}"


# ---------------------------------------------------------------- search


def _iso(d: str | None, end: bool = False) -> str | None:
    if not d:
        return None
    d = d.strip()
    if len(d) == 4:
        d = f"{d}-12-31" if end else f"{d}-01-01"
    elif len(d) == 7:
        if end:
            y, m = map(int, d.split("-"))
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
            return f"{y:04d}-{m:02d}-01T00:00:00.000Z"
        d = f"{d}-01"
    if len(d) == 10:
        return f"{d}T23:59:59.999Z" if end else f"{d}T00:00:00.000Z"
    return d


async def search(query: str | None = None, text_in_photo: str | None = None,
                 filename: str | None = None, people: list[str] | None = None,
                 city: str | None = None, country: str | None = None,
                 date_from: str | None = None, date_to: str | None = None,
                 kind: str | None = None, favorites: bool | None = None,
                 album: str | None = None, limit: int = 30, next: str | None = None,
                 order: str = "desc") -> tuple[list[dict], str | None, int | None, list[str]]:
    notes: list[str] = []
    body: dict = {"size": max(1, min(limit, 200)), "withExif": True}
    if people:
        ids, missing = await find_people(people)
        if missing:
            notes.append("no person named " + ", ".join(missing) + " (see people)")
        if not ids:
            return [], None, 0, notes
        body["personIds"] = ids
    if album:
        ids, missing = await find_albums([album])
        if not ids:
            notes.append(f"no album matching {album!r} (see albums)")
            return [], None, 0, notes
        body["albumIds"] = ids
    if city:
        body["city"] = city
    if country:
        body["country"] = country
    if (t := _iso(date_from)):
        body["takenAfter"] = t
    if (t := _iso(date_to, end=True)):
        body["takenBefore"] = t
    if kind in ("photo", "video"):
        body["type"] = "IMAGE" if kind == "photo" else "VIDEO"
    if favorites is not None:
        body["isFavorite"] = favorites
    if text_in_photo:
        body["ocr"] = text_in_photo
    if next:
        body.update(json.loads(base64.urlsafe_b64decode(next.encode()).decode()))

    if query:
        body["query"] = query
        res = await post("/search/smart", body)
    else:
        if filename:
            body["originalFileName"] = filename
        body["withPeople"] = True
        body["order"] = order
        res = await post("/search/metadata", body)

    a = res.get("assets", res)
    items = a.get("items", [])
    nxt = None
    if a.get("nextCursor"):
        nxt = {"cursor": a["nextCursor"]}
    elif a.get("nextPage"):
        nxt = {"page": int(a["nextPage"])}
    token = base64.urlsafe_b64encode(json.dumps(nxt).encode()).decode() if nxt else None
    return items, token, a.get("total"), notes


# ---------------------------------------------------------------- files


async def thumbnail(asset_id: str, size: str = "thumbnail") -> tuple[bytes, str]:
    r = await client().get(f"/assets/{asset_id}/thumbnail", params={"size": size})
    r.raise_for_status()
    ctype = r.headers.get("content-type", "image/jpeg")
    return r.content, ctype.split("/")[-1].split(";")[0]


_links_file = lambda: DATA / "links.json"  # noqa: E731


def _links() -> dict:
    try:
        d = json.loads(_links_file().read_text())
    except (OSError, ValueError):
        d = {}
    now = time.time()
    return {k: v for k, v in d.items() if v["expires"] > now}


def make_link(asset_id: str, name: str, jpeg: bool = False) -> str:
    d = _links()
    token = secrets.token_urlsafe(24)
    d[token] = {"asset": asset_id, "expires": time.time() + LINK_TTL, "jpeg": jpeg}
    if jpeg:
        name = name.rsplit(".", 1)[0] + ".jpg"
    DATA.mkdir(parents=True, exist_ok=True)
    _links_file().write_text(json.dumps(d))
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in name) or "file"
    return f"{PUBLIC}/files/{token}/{safe}"


def link_asset(token: str) -> str | None:
    v = _links().get(token)
    return v["asset"] if v else None


def link_is_jpeg(token: str) -> bool:
    return bool((_links().get(token) or {}).get("jpeg"))


# ---------------------------------------------------------------- full size, as JPEG

# An iPhone's HEIC is not shown in the Claude app, so a picture for the user is
# a JPEG at the original resolution. Immich makes full-size JPEGs only if its
# full-size setting is on, so the original is converted here.
CONVERTIBLE = {"image/heic", "image/heif", "image/avif", "image/tiff", "image/dng", "image/x-adobe-dng"}


async def original(asset_id: str) -> tuple[bytes, str]:
    r = await client().get(f"/assets/{asset_id}/original")
    r.raise_for_status()
    return r.content, r.headers.get("content-type", "application/octet-stream").split(";")[0]


def to_jpeg(data: bytes, max_bytes: int | None = None) -> bytes:
    """A photo as a JPEG at full resolution, upright. With max_bytes, the
    quality steps down until it fits; the size in pixels never does."""
    import io

    from PIL import Image, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    for q in (92, 85, 78, 70, 60):
        out = io.BytesIO()
        img.save(out, "JPEG", quality=q, optimize=True)
        if not max_bytes or out.tell() <= max_bytes:
            return out.getvalue()
    return out.getvalue()


async def full_jpeg(asset_id: str, max_bytes: int | None = None) -> bytes:
    """One photo at full resolution as something every phone shows."""
    data, mime = await original(asset_id)
    if mime == "image/jpeg" and (not max_bytes or len(data) <= max_bytes):
        return data
    return await asyncio.to_thread(to_jpeg, data, max_bytes)


def needs_jpeg(mime: str | None) -> bool:
    return (mime or "") in CONVERTIBLE


async def stream_original(asset_id: str):
    """Yields (headers, async byte iterator) for an original file."""
    req = client().build_request("GET", f"/assets/{asset_id}/original")
    r = await client().send(req, stream=True)
    r.raise_for_status()
    return r


async def gather(*aws):
    return await asyncio.gather(*aws, return_exceptions=True)
