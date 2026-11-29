"""Reading the catalogue: the search, and one game whole.

A result is a game, not something on a shelf: what is known about it from both
stores in one row — Steam players' tags and reviews, the Deck, the PlayStation
rating, PEGI and languages — with what it costs in each beside it. A sale is one
filter among the others; by default a search is over everything, best-reviewed
first.

The search reads one table, `listing`: a row per game, laid out for it. It is
worked out from the offers and prices by `rebuild` after every sync, and for one
game after a live check. Joining the offers at search time was tried first and
took up to twenty seconds on this CPU over 200,000 games; this takes a fraction
of one. The table holds nothing that is not in the others — drop it and
`rebuild` makes it again.

Three rules the search keeps:

- **It never dead-ends.** A tag that does not exist comes back with the nearest
  that do; an empty result says which filter emptied it.
- **Each store answers for itself about languages.** A PlayStation offer's
  languages come from its own UK product page and from nowhere else; until that
  page has been read the answer is unknown, and a search for a language says how
  many games it could not judge. Unknown is never taken for no.
- **A game with no tags is not a game without horror.** A PlayStation game that
  matched nothing on Steam has no tags and no reviews. Excluding a tag keeps it
  and counts it; requiring a tag or a rating drops it and counts it.
"""

import difflib

from games import db, languages
from games.titles import in_series, norm, work

PLATFORMS = ("any", "ps5", "deck")
SORTS = ("rating", "reviews", "discount", "price", "release")
MAX_LIMIT = 50

# A percentage of positive reviews means something from about this many.
RATED_FROM = 50
# How many of the games a search left out are named in its answer.
HIDDEN_NAMED = 15
# A tag is one of a game's main tags when it is among its strongest this many.
MAIN_TAGS = 5

LISTING = """
CREATE TABLE IF NOT EXISTS listing (
    id INTEGER PRIMARY KEY, title TEXT, norm TEXT, work TEXT, steam_appid INTEGER, released TEXT,
    concept_id TEXT, psn_id TEXT, edition TEXT, platforms TEXT, pb INTEGER, pf INTEGER, pe INTEGER,
    pseen INTEGER, ptext TEXT, pvoice TEXT, pstar REAL, pstars INTEGER,
    pegi TEXT, genres TEXT, players TEXT,
    sb INTEGER, sf INTEGER, se INTEGER, rating REAL, ratings INTEGER, deck INTEGER,
    stext TEXT, svoice TEXT, ssubs TEXT, blurb TEXT
);
CREATE INDEX IF NOT EXISTS listing_norm ON listing(norm);
CREATE INDEX IF NOT EXISTS listing_work ON listing(work);
"""
# A game's Steam offer, then its PlayStation side laid over it: the price is the
# main edition's — the game itself, not a bundle and not its online mode — and
# what the game's page said is taken from whichever edition carries it (the
# languages from the game itself first, when its page has been read).
_FROM_STEAM = """
INSERT INTO listing (id, title, norm, steam_appid, released, sb, sf, se, rating, ratings, deck, stext, svoice, ssubs)
SELECT g.id, g.title, g.norm, g.steam_appid, o.release_date, p.base, p.final, p.ends_at,
       o.rating, o.ratings, o.deck, o.lang_text, o.lang_voice, o.lang_subtitles
FROM offer o JOIN game g ON g.id = o.game_id LEFT JOIN price p ON p.id = o.price_id
WHERE o.store = 'steam-gb' AND o.last_seen >= :hs {only}
"""
_FROM_PSN = """
INSERT INTO listing (id, title, norm, steam_appid, released, concept_id, psn_id, edition, platforms,
                     pb, pf, pe, pseen, ptext, pvoice, pstar, pstars, pegi, genres, players)
SELECT g.id, g.title, g.norm, g.steam_appid, x.released, x.concept_id, x.product_id, x.edition, x.platforms,
       x.base, x.final, x.ends_at, x.seen, x.lang_text, x.lang_voice, x.rating, x.ratings,
       x.pegi, x.genres, x.players
FROM (SELECT o.game_id, o.concept_id, o.product_id, o.edition, COALESCE(o.platforms, c.platforms) AS platforms,
             p.base, p.final, p.ends_at, p.last_seen AS seen,
             MIN(c.release_date) OVER w AS released,
             FIRST_VALUE(o.lang_text) OVER (PARTITION BY o.game_id ORDER BY o.lang_text IS NULL,
                 COALESCE(o.main, 0) DESC, o.edition IS NOT 'FULL_GAME', o.id) AS lang_text,
             FIRST_VALUE(o.lang_voice) OVER (PARTITION BY o.game_id ORDER BY o.lang_voice IS NULL,
                 COALESCE(o.main, 0) DESC, o.edition IS NOT 'FULL_GAME', o.id) AS lang_voice,
             MAX(o.rating) OVER w AS rating, MAX(o.ratings) OVER w AS ratings,
             MAX(c.pegi) OVER w AS pegi, MAX(c.genres) OVER w AS genres, MAX(c.players) OVER w AS players,
             ROW_NUMBER() OVER (PARTITION BY o.game_id
                                ORDER BY p.final IS NULL, COALESCE(o.main, 0) DESC,
                                         o.edition IS NOT 'FULL_GAME', p.final, o.id) AS rn
      FROM offer o LEFT JOIN price p ON p.id = o.price_id LEFT JOIN concept c ON c.id = o.concept_id
      WHERE o.store = 'psn-gb' AND o.last_seen >= :hp AND o.game_id IS NOT NULL {only}
      WINDOW w AS (PARTITION BY o.game_id)) x
JOIN game g ON g.id = x.game_id
WHERE x.rn = 1
ON CONFLICT (id) DO UPDATE SET
    released = COALESCE(listing.released, excluded.released), concept_id = excluded.concept_id,
    psn_id = excluded.psn_id, edition = excluded.edition, platforms = excluded.platforms,
    pb = excluded.pb, pf = excluded.pf, pe = excluded.pe, pseen = excluded.pseen,
    ptext = excluded.ptext, pvoice = excluded.pvoice, pstar = excluded.pstar, pstars = excluded.pstars,
    pegi = excluded.pegi, genres = excluded.genres, players = excluded.players
"""


