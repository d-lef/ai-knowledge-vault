"""The UK PlayStation Store, read through the store's own API.

The store has two things where a shopper sees one. A **concept** is a game:
*Red Dead Redemption 2*. A **product** is something you can buy: its standard
edition, its ultimate edition. Three requests are used, none needing a login:

- the **Browse list** of concepts — every game the store has, 12,572 for PS5 and
  PS4 on 2026-10-10. A row is a name and nothing about price.
- the **product lists** — the store's "PS5 games", "PS4 games" and "Deals"
  categories, with a price on every row. They cover 97% of the games and miss
  some well-known ones (the standard edition of *Red Dead Redemption 2*,
  *Undertale*), which is why they are not the catalogue. They are read because
  they are cheap: 75 requests refresh most prices every night.
- a **concept's page**, about 80 KB on the wire, with everything about one game:
  each edition and its price, when a sale ends, the star rating, the languages,
  PEGI and its descriptors, genres, players, the release date.

The lists are an unofficial API: a request names a stored query by a hash, and
Sony can change the hash. When it does, every list fails with an error naming
the query, the sync says so, and `GRID_HASH` has to be read again from the
store's own page (the network tab, operation `categoryGridRetrieve`).
"""

import json
import re
import time
import urllib.parse

from games.http import SourceError, fetch, fetch_json
from games.languages import pack


class NoGame(SourceError):
    """The store answered, and the game is not on its page: withdrawn from sale
    in this store. Not a refusal — the store is working (seen once: ten such
    pages in a row stopped a night's sync as if the store had shut us out)."""

LOCALE = "en-GB"
API = "https://web.np.playstation.com/api/graphql/v1/op"
GRID_HASH = "4ce7d410a4db2c8b635a48c1dcec375906ff63b19dadd87e073f8fd0c0481d35"
PAGE = 300
# Between two list requests, and how long to wait when the store says it is busy.
LIST_PAUSE = 1.0
BUSY_WAITS = (30, 120, 300)

PLATFORMS = ("PS5", "PS4")          # the PS5 runs PS4 games, so both
BROWSE = "28c9c2b2-cecc-415c-9a08-482a605cb104"
# A list answers for at most this many rows, so Browse is read one platform at a time.
LIST_LIMIT = 10000
PRODUCT_LISTS = {
    "PS5 games": "4cbf39e2-5749-4970-ba81-93a489e4570c",
    "PS4 games": "44d8bb20-653e-431e-8ad0-c0a365f68d2f",
    "Deals": "3f772501-f6f8-49b7-abac-874a88ca4897",
}

# What is kept of a product list. Add-ons, passes and currency are not.
EDITIONS = {"FULL_GAME", "GAME_BUNDLE", "PREMIUM_EDITION"}


def url(concept_id: str | None, product_id: str | None = None) -> str:
    if concept_id:
        return f"https://store.playstation.com/en-gb/concept/{concept_id}"
    return f"https://store.playstation.com/en-gb/product/{product_id}"


def money(text) -> int | None:
    """'£54.99' -> 5499, 'Free' -> 0, anything else ('Included', 'Unavailable') -> None."""
    if not isinstance(text, str):
        return None
    if text.strip().lower() == "free":
        return 0
    m = re.fullmatch(r"£\s*([\d,]+)(?:\.(\d{2}))?", text.strip())
    return int(m.group(1).replace(",", "")) * 100 + int(m.group(2) or 0) if m else None


def _branded(pr: dict) -> bool:
    return bool(pr.get("isTiedToSubscription")
                or [b for b in (pr.get("serviceBranding") or []) if b and b != "NONE"])


def price_of(pr: dict | None) -> tuple[int, int, int | None] | None:
    """(base, final, sub_final) in pence from a list row's price, or None when
    the store is not selling it to someone without a subscription.

    The user is taken to have no PS Plus, so `final` is never a subscriber's price:
    where the store shows one, `final` is the base price and the subscriber's
    goes in `sub_final`.
    """
    if not pr:
        return None
    base, shown = money(pr.get("basePrice")), money(pr.get("discountedPrice"))
    if _branded(pr):
        return (base, base, shown) if base else None
    # A free upgrade for owners of the PS4 version is listed as a free product.
    if pr.get("upsellText") == "Upgrade" or "upgrade" in (pr.get("discountText") or "").lower():
        return None
    final = shown if shown is not None else base
    if final is None:
        return None
    return (base if base is not None else final, final, None)


