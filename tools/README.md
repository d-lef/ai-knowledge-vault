# Tools

Standalone tools from a personal knowledge-vault setup, each separated from it with
no personal data and its own tests. Each folder has its own README.

## Now

- [telegram-mcp/](telegram-mcp/) — a remote MCP server that gives Claude your own Telegram account: read, search, send, schedule, folders, groups with invite links, and files at full size, to a link or straight into your Google Drive.
- [finance-engine/](finance-engine/) — family finance on top of Zenmoney: the plan as a markdown file, one deterministic year-end forecast, can-we-afford, budget months, funded accounts, receivables, and the plan mirrored into Zenmoney's budgets.
- [games-catalogue/](games-catalogue/) — every game on the UK PlayStation Store and Steam with review scores, tags, Steam Deck status and tonight's prices, synced nightly; leaves out what your taste ledger says you have played.
- [immich-photos/](immich-photos/) — a remote MCP server that gives Claude read-only tools over one person's Immich photo library: search by meaning, people, places, dates and text in the picture, previews, look-alikes, full-resolution photos for the chat, and 7-day links to originals.

## Later

- **Task system** (actions, projects, windows and intentions) — entangled with its own web UI, Drive folders and one person's work method; needs a redesign before it can stand alone.
- **Checklists** (lists run again at each pause point, such as before every trip) — small, but tied to the original storage and tool framework; the next candidate.
- **Knowledge MCP server** (`knowledge_read` / `knowledge_write` over a vault) — coupled to the task system today; a standalone version is planned, and [docs/server.md](../docs/server.md) describes its contract meanwhile.
- **Fitness-strap reader** (sleep, resting heart rate, HRV, steps) — built on an unofficial Zepp API, too fragile to recommend.

## Never

- **Bank scrapers** for specific Serbian banks — tied to one person's accounts and logins, and to banking sites that change without notice.
- **Serbian receipt and payment-QR tax readers** — useful to very few, and specific to one country's tax office.
- **Gmail, Calendar and Telegram glue** of the original agent — personal wiring; telegram-mcp above is the reusable part.
