"""Remote MCP server: one person's Immich account (the family photos), as tools
for their Claude — in the browser, the desktop app and the phone.

See README.md. This file is the surface:
the instructions Claude reads, the tools, the login page and the file links.
immich.py does the Immich work; auth.py is the OAuth provider (from telegram-mcp).

One process serves one account. Each account is an instance under instances/,
run by the systemd unit immich-mcp@<instance> on its own port and hostname.
Search only, for now: nothing here deletes, moves or edits a photo.
"""

import functools
import logging
import os
import secrets

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
from mcp.server.fastmcp import FastMCP, Image
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response, StreamingResponse
from starlette.background import BackgroundTask

import auth
import immich
from login_page import LOGIN_PAGE

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PORT = int(os.getenv("MCP_PORT", "8087"))
_HOST = auth.ISSUER.split("://", 1)[-1].rstrip("/")
MAX_IMAGES = 8
MAX_FULL = 4                    # full-size photos per call
FULL_MAX_BYTES = 4_500_000      # an image in a tool result; quality steps down to fit, never the size

provider = auth.PassphraseAuthProvider()

mcp = FastMCP(
    name="photos",
    instructions=(
        "The family photo and video library (Immich on the family's own server), "
        "seen as this user's account: their own photos plus whatever their partner "
        "shares into their timeline.\n\n"
        "1. SEARCH is the main tool. `query` is a free description matched by the "
        "library's image model (\"the dog on the beach\", \"birthday cake\", \"snow in "
        "the mountains\", \"screenshot of a ticket\"); it works best in English, so "
        "translate the user's words. Combine it with people (names from `people`), "
        "city/country, dates (YYYY, YYYY-MM or YYYY-MM-DD), kind photo/video, "
        "album, favorites, or text_in_photo (words written in the picture). "
        "Without a query the filters alone list matches newest first. Results "
        "come with small previews you can see; say what you found in words too.\n"
        "2. show gives a bigger view of chosen photos; info gives every detail "
        "of one; similar finds pictures like a given one.\n"
        "3. people, places, albums and timeline tell you what exists: names to "
        "search by, cities, albums, and how many items each month holds.\n"
        "4. To hand the user or another tool the real file (full photo or video), "
        "use file_link: a link valid for 7 days that opens or downloads the "
        "original. THE USER DOES NOT SEE IMAGES INSIDE A TOOL RESULT: previews "
        "are for you. To put photos in the chat, call show with full_size=true and "
        "send the files you receive to the user, or download file_link links in "
        "your sandbox and send those. The open-in-app link needs a login to the "
        "Immich web app, so never answer with that link alone.\n"
        "5. These are private family pictures. Use them for what the user asked; "
        "do not put them or links to them anywhere else unless the user asks.\n"
        "6. This connector cannot delete, move or edit anything yet. If asked to, "
        "say so and point to the Immich app."
    ),
    host="127.0.0.1",
    port=PORT,
    stateless_http=True,
    auth_server_provider=provider,
    auth=AuthSettings(
        issuer_url=auth.ISSUER,
        resource_server_url=auth.ISSUER,
        client_registration_options=ClientRegistrationOptions(enabled=True),
    ),
    transport_security=TransportSecuritySettings(
        allowed_hosts=[_HOST, f"{_HOST}:443", f"127.0.0.1:{PORT}", f"localhost:{PORT}"],
        allowed_origins=[auth.ISSUER, "https://claude.ai"],
    ),
)


def tool(fn):
    """Register a tool whose failures come back as text Claude can act on."""
    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except Exception as e:
            logger.exception("tool %s failed", fn.__name__)
            return immich.explain(e)
    return mcp.tool()(wrapper)


async def _previews(items: list[dict], n: int, size: str = "thumbnail") -> list:
    out = []
    got = await immich.gather(*(immich.thumbnail(a["id"], size) for a in items[:n]))
    for a, g in zip(items[:n], got):
        if isinstance(g, Exception):
            continue
        data, fmt = g
        out.append(f"[{a['id']}]")
        out.append(Image(data=data, format=fmt))
    return out


