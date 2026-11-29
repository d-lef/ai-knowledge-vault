"""What a model is shown: the search and one game, as compact text.

Every answer ends with how old each store's data is, and says so loudly when a
sync has failed — a store that stopped answering must not read as an empty sale.
"""

import datetime

from games import db, languages, psn, query, steam, sync
from games.http import SourceError
from games.titles import norm, work

STALE_AFTER = 36 * 3600
STORE_NAMES = {db.PSN: "PlayStation", db.STEAM: "Steam"}
EDITION_NAMES = {"GAME_BUNDLE": "bundle", "PREMIUM_EDITION": "premium edition"}


def money(pence) -> str:
    if pence is None:
        return "no price"
    return "free" if pence == 0 else f"£{pence // 100}.{pence % 100:02d}"


def _day(ts) -> str:
    d = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)
    return f"{d.day} {d.strftime('%b')}"


def _price(base, final, ends_at) -> str:
    if final is None:
        return "no price"
    if base and final < base:
        until = f" until {_day(ends_at)}" if ends_at else ""
        return f"{money(final)} (−{(base - final) * 100 // base}% of {money(base)}{until})"
    return money(final)


def _count(n) -> str:
    return f"{n / 1000:.0f}k" if n >= 10000 else f"{n:,}"


def _one_language(code: str, kind: str, text, voice, subs=None) -> str | None:
    """What one store says of the language asked for, or None when it has not said."""
    name = languages.name(code)
    if kind == "subtitles":
        has = languages.has(subs, code)
        return None if has is None else f"{name} subtitles" if has else f"no {name} subtitles"
    t, v = languages.has(text, code), languages.has(voice, code)
    if t is None and v is None:
        return None
    if v:
        return f"{name} voice and text" if t else f"{name} voice"
    return f"{name} text" if t else f"no {name}"


def _languages(text, voice, subs=None) -> str:
    """Every language a store lists for a game, by kind."""
    parts = [f"{label}: " + ", ".join(languages.name(c) for c in found)
             for label, found in (("text", languages.unpack(text)), ("subtitles", languages.unpack(subs)),
                                  ("voice", languages.unpack(voice))) if found]
    return "; ".join(parts) if parts else "languages unknown"


def _pegi(pegi: str) -> str:
    """'18,fear,violence' -> 'PEGI 18: fear, violence'. What it is rated for is the useful part."""
    age, *why = pegi.split(",")
    why = [w.replace("_", " ") for w in why if w != "in_game_purchases"]
    return f"PEGI {age}" + (": " + ", ".join(why) if why else "")


def _players(players: str) -> str:
    return "1 player" if players.strip() == "1" else f"{players} players"


def ages(conn) -> str:
    """One line on how fresh each store's data is."""
    now, parts = db.now(), []
    for store, name in STORE_NAMES.items():
        good, last = db.last_run(conn, store)
        if not good:
            parts.append(f"{name}: NEVER SYNCED" + (f" (last try failed: {last['error']})" if last else ""))
            continue
        age = now - good["finished"]
        text = f"{name} {age // 3600} h old" if age >= 3600 else f"{name} {max(age // 60, 1)} min old"
        if age > STALE_AFTER:
            text += " — STALE"
        if last and last["id"] > good["id"] and not last["ok"] and not (last["error"] or "").startswith("partial"):
            text += f" — the last sync FAILED: {last['error']}"
        parts.append(text)
    return "Data: " + "; ".join(parts) + "."


def _row(r: dict, platform: str, listed_at: int, lang: dict | None = None) -> str:
    year = f" ({r['released'][:4]})" if r.get("released") else ""
    head = f"#{r['id']} {r['title']}{year}"
    if r.get("ledger"):
        head += f" \u2014 {r['ledger'].upper()} in your ledger"

    prices = []
    if r["pf"] is not None:
        edition = EDITION_NAMES.get(r["edition"])
        text = "PS " + _price(r["pb"], r["pf"], r["pe"]) + (f" [{edition}]" if edition else "")
        # A price no list carries is only as fresh as the last read of the game's page.
        if r["pseen"] and r["pseen"] < listed_at - STALE_AFTER:
            text += f" as of {_day(r['pseen'])}"
        prices.append(text)
    if r["sf"] is not None:
        prices.append("Steam " + _price(r["sb"], r["sf"], r["se"]))
    if r["deck"] is not None and platform != "ps5":
        prices.append(f"Deck {steam.DECK.get(r['deck'], 'untested')}")

    facts = []
    if r["ratings"]:
        facts.append(f"{r['rating']:.0f}% of {_count(r['ratings'])} on Steam" if r["rating"] is not None
                     else f"{_count(r['ratings'])} reviews on Steam")
    if r["pstars"]:
        facts.append(f"{r['pstar']:.1f}★ of {_count(r['pstars'])} on PS")
    # The language asked for: each store's own answer, named, and never one store's for the other.
    if lang:
        code, kind = lang["code"], lang["as"]
        if r["pf"] is not None and platform != "deck" and kind != "subtitles":
            said = _one_language(code, kind, r["ptext"], r["pvoice"])
            facts.append(f"{said} on PS" if said else
                         f"{languages.name(code)} on PS unknown (its page is not read yet)")
        if r["sf"] is not None and platform != "ps5":
            said = _one_language(code, kind, r["stext"], r["svoice"], r["ssubs"])
            facts.append(f"{said} on Steam" if said else f"{languages.name(code)} on Steam unknown")
    if r["pegi"]:
        facts.append(_pegi(r["pegi"]))
    if r["players"]:
        facts.append(_players(r["players"]))

    kinds = []
    if r["tags"]:
        kinds.append("Tags: " + ", ".join(r["tags"]))
    elif r["steam_appid"] is None:
        kinds.append("Not on Steam: no tags" + (f". PS genres: {r['genres']}" if r["genres"] else ""))
    lines = [head, " · ".join(prices)] + ([" · ".join(facts)] if facts else []) + kinds
    return "\n   ".join(lines)


