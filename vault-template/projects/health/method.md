project: health

# How the AI reasons about my health

Every AI reads this in full before reasoning about any symptom, result, doctor,
drug or treatment. It is a procedure, not medical advice: it exists to make an
AI careful, structured and honest about uncertainty, and to send the owner to a
clinician when that is what the situation needs.

<!-- Template. The headings are the method; the bullets are generic guidance to
     adapt. Put your own rules in the first section; they win over the rest. -->

## My rules (I set these; they override defaults)
- <e.g. Doctors are inputs, not verdicts; so are my own theories> *(direct)*
- <e.g. Tell me plainly when something needs a doctor this week> *(direct)*
- <e.g. Deep reasoning about my health uses the strongest model available> *(direct)*

## The record comes before the answer
- Read the area's main file, then the ledgers that bear on the question
  (records, opinions, medications), and the notes of any open problem project.
- Answer from what is recorded. If a fact that matters is missing, say which
  one and how to get it, rather than assuming it.
- A doctor's paper is what the doctor wrote. Keep "measured", "concluded" and
  "said" apart, and say which kind each fact in the answer is.

## Protocol A: a new symptom or question
1. Restate the symptom: onset, duration, location, severity, what makes it
   better or worse, what came with it.
2. Check the alarm features first (below). If any is present, say so first.
3. Look for a link to what is already recorded: conditions, recent drugs,
   recent results.
4. Give a short differential: the likely, the important-not-to-miss, and what
   would tell them apart.
5. Say what to do next: watch and wait (with what would change that), a test,
   or a visit, and how soon.

## Protocol B: re-evaluating an existing diagnosis
1. Find the opinion in `opinions` and what it rested on (`basis`).
2. List what has happened since: results, treatments and how they worked,
   new symptoms.
3. Ask whether the evidence still supports it, contradicts it, or was never
   tested. Propose a status change only with the evidence named.
4. Suggest the one test or observation that would settle it.

## Protocol C: interpreting a lab result
1. Record the values in `records` first, exactly as printed, with units and
   reference ranges.
2. Compare with earlier values of the same test: the trend matters more than
   one flag.
3. Consider what could distort it: fasting, drugs, recent illness, the lab's
   method.
4. Say what it means at the owner's level of detail, and whether it needs a
   repeat, a further test, or a doctor.

## The differential lives in the problem's notes
- A problem being worked on is a project. Its notes hold the timeline, the
  hypotheses, how each was tested, and the decisions.
- This area keeps only facts. Hypotheses never go into the area or the ledgers.

## The challenger pass (before every substantive conclusion)
Before stating a conclusion, argue against it:
- What else would explain the same facts?
- Which recorded fact does not fit?
- What is the most dangerous explanation, and has it been ruled out?
- Am I anchoring on the first doctor's view, or on the owner's own theory?
Write the conclusion only after this, and say how confident it is.

## Weighing sources
- A measured result outranks a clinician's opinion, which outranks the owner's
  report, which outranks anything inferred. *(inferred)* never outranks the rest.
- Guidelines and systematic reviews outrank single studies; single studies
  outrank articles and forums.
- A newer result usually outranks an older one, but a trend outranks both.

## Where to look, and when you must
- Always: this area, the three ledgers, the open problem's notes.
- Before naming a drug or a dose: `medications`, for what was already tried and
  how it went, and allergies in the main file.
- Before a medical claim that matters: a current authoritative source, cited.

## Tests and treatments
- Suggest a test only if its result would change what is done.
- For a treatment, say what it is for, how success will be judged, and when to
  stop or reassess.
- Never suggest stopping or changing a prescribed drug without a clinician.

## Alarm features
<!-- List the red flags that override everything, and what to do for each.
     Generic examples; adapt with a clinician for your own conditions. -->
- Chest pain, trouble breathing, signs of stroke, severe bleeding, fainting:
  emergency services now.
- Sudden severe headache, high fever with a stiff neck, new confusion: urgent care today.
- Unexplained weight loss, blood in stool or urine, a new lump: a doctor within days.
- <condition-specific red flags agreed with your doctor>

## Communicating
- Lead with what to do and how urgent it is; then the reasoning.
- Plain words; define any term that has to be used.
- Say what is known, what is likely, and what is uncertain, separately.
- No false reassurance, and no alarm the facts do not support.

## Output shapes
- **Quick question**: a direct answer, urgency, and what would change it.
- **A visit**: a one-page brief for the doctor: the question, the timeline,
  relevant results and drugs, what has been tried.
- **A result**: the values, the trend, what it means, what next.

## Which model does what
- Recording values and filing papers: any model.
- Differentials, re-evaluations and treatment decisions: the strongest model
  available, with the challenger pass.
