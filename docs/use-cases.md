# Use cases

What a knowledge vault is used for day to day. Each use case has the problem it
solves, the files it uses (with a template in [vault-template/](../vault-template/)),
and the method the AI follows. Every example in the templates is fictional.

The pattern is the same each time: **a rules file the AI reads before that kind
of work, and, where there are items, a ledger with a schema beside it.** The
AI reads before it acts and writes back what it learns, so the next session in
any app starts where this one stopped.

1. [Health](#1-health)
2. [Documents: the AI fills in forms for you](#2-documents-the-ai-fills-in-forms-for-you)
3. [Office visits](#3-office-visits)
4. [Family finances](#4-family-finances)
5. [Writing as me](#5-writing-as-me)
6. [Tastes and recommendations](#6-tastes-and-recommendations)
7. [Trips](#7-trips)
8. [A shared household for two people](#8-a-shared-household-for-two-people)

---

## 1. Health

**The problem.** Your medical history is spread over lab PDFs, doctors' letters
and your memory. Each doctor sees a slice; an AI asked about a symptom sees
nothing, and answers fluently from general knowledge. A doctor's letter gets
treated as truth, and so does your own theory.

**The files.** [`projects/health/`](../vault-template/projects/health/health.md):
- `health.md`: facts only: baseline, conditions, the current protocol, what you
  told doctors, links to the projects working on a problem.
- [`method.md`](../vault-template/projects/health/method.md): how an AI must
  reason about your health. Read in full before any symptom, result, doctor,
  drug or treatment.
- Three ledgers, each with a schema the write tool enforces:
  - `records.md`: what was **measured** (labs, imaging, endoscopy, pathology,
    a doctor's exam, home measurements), values exactly as printed.
  - `opinions.md`: what a clinician **concluded**, one entry per conclusion,
    each with a status: `open`, `supported`, `refuted`, `superseded`. Never
    deleted: a refuted opinion is the record of why something was ruled out.
  - `medications.md`: what was **taken**, and how faithfully (`as prescribed`,
    `partly`, `not taken`): "the drug did not work" and "the drug was never
    taken" are different facts.
- Originals (PDFs, photos, recordings of a consultation) on the drive; each
  ledger entry points to its file.

**The method.**
- **Kinds of fact are kept apart and named**: measured, reported, a doctor's
  opinion, inferred.
- **Doctors are inputs, and so are you.** A doctor's direct finding starts as
  probably right; an interpretation is a hypothesis. Your own theories get
  exactly the same scepticism.
- **Protocols**: A for a new symptom (clarify, alarm features, a one-sentence
  problem representation, a three-list differential, the cheapest
  discriminating next step), B for re-evaluating a diagnosis (rebuild the
  timeline from primary records, "normal is not excluded"), C for a lab result
  (your own trend before the population range).
- **A challenger pass** before every conclusion: anchoring, premature closure,
  diagnostic momentum, a drug causing the symptom, sycophancy, must-not-miss.
- **Alarm features** change the differential and the order of tests.
- **Guidelines and drug labels are read, never recalled**, and cited.
- **A prescription is a hypothesis**, judged by its result.
- **The strongest model** does the deciding reasoning; a smaller one files
  papers and says when a question deserves the stronger model.
- Each problem being worked on is a project whose notes keep a persistent
  differential and a reading list.

## 2. Documents: the AI fills in forms for you

**The problem.** Every booking, visa form, bank form and office asks for the
same data: passport number, issue and expiry dates, ID numbers, address, tax
number. You look it up from scans each time, or the AI asks you, and you type
it from memory.

**The files.** [`projects/family-documents/family-documents.md`](../vault-template/projects/family-documents/family-documents.md):
one file per family, a section per person: personal info, contacts, passports
and IDs with numbers and dates, residence permits, business registration,
marriage, bank cards (last four digits). Shared for editing. The scans live in
the drive folder `2 - Areas/Family documents/`, never in the vault; each line
says where its scan is.

**The method.**
- Before filling anything, the AI reads the person's whole section and fills
  every field from it: a web form in the browser (Claude in Chrome, for one),
  an online check-in, an office's paperwork.
- It never asks for what is in the file, and never retypes from memory.
- A field the file could not answer is listed once, then added to the file.
- A renewed document supersedes the old one; old numbers stay struck through,
  because forms ask for them.
- PINs and passwords stay in a password manager, not in git.

## 3. Office visits

Placed right after documents because it is built from them.

**The problem.** A visit to an office or a bank in a language you don't speak:
you queue, the clerk asks questions you cannot follow, you forget one of the
three things you came for, or a paper.

**The files.** The skill [`projects/me/office-visit.md`](../vault-template/projects/me/office-visit.md),
and the data from the documents file.

**The method.** The AI prepares a one-page information sheet to hand over:
- a bold first line saying you don't speak the language, and what you do speak;
- your data **copied from the documents file**, never retyped;
- why you came, numbered;
- answers to the clerk's likely questions;
- the list of what you brought;
- no signature lines, no blanks; one page.

The calendar event for the visit holds only **"Bring:"** and **"What I'm here
for:"**, short enough to read in the queue.

## 4. Family finances

**The problem.** Money questions get a different answer from every AI and
every spreadsheet: one adds up the recent average, another the plan, a third
guesses. "Can we afford X?" has no single answer, and the budget lives in a
sheet nobody updates.

**The files.** [`projects/family-finances/`](../vault-template/projects/family-finances/family-finances.md):
- `plan.md`: the budget as a ledger, one entry per line: `monthly`, `annual`,
  `income`, `target`, each with an amount, and `from:` for a change mid-year
  (the latest line that has started is in force; the old one stays). The plan
  is the source of truth; a budget app's budgets are written from it.
- `categories.md`: what each category means, as rules, so every AI files a
  purchase the same way. A correction becomes a rule.
- `family-finances.md`: how money questions are answered, and the forecast's
  formula.
- Transactions and balances are **not** stored: they stay in the bank or budget
  app and are queried.

**The method.**
- **Budget months run salary day to salary day.**
- **One deterministic year-end forecast, computed by code** from the plan and
  the bank data: saved so far, plus income to come, minus the plan still to pay
  for (monthly lines by budget month, each counted whole, and what is left of
  each annual line). Money in the spending accounts pays for that plan first and
  is never counted as saved. Every AI quotes that number. Never two numbers; the
  recent pace may be shown on its own line, labelled as the pace.
- **"Can we afford X?"** is the forecast less X, against the target: one
  subtraction, and the AI says which lines could absorb it.
- A refund is money back in the category of what was refunded, never income.

## 5. Writing as me

**The problem.** AI drafts sound like an AI: a greeting, three paragraphs of
context, the ask at the end, words you would never use. You fix the same
things in every draft, in every app.

**The files.**
- [`projects/me/writing-voice.md`](../vault-template/projects/me/writing-voice.md):
  how you sound, as rules taken from your own corrections: always, never, by
  channel, by reader.
- [`projects/me/writing-method.md`](../vault-template/projects/me/writing-method.md):
  how a message is built. The base is Barbara Minto's pyramid (the answer
  first, then the grouped reasons, then the details) and Maxim Ilyakhov's
  information style from "Пиши, сокращай" (cut filler and evaluations, facts
  over adjectives, verbs over nouns, write for the reader).

**The method.** The AI reads both files before any message as you: a chat, an
email, a post, a reply. It gets every fact first, puts the point in the first
line, cuts, and checks the draft against the voice. **When you change a draft,
the rule your change teaches is written into the voice file the same turn**,
so the correction is made once, for every app.

## 6. Tastes and recommendations

**The problem.** Ask any AI for a book or a film and it suggests what you have
already read, or what everyone likes. It does not know why you loved the
things you loved.

**The files.**
- [`projects/me/taste.md`](../vault-template/projects/me/taste.md): standing
  preferences and the reasons behind them. Rules only.
- [`projects/me/taste-ledger.md`](../vault-template/projects/me/taste-ledger.md):
  everything read, watched or played, one entry each, with `kind` (book, film,
  series, game) and a verdict (`gamechanger`, `loved`, `mixed`, `waste`,
  `active`, `paused`, `dropped`, `refused`, `queued`) and a `why`.

**The method.** Both files are read before any recommendation. Nothing in the
ledger is suggested as new; `queued` and `refused` count too. Recommendations
are argued from the `why`s, not from popularity. A new item goes into the
ledger; only a preference that holds beyond one item goes into `taste.md`. A
`waste` verdict's `why` is a filter rule in waiting.

## 7. Trips

**The problem.** Every trip is planned from scratch: the AI forgets that you
never pay for seats, puts a flight in the calendar in the wrong time zone,
nobody remembers online check-in until the airport.

**The files.**
- [`projects/travel.md`](../vault-template/projects/travel.md): a shared area,
  **read as a skill before planning any trip**: how transfers go into the
  calendar (each leg its own event, each end in its own time zone), online
  check-in reminders, luggage, what you never pay for, where you stay.
- [`projects/me/plan-a-trip.md`](../vault-template/projects/me/plan-a-trip.md):
  the steps, in order.
- Each trip is a project, "Trip to <place>"
  ([example](../vault-template/projects/2027-03-trip-to-lisbon.md)): decisions,
  candidates, bookings with references.

**The method.** Read the travel rules and earlier trips' notes, check the
calendar and everyone's documents, propose two or three options with
trade-offs and a recommendation, put fixed-time legs in the calendar and
dated tasks for check-in, and after the trip copy what will stay true back
into `travel.md`.

## 8. A shared household for two people

**The problem.** Two people, two AIs, and each knows only half of the family:
one AI plans a trip without the other's constraints, documents and finances
are kept twice and drift.

**The files.** One vault for both:
- each person's own area: [`projects/me/`](../vault-template/projects/me/me.md)
  and [`projects/partner/`](../vault-template/projects/partner/partner.md),
  each with a profile their own AI reads first;
- shared areas, `access: edit`: [household](../vault-template/projects/household.md),
  [family documents](../vault-template/projects/family-documents/family-documents.md),
  [family finances](../vault-template/projects/family-finances/family-finances.md),
  [travel](../vault-template/projects/travel.md),
  [people](../vault-template/projects/people/people.md).

**The method.**
- **Every file has an owner.** Everyone reads and writes, unless the owner
  closed the file to writing (`access: read`); a closed file (`access: closed`: a gift list, a surprise)
  is seen by its owner alone. A file without these lines takes its folder's
  rule. The tool enforces it, and logs every read and write.
- Facts that belong to both keep `Shared / Me / Them / Unresolved`: a parked
  disagreement is not a consensus.
- **Each AI talks to its person in that person's language; a file keeps one
  language**, its owner's, so each file is searched in one language.
- Details: [method.md §12](method.md#12-two-people-one-vault-with-owners).
