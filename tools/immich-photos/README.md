# immich-photos

A remote MCP server that gives Claude (web, desktop, phone) read-only tools over
one person's [Immich](https://immich.app) account: search the family photo and
video library by meaning, people, places, dates, albums or text in the picture,
see small previews, read every detail of a photo, find look-alikes, and hand over
a 7-day link to the original file.

One process serves one account; run one instance per person, each with that
person's own Immich API key, so each Claude sees exactly what that person's
Immich app shows (their items plus what a partner shares into their timeline).
OAuth is a single passphrase per instance.

## Tools

`status`, `search`, `show`, `info`, `similar`, `people`, `places`, `albums`,
`timeline`, `file_link`. Nothing deletes, moves or edits a photo.

**Photos in the chat.** The person never sees an image that stays inside a tool
result, and an iPhone's HEIC does not show in the Claude app. So
`show(full_size=true)` returns each photo as a JPEG at its original resolution,
for Claude to send on as a file, and `file_link` serves a HEIC photo as a JPEG.

Works with Immich v3 and v4 (search pages by `page` or `cursor`).

## Run

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
mkdir -p instances/me && cp env.example instances/me/.env   # fill it in
MCP_DATA_DIR=instances/me .venv/bin/python tests/test_tools.py
```

Then the systemd template in `deploy/`, and a public HTTPS hostname for
`MCP_URL` (a Cloudflare tunnel works). Add `https://<host>/mcp` to Claude as a
custom connector and log in with the passphrase.

## Tests

`tests/test_tools.py` runs every tool against a fake Immich (httpx
MockTransport): no network, no account.

In the original setup these tools are part of the personal knowledge server as
its `photos_*` group rather than a connector of their own.