def _ready(conn) -> None:
    """Make sure `listing` is there and has today's columns. A table made by an
    older version of this file is made again rather than tripped over."""
    conn.executescript(LISTING)
    have = {r[1] for r in conn.execute("PRAGMA table_info(listing)")}
    if not {"blurb", "work", "pegi", "ptext", "ssubs"} <= have:
        rebuild(conn)


def rebuild(conn, game_id: int | None = None) -> None:
    """Work `listing` out again from the offers — all of it, or one game's row."""
    if game_id is not None:
        _ready(conn)
    args = {"hp": db.horizon(conn, db.PSN), "hs": db.horizon(conn, db.STEAM)}
    only = ""
    if game_id is None:
        conn.execute("DROP TABLE IF EXISTS listing")     # so a change to its shape needs nothing else
        conn.executescript(LISTING)
    else:
        conn.executescript(LISTING)
        conn.execute("DELETE FROM listing WHERE id = ?", (game_id,))
        only, args["g"] = "AND o.game_id = :g", game_id
    conn.execute(_FROM_STEAM.format(only=only), args)
    conn.execute(_FROM_PSN.format(only=only), args)
    rows = conn.execute("SELECT id, norm FROM listing" + (" WHERE id = ?" if game_id else ""),
                        (game_id,) if game_id else ()).fetchall()
    conn.executemany("UPDATE listing SET work = ? WHERE id = ?", [(work(r[1]), r[0]) for r in rows])
    # The name and the store's own words about the game, for `about`: what no tag covers.
    conn.execute(
        "UPDATE listing SET blurb = lower(title || ' ' || COALESCE("
        "(SELECT g.description FROM game g WHERE g.id = listing.id), "
        "(SELECT c.description FROM concept c WHERE c.id = listing.concept_id), ''))"
        + (" WHERE id = ?" if game_id else ""), (game_id,) if game_id else ())
    conn.commit()


