# People

The owner's contacts ledger: one file per person, for anyone worth remembering
something about: family, friends, colleagues, a teacher, the barber.

- The list of people shows only who each person is. Everything else (email,
  phone, address, birthday, what they like) is in their file: **read it before
  asking the owner.**
- **A new person**: `99-people/<name-in-latin-letters>.md`, opening with
  `# <the name the owner uses for them>` and then **one line saying who they
  are to the owner** ("Friend from university."). That line is what the list shows.
- **A new fact about someone**: a bullet in their own file,
  `- Email: name@example.com *(proxy, as_of YYYY-MM-DD)*`.
- **A birthday**: its own line, `date_of_birth: YYYY-MM-DD`. Never write an age;
  it is worked out when the file is read. `date_of_death: YYYY-MM-DD` when it applies.
- **A group** the owner names ("the board-game group") is a `## <group>` section
  in `groups.md` listing the members by name. Their details stay in their own
  files, so there is one place to correct an address.
- What the owner says about someone else is `proxy`. Ask before recording
  anything sensitive about another person.

<!-- In a shared vault, `access: edit` on the first line lets both people
     write every person file. `read` (the default) means only the owner writes. -->
