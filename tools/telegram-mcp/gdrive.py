"""Google Drive for one account (docs/design.md): the user's own consent, once, from
any device; then files go from this server straight into a folder of their
Drive, at full size, without passing through Claude.

The scope is `drive.file`: the app sees only the files and folders it made
itself, nothing else in the Drive. The OAuth client is a "Web application"
client whose redirect is <MCP_URL>/google/callback; its id and secret are
GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET in the instance's .env. The refresh
token is kept in the instance's data folder and never printed or logged.
"""

import json
import os
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx

SCOPE = "https://www.googleapis.com/auth/drive.file"
AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
FOLDER = "application/vnd.google-apps.folder"
STATE_TTL = 30 * 60


class NotConnected(Exception):
    """No Drive consent yet (or it was withdrawn). The message is the link to give."""


class DriveFull(Exception):
    """The person's Google storage is full. The message says how full."""


def _refusal(r: httpx.Response) -> str:
    """Google's own reason for a refused call ('storageQuotaExceeded', ...)."""
    try:
        e = r.json().get("error") or {}
        return ((e.get("errors") or [{}])[0].get("reason") or e.get("status") or e.get("message") or "")
    except ValueError:
        return ""


def _check(r: httpx.Response) -> None:
    if r.status_code == 403 and "quota" in _refusal(r).lower():
        raise DriveFull("Google Drive is full: there is no room left in this Google account's storage.")
    r.raise_for_status()


def _data() -> Path:
    return Path(os.getenv("MCP_DATA_DIR", "data")).resolve()


def _token_file() -> Path:
    return _data() / "google_token.json"


def _client() -> tuple[str, str]:
    return os.getenv("GOOGLE_CLIENT_ID", ""), os.getenv("GOOGLE_CLIENT_SECRET", "")


def configured() -> bool:
    cid, secret = _client()
    return bool(cid and secret)


_states: dict[str, float] = {}


def auth_url(base_url: str) -> str:
    """The Google page where the user allows this server to put files in their Drive."""
    now = time.time()
    for s, t in list(_states.items()):
        if t < now:
            del _states[s]
    state = secrets.token_urlsafe(24)
    _states[state] = now + STATE_TTL
    cid, _ = _client()
    return AUTH + "?" + urlencode({
        "client_id": cid, "redirect_uri": base_url.rstrip("/") + "/google/callback",
        "response_type": "code", "scope": SCOPE, "access_type": "offline",
        "prompt": "consent", "include_granted_scopes": "true", "state": state})


async def exchange(code: str, state: str, base_url: str, http: httpx.AsyncClient | None = None) -> None:
    """Finish the consent: trade the code for a refresh token and keep it."""
    if _states.pop(state, 0) < time.time():
        raise ValueError("this link has expired; ask Claude for a new one")
    cid, secret = _client()
    async with (http or httpx.AsyncClient(timeout=30)) as h:
        r = await h.post(TOKEN, data={"code": code, "client_id": cid, "client_secret": secret,
                                      "redirect_uri": base_url.rstrip("/") + "/google/callback",
                                      "grant_type": "authorization_code"})
    r.raise_for_status()
    t = r.json()
    if not t.get("refresh_token"):
        raise ValueError("Google gave no lasting permission; open the link again and allow access")
    _save({"refresh_token": t["refresh_token"], "access_token": t["access_token"],
           "expires": time.time() + int(t.get("expires_in", 3600)) - 60})


def _save(t: dict) -> None:
    f = _token_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(t))
    os.chmod(f, 0o600)


def connected() -> bool:
    return _token_file().exists()