def _grid(category: str, offset: int, platform: str | None = None, size: int = PAGE) -> dict:
    q = urllib.parse.urlencode({
        "operationName": "categoryGridRetrieve",
        "variables": json.dumps({"id": category, "pageArgs": {"size": size, "offset": offset},
                                 "sortBy": None, "facetOptions": [],
                                 "filterBy": [f"targetPlatforms:{platform}"] if platform else []},
                                separators=(",", ":")),
        "extensions": json.dumps({"persistedQuery": {"version": 1, "sha256Hash": GRID_HASH}},
                                 separators=(",", ":")),
    })
    # The store answers 200 with an error inside when it is shedding load
    # ("Breaker is open", seen 2026-10-10 on the second full read within half an
    # hour). That passes; a changed hash does not, so only the first is waited out.
    errors = ""
    for wait in (*BUSY_WAITS, None):
        answer = fetch_json(f"{API}?{q}", {"x-psn-store-locale-override": LOCALE,
                                           "content-type": "application/json"})
        grid = (answer.get("data") or {}).get("categoryGridRetrieve")
        if grid:
            time.sleep(LIST_PAUSE)
            return grid
        found = answer.get("errors") or []
        errors = "; ".join(e.get("message", "") for e in found)[:300]
        # A request the store calls wrong (400, "Incorrect offset/limit") is
        # wrong on every try; waiting it out cost seven minutes a night (2026-11).
        wrong = any(isinstance(e.get("statusCode"), int) and 400 <= e["statusCode"] < 500
                    and e["statusCode"] != 429 for e in found)
        if wait is None or wrong or "persisted" in errors.lower() or "not found" in errors.lower():
            break
        time.sleep(wait)
    raise SourceError(
        "The PlayStation Store refused the list request"
        + (f": {errors}" if errors else "")
        + (". The hash in games/psn.py is out of date." if "persisted" in errors.lower() else ""))


def _rows(category: str, kind: str, platform: str | None = None):
    """Every row of a list. A list answers for at most LIST_LIMIT rows and
    refuses a page that reaches past them, so a list that long is read one
    platform at a time: the Deals list hit 10,000 in the November sale and
    every night's read failed at the last page (2026-11-15)."""
    grid = _grid(category, 0, platform)
    total = (grid.get("pageInfo") or {}).get("totalCount") or 0
    if total >= LIST_LIMIT:
        if platform:
            raise SourceError(f"The PlayStation Store lists {total} or more {platform} rows in list {category}, "
                              "which is all a list will answer for; it has to be split further")
        seen: set = set()
        for one in PLATFORMS:
            for row in _rows(category, kind, one):
                if row.get("id") is None or row["id"] not in seen:
                    seen.add(row.get("id"))
                    yield row
        return
    offset = 0
    while True:
        rows = grid.get(kind) or []
        yield from rows
        if (grid.get("pageInfo") or {}).get("isLast") or not rows:
            return
        offset += PAGE
        # The cap is on offset + size, not on the rows that exist: with 9,908
        # PS5 games the page at 9,900 asked for rows to 10,200 and the store
        # refused the whole list. The last page asks only for what fits.
        size = min(PAGE, LIST_LIMIT - offset)
        if size <= 0:
            return
        grid = _grid(category, offset, platform, size)


def concepts(platform: str):
    """Every game of one platform, from Browse: {concept_id, name, product_ids}."""
    for c in _rows(BROWSE, "concepts", platform):
        if c.get("id") and c.get("name"):
            yield {"concept_id": str(c["id"]), "name": c["name"],
                   "product_ids": [p["id"] for p in c.get("products") or [] if p.get("id")]}


def products(name: str):
    """One product list: dicts with a price, ready for `sync.store_products`."""
    for p in _rows(PRODUCT_LISTS[name], "products"):
        if p.get("storeDisplayClassification") in EDITIONS and p.get("id") and p.get("name"):
            yield {"product_id": p["id"], "name": p["name"],
                   "edition": p["storeDisplayClassification"],
                   "platforms": ",".join(p.get("platforms") or []),
                   "price": price_of(p.get("price"))}


def _find(obj, key):
    """The first value under `key` anywhere inside a nested answer."""
    if isinstance(obj, dict):
        if key in obj and obj[key] is not None:
            return obj[key]
        obj = obj.values()
    elif not isinstance(obj, list):
        return None
    for v in obj:
        found = _find(v, key)
        if found is not None:
            return found
    return None


def _text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html or "").split())


# A button on a game's page that is not a way to buy the game. A free trial is
# offered beside the real price with a price of nothing; taking the cheapest
# button once made *Mass Effect: Andromeda* free (2026-10-10).
_NOT_A_SALE = ("TRIAL", "DEMO", "UNAVAILABLE")