@tool
async def status() -> str:
    """Whose library this is, how big it is, who shares into it. Start here."""
    u = await immich.me()
    stats = await immich.get("/assets/statistics")
    partners = await immich.get("/partners", direction="shared-with")
    people = await immich.get("/people", size=1, withHidden="false")
    lines = [
        f"Account: {u.get('name')} ({u.get('email')})",
        f"Own library: {stats.get('images', 0)} photos, {stats.get('videos', 0)} videos",
        "Partners sharing into this timeline: "
        + (", ".join(p["name"] + ("" if p.get("inTimeline") else " (not in timeline)") for p in partners) or "none"),
        f"Named and unnamed people the library recognises: {people.get('total', '?')}",
        f"Web app: {immich.WEB}",
    ]
    return "\n".join(lines)


@tool
async def search(query: str | None = None, people: list[str] | None = None,
                 city: str | None = None, country: str | None = None,
                 date_from: str | None = None, date_to: str | None = None,
                 kind: str | None = None, album: str | None = None,
                 favorites: bool | None = None, text_in_photo: str | None = None,
                 filename: str | None = None, limit: int = 30,
                 previews: int = 6, next: str | None = None,
                 oldest_first: bool = False) -> list:
    """Find photos and videos. query: a free description (English works best),
    matched by meaning. people: names from `people` (all must appear).
    city/country: as in `places`. date_from/date_to: YYYY, YYYY-MM or
    YYYY-MM-DD, inclusive. kind: photo or video. album: part of an album name.
    text_in_photo: words written in the picture. filename: part of the file
    name (only without query). previews: how many small images to include
    (0-8). next: the token from a previous call, for more results.
    oldest_first: only without query."""
    items, nxt, total, notes = await immich.search(
        query=query, text_in_photo=text_in_photo, filename=filename, people=people,
        city=city, country=country, date_from=date_from, date_to=date_to, kind=kind,
        favorites=favorites, album=album, limit=limit, next=next,
        order="asc" if oldest_first else "desc")
    head = f"{len(items)} found" + (f" of {total}" if total and not query else "")
    if query:
        head += " (by meaning, best match first)"
    out: list = [head + "\n" + "\n".join(f"note: {n}" for n in notes)]
    out.append("\n".join(immich.line(a) for a in items) or "Nothing matched.")
    if nxt:
        out.append(f"more: call again with next={nxt}")
    if items:
        out.append(f"open in app: {immich.web_link('<id>')}")
        out += await _previews(items, max(0, min(previews, MAX_IMAGES)))
    return out


@tool
async def show(asset_ids: list[str], large: bool = True, full_size: bool = False) -> list:
    """See chosen photos (by id): a large preview of each (up to 8) with its
    date, place and people. For a video this is its poster frame; use
    file_link for the video itself.

    full_size=true: each photo (up to 4) comes back as a JPEG at its original
    resolution, iPhone HEIC converted. This is how a photo reaches the user's
    chat: send the image files you receive to the user. The user never sees
    images that stay inside a tool result."""
    if full_size:
        return await _full_size(asset_ids[:MAX_FULL])
    out: list = []
    got = await immich.gather(*(immich.get(f"/assets/{i}") for i in asset_ids[:MAX_IMAGES]))
    items = [g for g in got if not isinstance(g, Exception)]
    for a in items:
        out.append(immich.line(a) + f"\nopen in app: {immich.web_link(a['id'])}")
    out += await _previews(items, MAX_IMAGES, "preview" if large else "thumbnail")
    missing = len(asset_ids[:MAX_IMAGES]) - len(items)
    if missing:
        out.append(f"{missing} id(s) not found or not visible to this account.")
    return out


async def _full_size(ids: list[str]) -> list:
    out: list = []
    got = await immich.gather(*(immich.get(f"/assets/{i}") for i in ids))
    for i, a in zip(ids, got):
        if isinstance(a, Exception):
            out.append(f"{i}: not found or not visible to this account.")
            continue
        if a.get("type") == "VIDEO":
            out.append(immich.line(a) + "\n  a video: send it as a file from file_link instead.")
            continue
        try:
            data = await immich.full_jpeg(i, FULL_MAX_BYTES)
        except Exception as e:
            out.append(f"{immich.line(a)}\n  could not be converted: {type(e).__name__}")
            continue
        name = (a.get("originalFileName") or i).rsplit(".", 1)[0] + ".jpg"
        out.append(f"[{i}] {name} · {len(data) / 1e6:.1f} MB JPEG, original resolution: send this image to the user as a file")
        out.append(Image(data=data, format="jpeg"))
    return out


