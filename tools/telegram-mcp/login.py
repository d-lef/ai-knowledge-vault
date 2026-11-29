"""Log the account owner's Telegram in and store the session in .env.

Interactive — it asks for the phone number, the code Telegram sends to the
app, and the two-step password if there is one. Run it through
`bin/login <instance>`, which gives it a terminal on the server and restarts
that instance afterwards.

The session is written to .env and never printed: it is full access to the
account.
"""

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.sessions import StringSession

if len(sys.argv) != 2:
    sys.exit("usage: login.py <instance>")
ENV = Path(__file__).resolve().parent / "instances" / sys.argv[1] / ".env"


def _store(session: str) -> None:
    lines = [ln for ln in ENV.read_text(encoding="utf-8").splitlines()
             if not ln.startswith("TELEGRAM_SESSION=")]
    lines.append(f"TELEGRAM_SESSION={session}")
    ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ENV.chmod(0o600)


async def main() -> None:
    load_dotenv(ENV)
    api_id, api_hash = os.getenv("TELEGRAM_API_ID"), os.getenv("TELEGRAM_API_HASH")
    if not (api_id and api_hash):
        sys.exit(f"TELEGRAM_API_ID and TELEGRAM_API_HASH are missing from {ENV}")

    print("Logging in to Telegram. Enter the phone number in international form")
    print("(+44..., +1...). The code arrives in the Telegram app, in the chat")
    print("called 'Telegram' — type it here; do not forward it to anyone.\n")

    client = TelegramClient(StringSession(), int(api_id), api_hash,
                            device_model="telegram-mcp", app_version="1")
    await client.start()
    me = await client.get_me()
    _store(client.session.save())
    await client.disconnect()

    name = " ".join(p for p in (me.first_name, me.last_name) if p)
    print(f"\nLogged in as {name} (+{me.phone}). Session saved to {ENV}.")
    print("It shows in Telegram under Settings → Devices as 'telegram-mcp';")
    print("ending that session there cuts this server off at once.")


if __name__ == "__main__":
    asyncio.run(main())
