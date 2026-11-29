# telegram-mcp

A remote MCP server that gives your Claude tools over **your own Telegram
account**: list and read chats, search (voice messages included, as text),
send and schedule as you, manage folders, pin, react, edit and delete your own
messages, download and send files.

It logs in as you (not as a bot), so it can do what you can do in the app.
Every send goes through Claude's approval prompt. Read [docs/design.md](docs/design.md)
before changing the tools, and §6 (Safety) before you install it.

It pairs with a knowledge vault: this server keeps no notes; who people are and
what work is under way live in the vault, connected to Claude beside it.

## What you need

- A Linux server that is always on (a small VPS or a home box), with Python
  3.11+, `ffmpeg`, and systemd.
- A public HTTPS hostname that reaches the server, for example
  `tg-<name>.example.com` through a Cloudflare Tunnel, Tailscale Funnel, or a
  reverse proxy (Caddy, nginx) with a certificate. Claude's connectors need
  HTTPS.
- Telegram API credentials for your own app: <https://my.telegram.org> →
  API development tools → `api_id` and `api_hash`.
- Optional, for voice messages: a Groq API key (free tier) and/or an OpenAI key.

## Setup

On the server (paths are examples; `APP_HOME` is where the code lives):

```bash
git clone <this repo> && cp -r ai-knowledge-vault/tools/telegram-mcp ~/telegram-mcp
cd ~/telegram-mcp
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# one instance per Telegram account
mkdir -p instances/<name>
cp env.example instances/<name>/.env && chmod 600 instances/<name>/.env
# fill in TELEGRAM_API_ID, TELEGRAM_API_HASH, MCP_URL, MCP_PORT,
# MCP_PASSPHRASE (long and random), MCP_TIMEZONE, MCP_CLOCKS
```

Log the account in (interactive: phone number, the code from the Telegram app,
the two-step password). The session is written into the instance's `.env` and
never printed:

```bash
.venv/bin/python login.py <name>
# or, from your own machine: DEPLOY_HOST=<ssh host> bin/login <name>
```

Run it as a service:

```bash
# edit deploy/telegram-mcp@.service: replace <user> and <app-home>
sudo cp deploy/telegram-mcp@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now telegram-mcp@<name>
curl http://127.0.0.1:<port>/health
```

Point your public hostname at `127.0.0.1:<port>`.

Connect Claude (once, on claude.ai in a browser): Settings → Connectors → Add
custom connector → `https://tg-<name>.example.com/mcp` → enter the passphrase
on the login page. Set `send`, `press_button`, `edit` and `delete` to **ask
every time**. Claude Code connects to the same URL as a remote MCP server.

To send photos attached in a Claude chat (`upload_link`), turn on code
execution in Claude's settings and allow your server's domain for network
egress.

## Checks and deploy

```bash
APP_HOME=~/telegram-mcp bin/check.sh        # pyflakes + tests against a fake Telegram
DEPLOY_HOST=<ssh host> bin/deploy.sh        # checks what is about to ship, pulls, restarts each instance
```

`bin/deploy.sh` expects the server's checkout to be a git clone of your own
repository with a `main` branch. It refuses to deploy if checks fail.

Tests run locally too:

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt pyflakes
export MCP_DATA_DIR=$(mktemp -d)
for t in tests/test_*.py; do .venv/bin/python "$t"; done
```

## Things that must stay true

- **The session string is never printed or logged.** It is full access to the
  account. `login.py` writes it straight to the instance's `.env`.
- **Every result carrying Telegram text labels it as other people's writing**
  (`THIRD_PARTY` in `tg.py`). With no allow-list, that label and the approval
  prompt are what stand between a hostile post and a sent message.
- **Nothing is added to the user's text.** No signature, no parse mode.
- **No message lands somewhere by default.** A group with topics needs the
  topic named.
- **One process, one account.**
- **No notes on the server.** Memory belongs in the user's vault.
- **Do not test against a live session casually.** Every send is a real
  message. To exercise `send` without delivering anything, schedule far ahead
  and cancel.
- A change to a tool comes with a test in `tests/`.

## Instance state (never in git)

`instances/<name>/`:

- `.env`: see `env.example`.
- `oauth_state.json`: connector tokens. Deleting it disconnects Claude until
  the passphrase is entered again.
- `transcripts.db`: voice messages already transcribed. A cache, safe to delete.
- `files/`, `outbox/`: downloads (7 days) and files to send.

**Kill switch:** Telegram → Settings → Devices → end the `telegram-mcp` session.
