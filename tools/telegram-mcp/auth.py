"""OAuth 2.1 provider for the remote connector: one user, one passphrase.

Adapted from the knowledge MCP server of the original vault setup, where the same
provider serves the Claude apps. Claude's custom connectors require OAuth with dynamic
client registration; the SDK implements the routes and this is the provider
behind them. State is a JSON file so a restart does not disconnect the phone.
"""

import json
import logging
import os
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    OAuthAuthorizationServerProvider,
    RefreshToken,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

logger = logging.getLogger(__name__)

ISSUER = os.getenv("MCP_URL", "http://127.0.0.1:8080")
PASSPHRASE = os.getenv("MCP_PASSPHRASE", "")
LOCAL_TOKEN = os.getenv("MCP_LOCAL_TOKEN", "")   # for a local program; see load_access_token
STATE_FILE = Path(os.getenv("MCP_DATA_DIR", "data")).resolve() / "oauth_state.json"

TOKEN_TTL = 90 * 24 * 3600     # 90 days. Re-authorising on a phone is a chore.
CODE_TTL = 300                 # 5 minutes, per the spec.


# ---------------------------------------------------------------- state


def _load() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"clients": {}, "tokens": {}, "refresh": {}}


def _save(state: dict) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except OSError as e:
        logger.error("could not persist MCP auth state: %s", e)


# ---------------------------------------------------------------- provider


class PassphraseAuthProvider(OAuthAuthorizationServerProvider):
    """One user, one passphrase, tokens on disk.

    `authorize` does not complete the flow — it hands back a URL to the login
    page, which is where the passphrase is actually checked. The pending
    authorisation is held in memory only: a restart mid-login just means
    logging in again, which is the right trade against writing half-finished
    auth attempts to disk.
    """

    def __init__(self):
        self.state = _load()
        self.pending: dict[str, tuple[str, AuthorizationParams]] = {}

    # --- clients -------------------------------------------------

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        raw = self.state["clients"].get(client_id)
        return OAuthClientInformationFull.model_validate(raw) if raw else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        self.state["clients"][client_info.client_id] = json.loads(
            client_info.model_dump_json(exclude_none=True))
        _save(self.state)
        logger.info("registered MCP client %s", client_info.client_id)

    # --- authorize -----------------------------------------------

    async def authorize(self, client: OAuthClientInformationFull,
                        params: AuthorizationParams) -> str:
        key = secrets.token_urlsafe(24)
        self.pending[key] = (client.client_id, params)
        return f"{ISSUER}/login?{urlencode({'k': key})}"

    def complete(self, key: str) -> str | None:
        """Passphrase accepted: mint a code and return the redirect back."""
        entry = self.pending.pop(key, None)
        if not entry:
            return None
        client_id, params = entry
        code = secrets.token_urlsafe(32)
        self.state.setdefault("codes", {})[code] = {
            "client_id": client_id,
            "scopes": params.scopes or [],
            "expires_at": time.time() + CODE_TTL,
            "code_challenge": params.code_challenge,
            "redirect_uri": str(params.redirect_uri),
            "redirect_uri_provided_explicitly": params.redirect_uri_provided_explicitly,
            "resource": params.resource,
        }
        _save(self.state)
        q = {"code": code}
        if params.state:
            q["state"] = params.state
        sep = "&" if "?" in str(params.redirect_uri) else "?"
        return f"{params.redirect_uri}{sep}{urlencode(q)}"

    async def load_authorization_code(self, client: OAuthClientInformationFull,
                                      authorization_code: str) -> AuthorizationCode | None:
        row = self.state.get("codes", {}).get(authorization_code)
        if not row or row["client_id"] != client.client_id:
            return None
        if row["expires_at"] < time.time():
            self.state["codes"].pop(authorization_code, None)
            _save(self.state)
            return None
        return AuthorizationCode(code=authorization_code, **{
            k: v for k, v in row.items() if k != "client_id"} | {"client_id": client.client_id})

    async def exchange_authorization_code(self, client: OAuthClientInformationFull,
                                          authorization_code: AuthorizationCode) -> OAuthToken:
        self.state.get("codes", {}).pop(authorization_code.code, None)

        access = secrets.token_urlsafe(32)
        refresh = secrets.token_urlsafe(32)
        expires_at = time.time() + TOKEN_TTL
        self.state["tokens"][access] = {
            "client_id": client.client_id,
            "scopes": authorization_code.scopes,
            "expires_at": expires_at,
            "resource": authorization_code.resource,
        }
        self.state["refresh"][refresh] = {
            "client_id": client.client_id,
            "scopes": authorization_code.scopes,
        }
        _save(self.state)
        return OAuthToken(access_token=access, token_type="Bearer",
                          expires_in=TOKEN_TTL, refresh_token=refresh,
                          scope=" ".join(authorization_code.scopes))

    # --- tokens --------------------------------------------------

    async def load_access_token(self, token: str) -> AccessToken | None:
        # A program on the same server (a bot, say) cannot do the browser login,
        # so it presents a fixed key from the instance's .env instead. It is a
        # secret like any token here, not a locality check: cloudflared also
        # connects from 127.0.0.1, so locality cannot be told apart.
        if LOCAL_TOKEN and secrets.compare_digest(token, LOCAL_TOKEN):
            return AccessToken(token=token, client_id="local", scopes=[], expires_at=None)
        row = self.state["tokens"].get(token)
        if not row:
            return None
        if row["expires_at"] < time.time():
            self.state["tokens"].pop(token, None)
            _save(self.state)
            return None
        return AccessToken(token=token, client_id=row["client_id"],
                           scopes=row["scopes"], expires_at=int(row["expires_at"]),
                           resource=row.get("resource"))

    async def load_refresh_token(self, client: OAuthClientInformationFull,
                                 refresh_token: str) -> RefreshToken | None:
        row = self.state["refresh"].get(refresh_token)
        if not row or row["client_id"] != client.client_id:
            return None
        return RefreshToken(token=refresh_token, client_id=client.client_id,
                            scopes=row["scopes"], expires_at=None)

    async def exchange_refresh_token(self, client: OAuthClientInformationFull,
                                     refresh_token: RefreshToken,
                                     scopes: list[str]) -> OAuthToken:
        self.state["refresh"].pop(refresh_token.token, None)
        access = secrets.token_urlsafe(32)
        new_refresh = secrets.token_urlsafe(32)
        expires_at = time.time() + TOKEN_TTL
        self.state["tokens"][access] = {
            "client_id": client.client_id,
            "scopes": scopes or refresh_token.scopes,
            "expires_at": expires_at,
            "resource": None,
        }
        self.state["refresh"][new_refresh] = {
            "client_id": client.client_id,
            "scopes": scopes or refresh_token.scopes,
        }
        _save(self.state)
        return OAuthToken(access_token=access, token_type="Bearer",
                          expires_in=TOKEN_TTL, refresh_token=new_refresh,
                          scope=" ".join(scopes or refresh_token.scopes))

    async def revoke_token(self, token) -> None:
        self.state["tokens"].pop(getattr(token, "token", ""), None)
        self.state["refresh"].pop(getattr(token, "token", ""), None)
        _save(self.state)