@tool
async def info(asset_id: str) -> str:
    """Every detail of one photo or video: dates, camera, size, place with
    coordinates, people, albums, file name."""
    a = await immich.get(f"/assets/{asset_id}")
    ex = a.get("exifInfo") or {}
    albums = await immich.get("/albums", assetId=asset_id)
    rows = [
        immich.line(a),
        f"taken: {ex.get('dateTimeOriginal') or a.get('fileCreatedAt')} ({ex.get('timeZone') or 'zone unknown'})",
        f"camera: {' '.join(x for x in (ex.get('make'), ex.get('model')) if x) or '-'}"
        + (f", lens {ex['lensModel']}" if ex.get("lensModel") else ""),
        f"size: {ex.get('exifImageWidth')}x{ex.get('exifImageHeight')}, "
        f"{round((ex.get('fileSizeInByte') or 0) / 1048576, 1)} MB, {a.get('originalMimeType')}",
        f"place: {', '.join(x for x in (ex.get('city'), ex.get('state'), ex.get('country')) if x) or '-'}"
        + (f" ({ex['latitude']:.5f}, {ex['longitude']:.5f})" if ex.get("latitude") else ""),
        "people: " + (", ".join(p.get("name") or "(unnamed)" for p in a.get("people") or []) or "-"),
        "albums: " + (", ".join(al["albumName"] for al in albums) or "-"),
        f"favorite: {'yes' if a.get('isFavorite') else 'no'} · owner: {(a.get('owner') or {}).get('name', '-')}",
        f"open in app: {immich.web_link(a['id'])}",
    ]
    return "\n".join(rows)


@tool
async def similar(asset_id: str, limit: int = 20, previews: int = 6) -> list:
    """Photos that look like the given one (same scene, near-duplicates)."""
    res = await immich.post("/search/smart", {"queryAssetId": asset_id, "size": min(limit, 100), "withExif": True})
    items = [a for a in res["assets"]["items"] if a["id"] != asset_id]
    out: list = ["\n".join(immich.line(a) for a in items) or "Nothing similar."]
    out += await _previews(items, max(0, min(previews, MAX_IMAGES)))
    return out


@tool
async def people(name: str | None = None, include_unnamed: bool = False, limit: int = 100) -> str:
    """People the library recognises by face, with how many items each.
    name: filter by part of a name."""
    if name:
        rows = await immich.get("/search/person", name=name, withHidden="false")
    else:
        rows = (await immich.get("/people", size=min(limit, 500), withHidden="false"))["people"]
    if not include_unnamed:
        rows = [p for p in rows if p.get("name")]
    rows = rows[:limit]
    counts = await immich.gather(*(immich.get(f"/people/{p['id']}/statistics") for p in rows))
    out = []
    for p, c in zip(rows, counts):
        n = c.get("assets") if isinstance(c, dict) else "?"
        out.append(f"{p.get('name') or '(unnamed)'} · {n} items" + (f" · born {p['birthDate']}" if p.get("birthDate") else ""))
    return "\n".join(out) or "No named people yet. Faces are named in the Immich app (Explore > People)."


@tool
async def places() -> str:
    """Cities and countries that appear in the library."""
    rows = await immich.get("/search/cities")
    seen: dict[str, set] = {}
    for a in rows:
        ex = a.get("exifInfo") or {}
        if ex.get("city"):
            seen.setdefault(ex.get("country") or "?", set()).add(ex["city"])
    return "\n".join(f"{c}: {', '.join(sorted(v))}" for c, v in sorted(seen.items())) or "No places recorded."


