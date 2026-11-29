"""One game is named differently in each store. This is how two names are compared.

`norm` is deliberately strict: it removes what a store adds to a name (trademark
signs, the platform, the edition) and nothing else. Two names match when their
norms are equal. There is no fuzzy matching: a wrong match puts
another game's tags on a game, which is worse than leaving it without any.
"""

import re
import unicodedata

_PLATFORM = re.compile(
    r"\b(ps4\s*(&|and)\s*ps5|ps5\s*(&|and)\s*ps4|ps5 version|ps4 version|for ps5|for ps4|ps5|ps4)\b")
_EDITION = re.compile(
    r"\b(?:(?:standard|digital deluxe|deluxe|ultimate|gold|complete|definitive|premium|"
    r"game of the year|goty|enhanced|special|collector s|launch|legendary|anniversary|"
    r"remastered|console|digital)\s+)?edition\b")
_SIGNS = dict.fromkeys(map(ord, "™®©"), None)


def norm(name: str) -> str:
    """The form of a name that two stores agree on. May be empty."""
    s = unicodedata.normalize("NFKD", (name or "").translate(_SIGNS))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = _PLATFORM.sub(" ", s)
    s = _EDITION.sub(" ", s)
    return " ".join(s.split())


# What marks a re-release of the same work, at the end of a name.
_RERELEASE = re.compile(
    r"(?: (?:the )?(?:final cut|director s cut|directors cut|developer s cut|definitive|remastered|remaster|"
    r"hd|complete|enhanced|special|ultimate|legendary|royal|gold|deluxe|premium|redux|"
    r"game of the year|goty|anniversary|windows|console|digital|standard)(?: edition)?)+$")


def work(normed: str) -> str:
    """A normed name without what marks a re-release: 'death stranding director s
    cut' is the work 'death stranding'. Looser than `norm`, so it is only ever
    a second try, and a number is never taken off — a sequel is another work."""
    return _RERELEASE.sub("", normed) or normed


_NUMBERED = re.compile(r"(?:\d+|i{1,3}|iv|vi{0,3}|ix|x)\b")


def in_series(normed: str, series: str) -> bool:
    """Is a normed name one of the numbered games of a series? 'mass effect 2' and
    'mass effect' are of the series 'mass effect'; 'mass effect andromeda' is not.
    A name that merely begins the same way is another game: it was treated as the
    same once, and a game never played was hidden as loved."""
    if normed == series or work(normed) == series:
        return True
    if not normed.startswith(series + " "):
        return False
    return bool(_NUMBERED.match(normed[len(series) + 1:]))


def display(name: str) -> str:
    """A store's name with the signs and the platform suffix taken off, for showing."""
    s = (name or "").translate(_SIGNS)
    s = re.sub(r"\s*[\(\[]?\b(PS4\s*(&|and)\s*PS5|PS5\s*(&|and)\s*PS4|PS5 Version|PS4 Version)\b[\)\]]?\s*$",
               "", s, flags=re.I)
    return " ".join(s.split()).strip(" -–:")