def search(**filters) -> str:
    conn = db.connect()
    try:
        try:
            found = query.search(conn, **filters)
        except query.Refused as e:
            return str(e)
        rows, total, platform = found["rows"], found["total"], found["platform"]
        good, _ = db.last_run(conn, db.PSN)
        listed_at = good["started"] if good else 0
        notes = []
        if found["hidden"]:
            named = ", ".join(f"{t} ({v})" if v else t for t, v in found["hidden_titles"])
            more = found["hidden"] - len(found["hidden_titles"])
            notes.append(f"{found['hidden']} left out — already in your ledger: {named}"
                         + (f", and {more} more" if more > 0 else ""))
        if found["unseen"]:
            notes.append(f"{found['unseen']} PlayStation games that are not on Steam have no tags or reviews "
                         "and were dropped without being looked at. To see them, call again with "
                         "not_on_steam=true and without the tag and rating filters: they come "
                         "best-rated on PlayStation first, with their genres and PEGI")
        if found["unsupported"]:
            notes.append(f"{found['unsupported']} more match but Valve marks them unsupported on the Steam Deck, "
                         "so they were left out; platform 'any' shows them")
        if found["language_unknown"]:
            lang = found["language"]
            notes.append(f"{found['language_unknown']} more games pass the other filters, but whether they have "
                         f"{languages.name(lang['code'])} {lang['as']} is unknown: the store has not said yet "
                         "(a PlayStation game's languages are on its own page, and pages not read yet are read "
                         "a few each night; games_detail on one reads its page)")
        if found["untagged"]:
            notes.append(f"{found['untagged']} of the matches are not on Steam and have no tags; "
                         "the tag exclusion did not see them")
        if not rows:
            text = "No game matches."
            if found["emptied_by"]:
                key, n = found["emptied_by"]
                text += f" Without the {key.replace('_', ' ')} filter there would be {n}."
        else:
            first = found["offset"] + 1
            text = (f"{total} games match; showing {first}–{first + len(rows) - 1}, by {found['sort']}."
                    if total > len(rows) else f"{total} games match, by {found['sort']}.")
            text += "\n\n" + "\n".join(_row(r, platform, listed_at, found["language"]) for r in rows)
            if total > found["offset"] + len(rows):
                text += f"\n\nMore: the same call with offset={found['offset'] + len(rows)}."
        if notes:
            text += "\n\n" + "\n".join(f"Note: {n}." for n in notes)
        return text + "\n\n" + ages(conn) + (
            " Prices are from the nightly sync; games_detail checks one on the store itself." if rows else "")
    finally:
        conn.close()


def detail(game: str, live: bool = True) -> str:
    conn = db.connect()
    try:
        found = query.find(conn, game)
        if not found:
            return (f"NOT DONE. No game called '{game}' in the catalogue. "
                    "Search with games_search(text=...) for a shorter part of the name.")
        if len(found) > 1:
            return (f"Several games match '{game}'. Call again with the id:\n"
                    + "\n".join(f"#{g['id']} {g['title']}" for g in found))
        game_id = found[0]["id"]
        checked = _check_live(conn, game_id) if live else []
        g = query.game(conn, game_id)

        released = min((d for d in [*(c["release_date"] for c in g["concepts"]),
                                    *(o["release_date"] for o in g["offers"])] if d), default=None)
        lines = [f"#{g['id']} {g['title']}" + (f" ({released[:4]})" if released else "")]
        description = g["description"] or next((c["description"] for c in g["concepts"] if c["description"]), None)
        if description:
            lines.append(description[:400])
        lines.append("")

        for c in g["concepts"]:
            facts = [f"PlayStation, {(c['platforms'] or '').replace(',', ' & ')}"]
            if c["detail_at"] is None:
                facts.append("its page is not read yet: rating, languages, PEGI and other editions unknown")
            else:
                facts += [f for f in (c["genres"], c["pegi"] and _pegi(c["pegi"]),
                                      c["players"] and _players(c["players"])) if f]
            lines.append(" · ".join(facts) + " · " + psn.url(c["id"]))
            for o in g["offers"]:
                if o["store"] == db.PSN and o["concept_id"] == c["id"] and o["current"]:
                    lines.append("   " + _offer_line(o))
        for o in g["offers"]:
            if o["store"] == db.PSN and o["current"] and not o["concept_id"]:
                lines.append("PlayStation · " + psn.url(None, o["product_id"]))
                lines.append("   " + _offer_line(o))
        for o in g["offers"]:
            if o["store"] != db.STEAM:
                continue
            if not o["current"]:
                lines.append(f"Steam: no longer listed (last seen {_day(o['last_seen'])})")
                continue
            facts = ["Steam"]
            if o["ratings"]:
                facts.append(f"{o['rating']:.0f}% positive of {_count(o['ratings'])}" if o["rating"] is not None
                             else f"{_count(o['ratings'])} reviews")
            facts += [f"Deck {steam.DECK.get(o['deck'] or 0)}",
                      "languages: " + _languages(o["lang_text"], o["lang_voice"], o["lang_subtitles"])
                      if o["lang_text"] is not None else "languages unknown",
                      steam.url(o["product_id"])]
            lines.append(" · ".join(facts))
            lines.append("   " + _offer_line(o))
        lines.append("")
        if g["tags"]:
            lines.append("Tags (Steam players'): " + ", ".join(g["tags"]))
        elif g["steam_appid"] is None:
            lines.append("Not matched to a game on Steam, so no tags, no reviews, no Deck status. "
                         "An absent tag proves nothing here.")
        lines += checked
        lines.append(ages(conn))
        return "\n".join(lines)
    finally:
        conn.close()


