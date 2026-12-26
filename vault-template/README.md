# My knowledge vault

What is true about my life, kept so that any AI in any session already knows it.

- **If you are an AI:** read [`projects/me/me.md`](projects/me/me.md) and
  [`projects/me/working-with-me.md`](projects/me/working-with-me.md) first, then
  [`AGENTS.md`](AGENTS.md) before writing.
- Plain markdown in git. No build step, no database, no AI in the storage
  layer. Opens as an Obsidian vault. **Markdown only**: photos and PDFs live on
  the drive, and `.gitignore` admits nothing but `.md` files.
- What changed is in git history (each commit names the AI surface that made
  it). Reads are logged by the server, outside this repository.

## Where things are

- `README.md`, `AGENTS.md`: the only files at the top. Everything else is the
  notes of a project or an area under `projects/`.
- [`projects/me/`](projects/me/me.md): my area. My profile (`me.md`), my
  taste and its ledger, how to work with me (`working-with-me.md`: the core
  rules, and which topic file to read before writing as me, planning a trip or
  an office visit), and the log of the AI's mistakes.
- [`projects/partner/`](projects/partner/partner.md): the second person's
  area, owned by them (only in a shared vault).
- [`projects/people/`](projects/people/people.md): everyone else, one file each.
- [`projects/household.md`](projects/household.md): an area, shared for editing.
- [`projects/travel.md`](projects/travel.md): how we travel, read as a skill
  before any trip; shared.
- [`projects/family-documents/`](projects/family-documents/family-documents.md):
  personal data and document numbers, a section per person; the AI fills forms
  from it.
- [`projects/family-finances/`](projects/family-finances/family-finances.md):
  the plan, the categories, and how the one forecast is computed.
- [`projects/health/`](projects/health/health.md): an area with a method and
  three ledgers.
- [`projects/2027-03-trip-to-lisbon.md`](projects/2027-03-trip-to-lisbon.md):
  an example project.
- `projects/archive/`: the notes of archived projects (made with the first one).
- [`projects/README.md`](projects/README.md): how notes files are kept.

**Keep this repository private.** It is meant to hold personal facts,
document numbers and health records.