class Drive:
    """Calls to one person's Drive, refreshing the access token as needed."""

    def __init__(self, base_url: str, http: httpx.AsyncClient | None = None):
        self.base_url = base_url
        self.http = http or httpx.AsyncClient(timeout=httpx.Timeout(600, connect=20))

    async def close(self):
        await self.http.aclose()

    async def token(self) -> str:
        if not configured():
            raise NotConnected("Saving to Google Drive is not set up on this server yet (no Google "
                               "app). Tell the user it needs a one-time setting by the server's owner.")
        try:
            t = json.loads(_token_file().read_text())
        except (OSError, ValueError):
            raise NotConnected(auth_url(self.base_url))
        if t.get("access_token") and t.get("expires", 0) > time.time():
            return t["access_token"]
        cid, secret = _client()
        r = await self.http.post(TOKEN, data={"client_id": cid, "client_secret": secret,
                                              "refresh_token": t["refresh_token"],
                                              "grant_type": "refresh_token"})
        if r.status_code in (400, 401):            # consent withdrawn or expired
            _token_file().unlink(missing_ok=True)
            raise NotConnected(auth_url(self.base_url))
        r.raise_for_status()
        j = r.json()
        t.update(access_token=j["access_token"], expires=time.time() + int(j.get("expires_in", 3600)) - 60)
        _save(t)
        return t["access_token"]

    async def _h(self) -> dict:
        return {"Authorization": f"Bearer {await self.token()}"}

    async def folder(self, name: str) -> tuple[str, str]:
        """(id, link) of the folder of this name the app made before, or a new one.
        With drive.file the app sees only its own folders, so a folder the user
        made by hand is never written into."""
        q = f"name = '{name.replace(chr(39), chr(92) + chr(39))}' and mimeType = '{FOLDER}' and trashed = false"
        r = await self.http.get(f"{API}/files", params={"q": q, "fields": "files(id,webViewLink)", "spaces": "drive"},
                                headers=await self._h())
        r.raise_for_status()
        hit = r.json().get("files") or []
        if hit:
            return hit[0]["id"], hit[0].get("webViewLink") or f"https://drive.google.com/drive/folders/{hit[0]['id']}"
        r = await self.http.post(f"{API}/files", params={"fields": "id,webViewLink"},
                                 json={"name": name, "mimeType": FOLDER}, headers=await self._h())
        r.raise_for_status()
        j = r.json()
        return j["id"], j.get("webViewLink") or f"https://drive.google.com/drive/folders/{j['id']}"

    async def names_in(self, folder_id: str) -> set[str]:
        """What the folder already holds (so a second run skips what arrived)."""
        names, page = set(), None
        while True:
            r = await self.http.get(f"{API}/files", headers=await self._h(), params={
                "q": f"'{folder_id}' in parents and trashed = false", "fields": "nextPageToken,files(name)",
                "pageSize": 1000, **({"pageToken": page} if page else {})})
            r.raise_for_status()
            j = r.json()
            names |= {f["name"] for f in j.get("files") or []}
            page = j.get("nextPageToken")
            if not page:
                return names

    async def free(self) -> int | None:
        """Bytes left in the person's Google storage, or None when it has no limit."""
        r = await self.http.get(f"{API}/about", params={"fields": "storageQuota"}, headers=await self._h())
        r.raise_for_status()
        q = r.json().get("storageQuota") or {}
        if not q.get("limit"):
            return None
        return max(0, int(q["limit"]) - int(q.get("usage") or 0))

    async def upload(self, path: Path, folder_id: str, name: str, mime: str | None = None) -> int:
        """Put one file into the folder at full size (a resumable upload, streamed
        from disk). Returns its size."""
        size = path.stat().st_size
        h = await self._h()
        r = await self.http.post(UPLOAD, params={"uploadType": "resumable", "fields": "id"},
                                 json={"name": name, "parents": [folder_id]},
                                 headers={**h, "X-Upload-Content-Length": str(size),
                                          **({"X-Upload-Content-Type": mime} if mime else {})})
        _check(r)
        session = r.headers["location"]

        async def chunks():                 # an async client streams an async iterator
            with open(path, "rb") as f:
                while data := f.read(1 << 20):
                    yield data

        r = await self.http.put(session, content=chunks(), headers={"Content-Length": str(size)})
        _check(r)
        return size
