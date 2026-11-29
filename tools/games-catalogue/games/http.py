"""The one way out to a store. Plain urllib: nothing to install on the old CPU."""

import gzip
import json
import time
import urllib.error
import urllib.request

# The stores answer a browser. The PlayStation Store refuses the default agent.
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36")

# How long to wait before trying again after a refusal or a server error.
WAITS = (5, 20, 60)


class SourceError(Exception):
    """A store could not be read. The message is fit to show the user."""


def fetch(url: str, headers: dict | None = None, timeout: int = 60) -> str:
    """The body of `url` as text, retried when the store is busy."""
    hd = {"User-Agent": UA, "Accept-Encoding": "gzip"}
    hd.update(headers or {})
    last = ""
    for wait in (*WAITS, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hd), timeout=timeout) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return body.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code not in (429, 500, 502, 503, 504):
                raise SourceError(f"{_host(url)} answered {e.code}") from e
            after = e.headers.get("Retry-After", "")
            if wait is not None and after.isdigit():
                wait = max(wait, min(int(after), 300))
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = str(getattr(e, "reason", e))[:120]
        if wait is None:
            break
        time.sleep(wait)
    raise SourceError(f"{_host(url)} did not answer: {last}")


def fetch_json(url: str, headers: dict | None = None, timeout: int = 60):
    text = fetch(url, headers, timeout)
    try:
        return json.loads(text)
    except ValueError as e:
        raise SourceError(f"{_host(url)} answered something that is not JSON") from e


def _host(url: str) -> str:
    return url.split("//", 1)[-1].split("/", 1)[0]
