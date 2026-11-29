# Projects and areas

The notes of every project and every area. A project has an end and is
archived when done; an area is the same kind of object with no end (a person,
the household, health, money, documents). Everything in the vault except
`README.md` and `AGENTS.md` lives here, including the files about each person.

How the files are kept:

- **A notes file opens with `project: <id>`**, the object's id in the task
  system, or a short slug if there is no task system. The other lines allowed
  above the blank line under it: `state:` (`open`, `area` or `archived`),
  `was:` (old names, comma-separated), and in a shared vault `owner:` and
  `access:`. Every file in an object's folder opens with the same `project:` line.
- **One file per object**: `projects/<name>.md`. An object that needs a second
  file (a ledger, a plan, a skill) becomes a folder whose main file has the
  folder's name: `projects/health/health.md` beside `projects/health/records.md`.
- **Each person who uses the vault has an area**: `projects/me/` (the profile
  `me.md`, read first by every AI, then taste, skills, and the rest), and in a
  shared vault one for the other person. Other people are the area
  `projects/people/`, one file each.
- **Names**: a project is named for what is being done ("Renew the passport");
  an area is a noun ("Household"); a trip is "Trip to <place>". A dated project
  file starts with its year and month: `2027-03-trip-to-lisbon.md`.
- **Status is a line, not a folder.** Archiving changes `state:`; the file does
  not move, so nothing that mentions it breaks.
- **A renamed file keeps its old name** on a `was:` line, so a read by the old
  name still finds it. No stub or pointer files.
- **A project is never inside an area.** While a project works on an area, the
  area's notes have one line linking to it, and the project links back.
- **Undone things are tasks**, in the task system, not lines in the notes.
- **Files are not kept here.** Photos and PDFs live on the drive, in the
  object's folder; the notes say what each file is and what in it matters.
- **When a project closes**, copy what will stay true into the right area, set
  `state: archived`, and leave the notes: they are the record for next time.
