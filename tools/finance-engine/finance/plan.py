"""The plan: one markdown file, read into rows.

The file (`PLAN_FILE`) is written by you or by an agent; this module reads it,
and `with_amount` gives back its text with one amount changed. It knows the
shape of a line and nothing about any particular line: the categories, the
accounts and the amounts are all yours, in the file.

    ## 2026 · Flexible / Groceries
    kind: monthly
    amount: 40000 RSD
    from: 2026-07          (optional: in force from that month on)

A line that cannot be read is reported, never dropped.
"""

import re
from dataclasses import dataclass, field

from finance import config

FILE = "plan.md"
KINDS = ("monthly", "annual", "target", "income", "deposit", "receivable", "perimeter")

_HEAD = re.compile(r"^##\s+(?:(\d{4})\s*[·\-–—]\s*)?(.+?)\s*$")
_FIELD = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):[ \t]*(.*)$")
_MONEY = re.compile(r"^\s*([\d\s.,]*\d)\s*([A-Za-z]{3})\s*(?:[x×*]\s*(\d+))?\s*$")


@dataclass
class Line:
    year: int | None
    name: str
    kind: str
    amounts: list = field(default_factory=list)   # [(value, currency)], one per repeat
    start: str | None = None                      # 'YYYY-MM', for a monthly line
    fields: dict = field(default_factory=dict)


@dataclass
class Plan:
    lines: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    missing: bool = False

    def of(self, kind: str, year: int | None = None) -> list:
        return [l for l in self.lines if l.kind == kind and (year is None or l.year == year)]

    def years(self) -> list:
        return sorted({l.year for l in self.lines if l.year})

    def monthly_amount(self, name: str, year: int, month: int):
        """What a monthly line is in a given month: the latest version that has started."""
        best = None
        for l in self.of("monthly", year):
            if l.name != name or not l.amounts:
                continue
            start = l.start or f"{year}-01"
            if start <= f"{year}-{month:02d}" and (best is None or start >= best[0]):
                best = (start, l.amounts[0])
        return best[1] if best else None

    def names(self, kind: str, year: int) -> list:
        """Line names of a kind in a year, once each, in file order."""
        seen = []
        for l in self.of(kind, year):
            if l.name not in seen:
                seen.append(l.name)
        return seen

    def perimeter(self) -> Line | None:
        found = self.of("perimeter")
        return found[0] if found else None


def _number(text: str) -> float:
    return float(text.replace(" ", "").replace(" ", "").replace(",", ""))


def parse_money(text: str) -> list:
    """'40000 RSD' -> [(40000, 'RSD')]; '3000 EUR x4, 3500 EUR x8' -> twelve amounts."""
    out = []
    for part in text.split(","):
        m = _MONEY.match(part)
        if not m:
            raise ValueError(part.strip() or text)
        out.extend([(_number(m.group(1)), m.group(2).upper())] * int(m.group(3) or 1))
    return out


def parse(text: str) -> Plan:
    plan = Plan()
    for block in re.split(r"^(?=##\s)", text, flags=re.MULTILINE):
        if not block.startswith("## "):
            continue
        rows = block.splitlines()
        head = _HEAD.match(rows[0])
        fields = {}
        for row in rows[1:]:
            f = _FIELD.match(row)
            if not f:
                if row.strip():
                    break
                continue
            fields[f.group(1)] = f.group(2).strip()
        if "kind" not in fields:
            continue                      # a heading that is prose, not a line
        title = rows[0].lstrip("#").strip()
        kind = fields["kind"]
        if kind not in KINDS:
            plan.problems.append(f"'{title}' has kind `{kind}`; the kinds are {', '.join(KINDS)}.")
            continue
        line = Line(year=int(head.group(1)) if head.group(1) else None, name=head.group(2),
                    kind=kind, start=fields.get("from") or None, fields=fields)
        if kind != "perimeter":
            if line.year is None:
                plan.problems.append(f"'{title}' has no year. A line is headed `## 2026 · name`.")
                continue
            try:
                line.amounts = parse_money(fields.get("amount", ""))
            except ValueError as e:
                plan.problems.append(f"'{title}': the amount `{fields.get('amount', '')}` cannot be read "
                                     f"(at `{e}`). Write it as `40000 RSD` or `3000 EUR x4, 3500 EUR x8`.")
                continue
        if kind == "receivable" and not (re.fullmatch(r"\d{4}-\d{2}-\d{2}", fields.get("by", ""))
                                         and fields.get("payee")):
            plan.problems.append(f"'{title}': a receivable names whose debt it is and when it is expected back, "
                                 f"`payee: Alex` and `by: 2026-12-31`.")
            continue
        if line.start and not re.fullmatch(r"\d{4}-\d{2}", line.start):
            plan.problems.append(f"'{title}': `from: {line.start}` should be a month, like 2026-07.")
            continue
        plan.lines.append(line)
    return plan


def with_amount(text: str, kind: str, name: str, year: int, amount: str, month: str | None = None) -> tuple:
    """The file's text with one line's amount changed, and what was done, in words.

    An edit kept to the file's own rule: a monthly budget
    changed in the middle of a year is a *second* line with `from:`, so the
    months already lived keep the plan they were lived under. `month` is that
    month; without it the line is rewritten for the whole year. A category
    that had no line gets one. Raises ValueError, in words for a person.
    """
    amount = " ".join(amount.split()).upper()
    try:
        if len(parse_money(amount)) != 1:
            raise ValueError(amount)
    except ValueError:
        raise ValueError(f"'{amount}' is not an amount. Write a number and a currency: 40000 RSD, 3000 EUR.")
    blocks = re.split(r"^(?=##\s)", text, flags=re.MULTILINE)
    mine, last_of_year = [], None
    for i, block in enumerate(blocks):
        head = _HEAD.match(block.splitlines()[0]) if block.startswith("## ") else None
        if not head or not head.group(1) or int(head.group(1)) != year:
            continue
        got = dict(f.groups() for f in map(_FIELD.match, block.splitlines()[1:]) if f)
        if got.get("kind") == kind:
            last_of_year = i
            if head.group(2) == name:
                mine.append((got.get("from", "").strip() or f"{year}-01", i))
    new = f"## {year} · {name}\nkind: {kind}\namount: {amount}\n" + (f"from: {month}\n" if month else "") + "\n"
    if not mine:
        at = (last_of_year + 1) if last_of_year is not None else len(blocks)
        blocks[at - 1] = blocks[at - 1].rstrip("\n") + "\n\n"
        blocks.insert(at, new.replace(f"from: {month}\n", "") if month else new)
        return "".join(blocks), f"{name} has a {year} line now: {amount}"
    start, i = max(mine)
    if month and start < month:
        blocks[i] = blocks[i].rstrip("\n") + "\n\n"
        blocks.insert(i + 1, new)
        return "".join(blocks), f"{name} is {amount} from {month}; the earlier months keep their plan"
    blocks[i] = re.sub(r"^amount:.*$", f"amount: {amount}", blocks[i], count=1, flags=re.MULTILINE)
    return "".join(blocks), f"{name} is {amount}" + (f" from {start}" if start != f"{year}-01" else f" for {year}")


def load() -> Plan:
    path = config.PLAN_FILE
    try:
        return parse(path.read_text(encoding="utf-8"))
    except OSError:
        return Plan(missing=True)
