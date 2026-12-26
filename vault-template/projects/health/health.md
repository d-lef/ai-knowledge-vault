---
project: health
status: area
---

# Health

The owner's health: what is true about their body, kept as facts. **Before
reasoning about any symptom, result, doctor, drug or treatment, read
[method](method.md).**

Beside this file, three ledgers:
- [records](records.md): what was **measured** (labs, imaging, endoscopy, pathology, exams)
- [opinions](opinions.md): what a clinician **concluded**, each with a status
- [medications](medications.md): what was **taken**, and how faithfully

This file keeps facts only: the owner's own words, what doctors said (summarised,
with a pointer to the opinion), conditions, allergies, the current protocol. The
AI's readings, hypotheses and experiments go in the project working on a problem.

## Baseline
- Born: see `projects/me/me` · Height: <cm> · Blood type: <if known> *(document)*
- Allergies: <none known / list> *(direct, as_of YYYY-MM-DD)*

## Conditions
- <condition>: since <year>; see opinions › <heading> *(document)*

## Current protocol
- <what the owner does now and why> *(direct, as_of YYYY-MM-DD)*

## Problems being worked on
<!-- One line per open problem, linking to its project, e.g.
- Recurring headaches: `projects/2027-02-fix-the-headaches` (Fix the headaches; an example, no such file here) -->

## Doctors and clinics
- <name, specialty, where, how to book>; person file in `projects/people/` if they matter beyond one visit *(direct)*