# Per platform: what must be true of every row, and the price, the sale test
# and the discount that a filter or a sort means.
_PDISC = "(pb - pf) * 100 / NULLIF(pb, 0)"
_SDISC = "(sb - sf) * 100 / NULLIF(sb, 0)"
_SHAPE = {
    "ps5": dict(always="pf IS NOT NULL", price="pf", sale="pf < pb", disc=_PDISC),
    # On the Deck means it runs there: what Valve marks unsupported is not offered.
    # Untested stays — most small games are untested and run — and is shown as such.
    "deck": dict(always="sf IS NOT NULL AND COALESCE(deck, 0) != 1", price="sf", sale="sf < sb", disc=_SDISC),
    "any": dict(always="(pf IS NOT NULL OR sf IS NOT NULL)",
                price="MIN(COALESCE(pf, sf), COALESCE(sf, pf))",
                sale="(pf < pb OR sf < sb)",
                disc=f"MAX(COALESCE({_PDISC}, 0), COALESCE({_SDISC}, 0))"),
}
# What a language is asked as: the listing's PlayStation column and Steam column.
LANGUAGE_AS = {"text": ("ptext", "stext"), "voice": ("pvoice", "svoice"), "subtitles": (None, "ssubs")}
# Filters that only a game matched on Steam can pass or fail.
_NEEDS_STEAM = ("tags", "rating", "ratings")


class Refused(Exception):
    """The search cannot be run as asked. The message says what to ask instead."""


def tag_ids(conn, names) -> list[int]:
    known = {r["name"].lower(): r["tagid"] for r in conn.execute("SELECT tagid, name FROM tagname")}
    ids, unknown = [], []
    for name in names or []:
        tagid = known.get(str(name).strip().lower())
        if tagid is None:
            near = difflib.get_close_matches(str(name).lower(), known, n=5, cutoff=0.5) or \
                   [k for k in known if str(name).lower() in k][:5]
            unknown.append(f"'{name}'" + (f" — nearest: {', '.join(sorted(near))}" if near else ""))
        else:
            ids.append(tagid)
    if unknown:
        raise Refused("NOT DONE. No such tag: " + "; ".join(unknown)
                      + ". Tags are Steam's; use one of the nearest, or leave it out.")
    return ids


def _pence(pounds) -> int:
    return int(round(float(pounds) * 100))