def edition_price(cache: dict, product_id: str) -> tuple[int, int, int | None, int | None] | None:
    """(base, final, sub_final, ends_at) for one edition, from the buttons on its
    game's page — or None when only subscribers can have it, or nobody can."""
    own = sub = None
    for key, cta in cache.items():
        pr = cta.get("price") if key.startswith("GameCTA:") and f":{product_id}-" in key else None
        if not isinstance(pr, dict) or not isinstance(pr.get("discountedValue"), int):
            continue
        if any(word in str(cta.get("type") or key).upper() for word in _NOT_A_SALE):
            continue
        base = pr["basePriceValue"] if isinstance(pr.get("basePriceValue"), int) else pr["discountedValue"]
        if _branded(pr):
            sub = pr["discountedValue"] if sub is None else min(sub, pr["discountedValue"])
        elif own is None or pr["discountedValue"] < own[1]:
            end = str(pr.get("endTime") or "")
            own = (base, pr["discountedValue"], int(end) // 1000 if end.isdigit() and pr["discountedValue"] < base else None)
    return (own[0], own[1], sub, own[2]) if own else None


def languages(prod: dict) -> dict:
    """What an edition's page says of its languages: on-screen text (the store does
    not separate the interface from subtitles) and spoken. A list the page leaves
    out or leaves empty is not said, so it stays unknown."""
    out = {}
    for key, col in (("screenLanguages", "lang_text"), ("spokenLanguages", "lang_voice")):
        found = _find(prod, key)
        if isinstance(found, list) and found:
            out[col] = pack(found)
    return out


def concept(concept_id: str) -> dict:
    """One game's own page, read now: what is true of the game, and each of its
    editions with what it costs someone without a subscription."""
    html = fetch(url(concept_id))
    cache: dict = {}
    for m in re.finditer(r'<script id="env:[^"]+" type="application/json">(.*?)</script>', html, re.S):
        try:
            part = json.loads(m.group(1)).get("cache") or {}
        except ValueError:
            continue
        for k, v in part.items():
            if isinstance(v, dict):
                cache.setdefault(k, {}).update(v)
    con = cache.get(f"Concept:{concept_id}")
    if not con:
        raise NoGame(f"The PlayStation Store's page for game {concept_id} has no game on it")

    out: dict = {"name": con.get("name"), "products": [],
                 "default_product": ((con.get("defaultProduct") or {}).get("__ref") or "").removeprefix("Product:") or None}
    rating = con.get("contentRating") or {}
    if rating.get("name"):
        # 'PEGI_18' and 'PEGI_FEAR' -> '18,fear,...': the age first, then what it is for.
        words = [rating["name"]] + sorted(d.get("name", "") for d in rating.get("descriptors") or [])
        out["pegi"] = ",".join(w.removeprefix("PEGI_").lower() for w in words if w)
    genres = list(dict.fromkeys(g.get("value") for g in con.get("localizedGenres") or [] if g.get("value")))
    if genres:
        out["genres"] = ", ".join(genres)
    released = (con.get("releaseDate") or {}).get("value")
    if isinstance(released, str):
        out["release_date"] = released[:10]
    common = (con.get("compatibilityNoticesByPlatform") or {}).get("Common") or []
    players = next((n.get("value") for n in common if n.get("type") == "NO_OF_PLAYERS"), None)
    if players:
        out["players"] = str(players)
    texts = {d.get("type"): d.get("value") for d in con.get("descriptions") or []}
    if texts.get("SHORT") or texts.get("LONG"):
        out["description"] = _text(texts.get("SHORT") or texts.get("LONG"))[:500]

    default = (con.get("defaultProduct") or {}).get("__ref")
    refs = list(dict.fromkeys([default, *(r.get("__ref") for r in con.get("products") or [])]))
    for ref in refs:
        prod = cache.get(ref or "")
        if not prod or not prod.get("id") or not prod.get("name"):
            continue
        pid = prod["id"]
        item = {"product_id": pid, "name": prod["name"],
                # The default product often comes without a classification; it is the game.
                "edition": prod.get("storeDisplayClassification") or ("FULL_GAME" if ref == default else None),
                "platforms": ",".join(prod.get("platforms") or con.get("platforms") or [])}
        if (stars := _find(prod, "averageRating")) is not None:
            item["rating"], item["ratings"] = float(stars), int(_find(prod, "totalRatingsCount") or 0)
        item.update(languages(prod))

        item["price"] = edition_price(cache, pid)
        out["products"].append(item)
    return out