def _offer_line(o: dict) -> str:
    """One thing that can be bought, and what we know of its price."""
    line = f"{o['name']}: " if o["store"] == db.PSN else ""
    line += _price(o["base"], o["final"], o["ends_at"])
    if o["final"] is None:
        return line + (" for you — unavailable, or for subscribers only" if o["store"] == db.PSN else "")
    if o["sub_final"] is not None:
        line += f" (subscribers: {money(o['sub_final'])} — not your price)"
    since = _day(o["watched_since"])
    line += (f". Lowest seen since {since}: {money(o['low'])} on {_day(o['low_at'])}"
             if o["low"] is not None and o["low"] < o["final"] else f". No lower price seen since {since}")
    if o["store"] == db.PSN:
        extra = []
        if o["ratings"]:
            extra.append(f"{o['rating']:.1f}★ of {_count(o['ratings'])}")
        if o["lang_text"] is not None or o["lang_voice"] is not None:
            extra.append("languages: " + _languages(o["lang_text"], o["lang_voice"]))
        if extra:
            line += " · " + " · ".join(extra)
    return line


# How many of a game's PlayStation versions are read from the store on a live check.
LIVE_PAGES = 2


def _check_live(conn, game_id: int) -> list[str]:
    """Read this game's prices from the stores now and store what came back.
    Returns the lines that say what was and was not checked."""
    now, said = db.now(), []
    g = conn.execute("SELECT steam_appid FROM game WHERE id = ?", (game_id,)).fetchone()
    if g["steam_appid"]:
        try:
            sync.store_steam(conn, steam.items([g["steam_appid"]]), now)
            said.append("Steam price checked on the store just now.")
        except SourceError as e:
            said.append(f"Steam could not be checked just now ({e}); its price is from the last sync.")
    concepts = conn.execute(
        "SELECT DISTINCT o.concept_id FROM offer o JOIN concept c ON c.id = o.concept_id "
        "WHERE o.game_id = ? AND o.store = ? AND o.last_seen >= ? ORDER BY c.platforms DESC LIMIT ?",
        (game_id, db.PSN, db.horizon(conn, db.PSN), LIVE_PAGES)).fetchall()
    concepts = [c[0] for c in concepts]
    if not concepts:
        # A game the store lists but whose editions are in no product list has no
        # offer yet, and so nothing ties it to this game but its name.
        mine = work(conn.execute("SELECT norm FROM game WHERE id = ?", (game_id,)).fetchone()[0])
        concepts = [c["id"] for c in conn.execute(
            "SELECT c.id, c.name FROM concept c WHERE c.last_seen >= ? "
            "AND NOT EXISTS (SELECT 1 FROM offer o WHERE o.concept_id = c.id)", (db.horizon(conn, db.PSN),))
            if work(norm(c["name"])) == mine][:LIVE_PAGES]
    read = 0
    for c in ((c,) for c in concepts):
        try:
            page = psn.concept(c[0])
        except SourceError as e:
            said.append(f"A PlayStation page could not be read just now ({e}); that price is from the last sync.")
            continue
        sync.store_concept_page(conn, c[0], page, now)
        # An edition the page has just named for the first time belongs to this game.
        conn.execute("UPDATE offer SET game_id = ?, matched = 'page' WHERE concept_id = ? AND game_id IS NULL",
                     (game_id, c[0]))
        conn.execute("UPDATE offer SET main = (product_id = ?) WHERE concept_id = ?",
                     (page.get("default_product"), c[0]))
        read += 1
    if read:
        said.append("PlayStation prices checked on the store just now.")
    conn.commit()
    query.rebuild(conn, game_id)
    return said