def search(conn, platform: str = "any", text: str | None = None, on_sale: bool = False,
           max_price=None, min_discount=None, tags=None, not_tags=None, any_tags=None, not_main_tags=None,
           min_rating=None, min_ratings=None, language: str | None = None, language_as: str = "text", deck: str | None = None,
           released_after=None, about=None, not_on_steam: bool = False, min_stars=None, ledger=(),
           sort: str | None = None, limit: int = 20, offset: int = 0) -> dict:
    """Games that pass every filter. Returns rows, the total, and what the
    filters could not see. Raises `Refused` for a filter that cannot be applied.

    `ledger` is what the caller already knows of these games, as dicts of
    `title`, `verdict`, `series` (the title stands for several games) and
    `hide`. An entry with `hide` is left out and named in the answer; one
    without is shown, marked with its verdict. This module does not know what
    a verdict means — the caller decides which is which."""
    platform = (platform or "any").lower()
    if platform not in PLATFORMS:
        raise Refused(f"NOT DONE. platform is one of {', '.join(PLATFORMS)} — not '{platform}'.")
    sort = (sort or "rating").lower()
    if sort not in SORTS:
        raise Refused(f"NOT DONE. sort is one of {', '.join(SORTS)} — not '{sort}'.")
    shape = _SHAPE[platform]
    limit = max(1, min(int(limit or 20), MAX_LIMIT))
    offset = max(0, int(offset or 0))
    _ready(conn)

    # Each filter: (what it is called, SQL, parameters). Kept apart so that one
    # can be left out to see what it removed.
    f: list[tuple[str, str, list]] = []
    if text and norm(text):
        f.append(("text", "norm LIKE ?", [f"%{norm(text)}%"]))
    if on_sale:
        f.append(("on_sale", shape["sale"], []))
    if max_price is not None:
        f.append(("max_price", f"{shape['price']} <= ?", [_pence(max_price)]))
    if min_discount:
        f.append(("min_discount", f"{shape['disc']} >= ?", [int(min_discount)]))
    for tagid in tag_ids(conn, tags):
        f.append(("tags", "EXISTS (SELECT 1 FROM tag t WHERE t.game_id = listing.id AND t.tagid = ?)", [tagid]))
    for tagid in tag_ids(conn, not_tags):
        f.append(("not_tags", "NOT EXISTS (SELECT 1 FROM tag t WHERE t.game_id = listing.id AND t.tagid = ?)", [tagid]))
    one_of = tag_ids(conn, any_tags)
    if one_of:
        f.append(("tags", f"EXISTS (SELECT 1 FROM tag t WHERE t.game_id = listing.id "
                          f"AND t.tagid IN ({', '.join('?' * len(one_of))}))", one_of))
    # A tag anywhere among twenty says a game has some of it; among the first few,
    # that it is that kind of game. Excluding Puzzle anywhere removed a quarter of
    # all story-rich games; excluding it as a main tag removes the puzzle games.
    for tagid in tag_ids(conn, not_main_tags):
        f.append(("not_tags",
                  "NOT EXISTS (SELECT 1 FROM tag t WHERE t.game_id = listing.id AND t.tagid = ? AND "
                  f"(SELECT COUNT(*) FROM tag u WHERE u.game_id = t.game_id AND u.weight > t.weight) < {MAIN_TAGS})",
                  [tagid]))
    if min_rating is not None:
        f.append(("rating", "rating >= ?", [float(min_rating)]))
    if min_ratings is not None:
        f.append(("ratings", "ratings >= ?", [int(min_ratings)]))
    lang = None
    if language:
        try:
            code = languages.resolve(language)
        except ValueError as e:
            raise Refused(f"NOT DONE. {e}")
        kind = str(language_as or "text").lower()
        if kind not in LANGUAGE_AS:
            raise Refused("NOT DONE. language_as is 'text' (interface or subtitles), 'voice' or 'subtitles'.")
        if kind == "subtitles" and platform != "deck":
            raise Refused("NOT DONE. Subtitles apart from the interface are Steam's distinction; the PlayStation "
                          "Store lists on-screen text as one. Use language_as 'text', or platform 'deck'.")
        pcol, scol = LANGUAGE_AS[kind]
        # Each store answers for itself. A PlayStation release can lack a language
        # its Steam version has, and differs by country, so Steam's answer is never
        # used for a PlayStation offer.
        pm, pv = languages.sql_has(pcol, code) if pcol else ("0", [])
        sm, sv = languages.sql_has(scol, code)
        f.append(("language", *{"ps5": (pm, pv), "deck": (sm, sv), "any": (f"({pm} OR {sm})", pv + sv)}[platform]))
        # What the filter could not see: a store that has not said, where the other did not say yes.
        lang = {"code": code, "as": kind, "unknown": {
            "ps5": (f"{pcol} IS NULL", []), "deck": (f"{scol} IS NULL", []),
            "any": (f"NOT {pm} AND NOT {sm} AND ((pf IS NOT NULL AND {pcol} IS NULL) OR (sf IS NOT NULL AND {scol} IS NULL))",
                    pv + sv)}[platform]}
    if deck:
        level = {"verified": 3, "playable": 2}.get(str(deck).lower())
        if level is None:
            raise Refused("NOT DONE. deck is 'verified' or 'playable' (which includes verified).")
        f.append(("deck", "deck >= ?", [level]))
    if released_after:
        date = str(released_after)
        f.append(("released_after", "released >= ?", [date if len(date) > 4 else f"{date}-01-01"]))
    for phrase in about or ():
        if str(phrase).strip():
            f.append(("about", "blurb LIKE ?", [f"%{str(phrase).strip().lower()}%"]))
    if not_on_steam:
        f.append(("not_on_steam", "steam_appid IS NULL", []))
    if min_stars is not None:
        f.append(("stars", "pstar >= ?", [float(min_stars)]))
    # The ledger says "Disco Elysium"; the stores sell "Disco Elysium - The Final
    # Cut". A game you have played is the same work under any re-release name.
    known = [e for e in ledger or () if norm(e["title"])]
    hidden_works = {work(norm(e["title"])): e["verdict"] for e in known if e["hide"] and not e.get("series")}
    hidden_series = {norm(e["title"]): e["verdict"] for e in known if e["hide"] and e.get("series")}
    marked = {work(norm(e["title"])): e["verdict"] for e in known if not e["hide"]}
    if hidden_works:
        f.append(("ledger", f"work NOT IN ({', '.join('?' * len(hidden_works))})", sorted(hidden_works)))
    # An entry that stands for a series hides its numbered games, found by name
    # and judged one by one: beginning with the same words is not enough.
    hidden_ids: dict[int, str] = {}
    for series, verdict in hidden_series.items():
        for r in conn.execute("SELECT id, norm FROM listing WHERE norm = ? OR (norm >= ? AND norm < ?)",
                              (series, series + " ", series + "!")):
            if in_series(r["norm"], series):
                hidden_ids[r["id"]] = verdict
    if hidden_ids:
        f.append(("ledger", f"id NOT IN ({', '.join('?' * len(hidden_ids))})", sorted(hidden_ids)))

    def where(skip=(), extra="", extra_params=()):
        parts = [shape["always"]] + [sql for key, sql, _ in f if key not in skip] + ([extra] if extra else [])
        return (" AND ".join(f"({p})" for p in parts),
                [v for key, _, vals in f if key not in skip for v in vals] + list(extra_params))

    def count(skip=(), extra="", extra_params=()) -> int:
        clause, params = where(skip, extra, extra_params)
        return conn.execute(f"SELECT COUNT(*) FROM listing WHERE {clause}", params).fetchone()[0]

    order = {
        # Steam's score first; a game Steam does not have is placed by its PlayStation stars.
        "rating": f"CASE WHEN ratings >= {RATED_FROM} THEN rating END DESC NULLS LAST, "
                  f"CASE WHEN pstars >= {RATED_FROM} THEN pstar END DESC NULLS LAST, "
                  "ratings DESC NULLS LAST, pstars DESC NULLS LAST",
        "reviews": "ratings DESC NULLS LAST",
        "discount": f"{shape['disc']} DESC NULLS LAST, ratings DESC NULLS LAST",
        "price": f"{shape['price']} ASC, ratings DESC NULLS LAST",
        "release": "released DESC NULLS LAST",
    }[sort]
    clause, params = where()
    rows = [dict(r) for r in conn.execute(
        f"SELECT * FROM listing WHERE {clause} ORDER BY {order}, id LIMIT {limit} OFFSET {offset}", params)]
    total = count() if len(rows) == limit or offset else len(rows)

    keys = {key for key, _, _ in f}
    out = {"rows": rows, "total": total, "sort": sort, "platform": platform, "limit": limit, "offset": offset,
           "hidden": 0, "hidden_titles": [], "untagged": 0, "unseen": 0, "language_unknown": 0, "unsupported": 0,
           "emptied_by": None, "language": lang and {"code": lang["code"], "as": lang["as"]}}
    if platform == "deck":
        # Left out, so said: a game the ledger names must not simply vanish from the answer.
        clause, params = where()
        clause = clause.replace(shape["always"], "sf IS NOT NULL AND deck = 1", 1)
        out["unsupported"] = conn.execute(f"SELECT COUNT(*) FROM listing WHERE {clause}", params).fetchone()[0]
    for r in rows:
        r["ledger"] = marked.get(r["work"])
    if "ledger" in keys:
        out["hidden"] = count(skip=("ledger",)) - total
        # Named, not only counted: what was hidden says how good the filters are,
        # and a game hidden by mistake can be seen to be.
        ledger_sql = " AND ".join(f"({sql})" for key, sql, _ in f if key == "ledger")
        ledger_params = [v for key, _, vals in f if key == "ledger" for v in vals]
        clause, params = where(skip=("ledger",), extra=f"NOT ({ledger_sql})")
        for r in conn.execute(f"SELECT id, title, work FROM listing WHERE {clause} "
                              f"ORDER BY ratings DESC NULLS LAST LIMIT {HIDDEN_NAMED}", params + ledger_params):
            out["hidden_titles"].append((r["title"], hidden_works.get(r["work"]) or hidden_ids.get(r["id"])))
    if lang:
        # A PlayStation game's languages are on its own page, and not every page has been read yet.
        out["language_unknown"] = count(skip=("language",), extra=lang["unknown"][0], extra_params=lang["unknown"][1])
    if platform != "deck":
        if keys & set(_NEEDS_STEAM):
            # Dropped without being looked at: they have no tags and no reviews to test.
            out["unseen"] = count(skip=(*_NEEDS_STEAM, "not_tags"), extra="steam_appid IS NULL")
        elif "not_tags" in keys:
            out["untagged"] = count(extra="steam_appid IS NULL")
    if not total and keys:
        without = {key: count(skip=(key,)) for key in keys}
        best = max(without, key=without.get)
        if without[best]:
            out["emptied_by"] = (best, without[best])
    _tags(conn, rows)
    return out


