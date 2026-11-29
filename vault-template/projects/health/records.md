---
project: health
---

# Health records

What was **measured**: lab values, imaging, endoscopy, pathology, an exam's
findings, a home measurement. Never a conclusion; that is an opinion. A
doctor's physical examination is a record (`kind: exam`): what was seen, felt
or heard, with who examined and when. The original paper or photo is on the
drive; `file:` says where.

## Entry shape

```markdown
## 2027-01-20 Lipid panel
kind: lab
date: 2027-01-20
source: <lab or clinic>
file: <where the PDF is: drive folder and file name>
verified: photo

- Total cholesterol 5.1 mmol/L (ref < 5.2)
- LDL 3.2 mmol/L (ref < 3.0), high
```

- **kind** (required): `lab` · `imaging` · `endoscopy` · `pathology` · `exam` · `self` (measured at home).
- **date** (required): YYYY-MM-DD of the measurement, not of the report.
- **source**: the lab, clinic or device. **by**: who ordered or performed it.
- **file**: where the original is kept.
- **verified**: how the values were checked against the original: `text`
  (typed from a text document), `photo` (read from a photo), `confirmed`
  (the owner checked it).

Values go as bullets under the entry, with units and the reference range as
printed. Copy what the paper says; interpret nowhere in this file.

```schema
under: Items
kind*: lab | imaging | endoscopy | pathology | exam | self
date*:
source:
by:
file:
verified: text | photo | confirmed
```

# Items
