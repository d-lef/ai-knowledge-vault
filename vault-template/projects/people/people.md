---
project: people
access: edit
status: area
---

# People

Everyone worth remembering something about: family, friends, colleagues, a
teacher, the barber. An area like any other; this is its main file, and each
person has one file beside it.

Shared for editing (`access: edit`), and every person file here says nothing
about access, so it takes this file's rule: both people's AIs read and write
every person.

- The list of people shows only who each person is. Everything else (email,
  phone, address, birthday, what they like) is in their file: **read it before
  asking the owner.**
- **A new person**: `projects/people/<name-in-latin-letters>.md`, opening with
  `project: people`, then `# <the name the owner uses for them>` and **one line
  saying who they are to the owner** ("Friend from university."). That line is
  what the list shows.
- **A new fact about someone**: a bullet in their own file,
  `- Email: name@example.com *(proxy, as_of YYYY-MM-DD)*`.
- **A birthday**: its own line, `date_of_birth: YYYY-MM-DD`. Never write an age;
  it is worked out when the file is read. `date_of_death: YYYY-MM-DD` when it applies.
- **A group** the owner names ("the board-game group") is a `### <group>`
  section under Groups in this file, listing the members by name. Their details stay in their
  own files, so there is one place to correct an address.
- What the owner says about someone else is `proxy`. Ask before recording
  anything sensitive about another person.
- The two people who share the vault are not here: each has an area of their
  own (`projects/me/`, `projects/partner/`).

## Groups
<!-- e.g.
### The hiking group
- Sam Rivera
-->