@tool
async def albums() -> str:
    """Albums this account owns or that are shared with it."""
    own = await immich.get("/albums")
    shared = await immich.get("/albums", shared="true")
    every = {a["id"]: a for a in own + shared}.values()
    out = []
    for a in sorted(every, key=lambda a: a.get("endDate") or "", reverse=True):
        span = f"{(a.get('startDate') or '')[:10]} – {(a.get('endDate') or '')[:10]}".strip(" –")
        out.append(f"{a['albumName']} · {a.get('assetCount', 0)} items · {span} · {immich.WEB}/albums/{a['id']}")
    return "\n".join(out) or "No albums."


@tool
async def timeline(year: int | None = None) -> str:
    """How many photos and videos each month holds (whole timeline, partner
    shares included). year: only that year."""
    rows = await immich.get("/timeline/buckets", withPartners="true", visibility="timeline")
    out, per_year = [], {}
    for b in rows:
        y = b["timeBucket"][:4]
        per_year[y] = per_year.get(y, 0) + b["count"]
        if year and y == str(year):
            out.append(f"{b['timeBucket'][:7]}: {b['count']}")
    if year:
        return "\n".join(out) or f"Nothing in {year}."
    return "\n".join(f"{y}: {n}" for y, n in sorted(per_year.items(), reverse=True))


@tool
async def file_link(asset_ids: list[str]) -> str:
    """Links to the original files (full-size photo, full video), valid 7
    days, that open in a browser or can be downloaded by a script. An iPhone
    HEIC photo is served as a full-resolution JPEG."""
    out = []
    for i in asset_ids[:50]:
        a = await immich.get(f"/assets/{i}")
        jpeg = immich.needs_jpeg(a.get("originalMimeType"))
        out.append(immich.line(a) + (" · full resolution, as JPEG" if jpeg else "")
                   + f"\n  {immich.make_link(i, a.get('originalFileName') or i, jpeg)}")
    return "\n".join(out)


# ---------------------------------------------------------------- web routes


def _page(key: str, error: str = "") -> HTMLResponse:
    safe = key if key in provider.pending else ""
    html = LOGIN_PAGE.replace("__KEY__", safe).replace(
        "__ERROR__", f'<p class="err">{error}</p>' if error else "")
    return HTMLResponse(html, status_code=401 if error else 200)


@mcp.custom_route("/login", methods=["GET", "POST"])
async def login(request: Request):
    if request.method == "GET":
        return _page(request.query_params.get("k", ""))
    form = await request.form()
    key = str(form.get("k", ""))
    given = str(form.get("passphrase", ""))
    if not auth.PASSPHRASE:
        return _page(key, "Server has no passphrase configured.")
    if not secrets.compare_digest(given.encode(), auth.PASSPHRASE.encode()):
        logger.warning("login: wrong passphrase")
        return _page(key, "Wrong passphrase.")
    target = provider.complete(key)
    if not target:
        return _page(key, "This login link has expired. Start again from Claude.")
    logger.info("login accepted")
    return RedirectResponse(target, status_code=302)


@mcp.custom_route("/files/{token}/{name}", methods=["GET"])
async def files(request: Request):
    """An original file handed out by file_link. The token is the key."""
    asset = immich.link_asset(request.path_params["token"])
    if not asset:
        return HTMLResponse("Not found, or expired.", status_code=404, media_type="text/plain")
    if immich.link_is_jpeg(request.path_params["token"]):
        try:
            data = await immich.full_jpeg(asset)
            return Response(data, media_type="image/jpeg",
                            headers={"content-disposition": f'inline; filename="{request.path_params["name"]}"'})
        except Exception as e:                  # a file that will not convert still goes out as it is
            logger.warning("photo link: could not convert %s: %s", asset, type(e).__name__)
    r = await immich.stream_original(asset)
    headers = {k: v for k, v in r.headers.items()
               if k.lower() in ("content-type", "content-length", "last-modified")}
    headers["content-disposition"] = f'inline; filename="{request.path_params["name"]}"'
    return StreamingResponse(r.aiter_raw(), headers=headers, background=BackgroundTask(r.aclose))


@mcp.custom_route("/health", methods=["GET"])
async def health(request: Request):
    try:
        u = await immich.me()
        return HTMLResponse(f"ok · {u.get('email')}", media_type="text/plain")
    except Exception as e:
        return HTMLResponse(f"immich unreachable: {immich.explain(e)}", status_code=503, media_type="text/plain")


app = mcp.streamable_http_app()