def _tags(conn, rows: list[dict], top: int = 7) -> None:
    ids = [r["id"] for r in rows]
    found: dict[int, list[str]] = {}
    if ids:
        for r in conn.execute(
                f"SELECT t.game_id, n.name FROM tag t JOIN tagname n ON n.tagid = t.tagid "
                f"WHERE t.game_id IN ({', '.join('?' * len(ids))}) ORDER BY t.game_id, t.weight DESC", ids):
            found.setdefault(r[0], []).append(r[1])
    for r in rows:
        r["tags"] = found.get(r["id"], [])[:top]


def find(conn, ref) -> list[dict]:
    """Games a reference could mean: an id, a Steam app id as 'steam:<n>', or a
    name. The likeliest first; one row when it is certain."""
    _ready(conn)
    ref = str(ref).strip()
    if ref.lstrip("#").isdigit():
        return [dict(r) for r in conn.execute("SELECT id, title FROM game WHERE id = ?", (int(ref.lstrip("#")),))]
    if ref.lower().startswith("steam:") and ref[6:].strip().isdigit():
        return [dict(r) for r in conn.execute("SELECT id, title FROM game WHERE steam_appid = ?", (int(ref[6:]),))]
    key = norm(ref)
    if not key:
        return []
    # A game the PlayStation Store sells before one it does not; then the more played.
    ranked = ("SELECT id, title, pf IS NOT NULL AS on_ps, COALESCE(ratings, 0) AS played FROM listing "
              "WHERE {} ORDER BY on_ps DESC, played DESC LIMIT 8")
    rows = (conn.execute(ranked.format("norm = ?"), (key,)).fetchall()
            or conn.execute(ranked.format("work = ?"), (work(key),)).fetchall())
    if len(rows) > 1:
        first, second = rows[0], rows[1]
        if first["on_ps"] > second["on_ps"] or first["played"] >= 10 * max(second["played"], 1):
            rows = rows[:1]
    if not rows:
        rows = conn.execute(ranked.format("norm LIKE ?"), (f"%{key}%",)).fetchall()
    return [{"id": r["id"], "title": r["title"]} for r in rows]


