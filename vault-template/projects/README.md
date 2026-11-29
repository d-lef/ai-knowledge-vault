# Projects and areas

The notes of every project and every area. A project has an end and is
archived when done; an area is the same kind of object with no end
(household, health, money, documents).

How the files are kept:

- **A notes file opens with `project: <id>`**, the object's id in the task
  system, or a short slug if there is no task system. Nothing else goes above
  the blank line under it except `was:` (old names, comma-separated),
  `owner:`/`access:` (shared vaults) and, without a task system, `state:`
  (`open`, `area` or `archived`).
- **One file per object**: `projects/<name>.md`. An object that needs a second
  file (a ledger, a plan) becomes a folder whose main file has the folder's
  name: `projects/health/health.md` beside `projects/health/records.md`.
- **Names**: a project is named for what is being done ("Renew the passport");
  an area is a noun ("Household"); a trip is "Trip to <place>". A dated project
  file starts with its year and month: `2027-03-trip-to-lisbon.md`.
- **A project is never inside an area.** While a project works on an area, the
  area's notes have one line linking to it, and the project links back.
- **Undone things are tasks**, in the task system, not lines in the notes.
- **When a project closes**, copy what will stay true into the right area,
  mark it archived, and leave the notes: they are the record for next time.