def game(conn, game_id: int) -> dict | None:
    """One game whole: every offer with its price and the lowest we have seen, and the tags."""
    g = conn.execute("SELECT * FROM game WHERE id = ?", (game_id,)).fetchone()
    if not g:
        return None
    horizons = {db.PSN: db.horizon(conn, db.PSN), db.STEAM: db.horizon(conn, db.STEAM)}
    offers = []
    for o in conn.execute(
            "SELECT o.*, p.base, p.final, p.sub_final, p.ends_at FROM offer o "
            "LEFT JOIN price p ON p.id = o.price_id WHERE o.game_id = ? "
            "ORDER BY o.store, COALESCE(o.main, 0) DESC, p.final IS NULL, p.final, o.id", (game_id,)):
        o = dict(o)
        o["current"] = o["last_seen"] >= horizons.get(o["store"], 0)
        low = conn.execute("SELECT final, first_seen FROM price WHERE offer_id = ? ORDER BY final, first_seen LIMIT 1",
                           (o["id"],)).fetchone()
        since = conn.execute("SELECT MIN(first_seen), COUNT(*) FROM price WHERE offer_id = ?", (o["id"],)).fetchone()
        o["low"], o["low_at"] = (low[0], low[1]) if low else (None, None)
        o["watched_since"], o["price_changes"] = since[0], since[1]
        offers.append(o)
    tags = [r[0] for r in conn.execute(
        "SELECT n.name FROM tag t JOIN tagname n ON n.tagid = t.tagid WHERE t.game_id = ? ORDER BY t.weight DESC",
        (game_id,))]
    ids = sorted({o["concept_id"] for o in offers if o["concept_id"] and o["current"]})
    concepts = [dict(r) for r in conn.execute(
        f"SELECT * FROM concept WHERE id IN ({', '.join('?' * len(ids))}) ORDER BY platforms DESC", ids)] if ids else []
    return {**dict(g), "offers": offers, "tags": tags, "concepts": concepts}
