"""Steam, for the UK.

Two open requests, no key:

- `IStoreQueryService/Query` lists every game, 1,000 at a time, and returns each
  one whole: tags, reviews, the Deck category, languages, the price and when a
  discount ends. 192 requests read the catalogue.
- `IStoreBrowseService/GetItems` returns the same for named games, up to 200.
"""

import datetime
import json
import urllib.parse

from games.http import fetch_json
from games.languages import pack

API = "https://api.steampowered.com"
CONTEXT = {"language": "english", "country_code": "GB"}
WANT = {"include_tag_count": 20, "include_reviews": True, "include_basic_info": True,
        "include_platforms": True, "include_supported_languages": True, "include_release": True}
PAGE = 1000
# Steam's numbers for languages (`elanguage`), as codes.
LANGUAGES = {0: "en", 1: "de", 2: "fr", 3: "it", 4: "ko", 5: "es", 6: "zh-hans", 7: "zh-hant", 8: "ru",
             9: "th", 10: "ja", 11: "pt", 12: "pl", 13: "da", 14: "nl", 15: "fi", 16: "no", 17: "sv",
             18: "hu", 19: "cs", 20: "ro", 21: "tr", 22: "pt-br", 23: "bg", 24: "el", 25: "ar",
             26: "uk", 27: "es-419", 28: "vi", 29: "id"}
# The order the catalogue is paged in. Steam's default order shifts between
# requests: read that way on 2026-10-10, 191,804 rows held 127,597 different
# games and a third of the catalogue was never seen. By app id it is stable.
BY_APPID = 2

# `steam_deck_compat_category`
DECK = {0: "untested", 1: "unsupported", 2: "playable", 3: "verified"}


def url(appid) -> str:
    return f"https://store.steampowered.com/app/{appid}"


def _call(service: str, body: dict) -> dict:
    q = urllib.parse.quote(json.dumps(body, separators=(",", ":")))
    return fetch_json(f"{API}/{service}/v1?input_json={q}").get("response") or {}


def page(start: int) -> tuple[list[dict], int]:
    """One page of the catalogue, parsed, and how many games Steam says there are."""
    r = _call("IStoreQueryService/Query", {
        "query": {"start": start, "count": PAGE, "sort": BY_APPID,
                  "filters": {"type_filters": {"include_games": True}}},
        "context": CONTEXT, "data_request": WANT})
    total = (r.get("metadata") or {}).get("total_matching_records") or 0
    return [g for g in map(parse, r.get("store_items") or []) if g], total


def items(appids: list[int]) -> list[dict]:
    """Named games, read now."""
    r = _call("IStoreBrowseService/GetItems", {
        "ids": [{"appid": int(a)} for a in appids[:200]], "context": CONTEXT, "data_request": WANT})
    return [g for g in map(parse, r.get("store_items") or []) if g]


def tag_names() -> dict[int, str]:
    r = fetch_json(f"{API}/IStoreService/GetTagList/v1?language=english").get("response") or {}
    return {int(t["tagid"]): t["name"] for t in r.get("tags") or []}


def parse(item: dict) -> dict | None:
    """One store item as the sync wants it, or None for what is not a game on sale
    to the public (unsuccessful lookups, hidden items, anything that is not type 0)."""
    if item.get("success") != 1 or item.get("type") != 0 or not item.get("name") or not item.get("appid"):
        return None
    reviews = (item.get("reviews") or {}).get("summary_filtered") or {}
    langs = [(LANGUAGES[l["elanguage"]], l) for l in item.get("supported_languages") or []
             if l.get("elanguage") in LANGUAGES]
    released = (item.get("release") or {}).get("steam_release_date")

    price = None
    option = item.get("best_purchase_option")
    if option and str(option.get("final_price_in_cents", "")).isdigit():
        final = int(option["final_price_in_cents"])
        base = int(option.get("original_price_in_cents") or final)
        ends = next((d.get("discount_end_date") for d in option.get("active_discounts") or []
                     if d.get("discount_end_date")), None)
        price = (max(base, final), final, None, ends if final < base else None)
    elif item.get("is_free"):
        price = (0, 0, None, None)

    return {
        "appid": int(item["appid"]),
        "name": item["name"],
        "description": (item.get("basic_info") or {}).get("short_description"),
        "rating": reviews.get("percent_positive"),
        "ratings": reviews.get("review_count") or 0,
        "deck": (item.get("platforms") or {}).get("steam_deck_compat_category") or 0,
        # Steam says, per language, whether the interface, the subtitles and the
        # spoken audio are in it. Text is either of the first two. No list at all
        # is Steam not saying, not a game in no language.
        **({"lang_text": pack(c for c, l in langs if l.get("supported") or l.get("subtitles")),
            "lang_subtitles": pack(c for c, l in langs if l.get("subtitles")),
            "lang_voice": pack(c for c, l in langs if l.get("full_audio"))}
           if langs else {"lang_text": None, "lang_subtitles": None, "lang_voice": None}),
        "release_date": (datetime.datetime.fromtimestamp(released, datetime.timezone.utc).strftime("%Y-%m-%d")
                         if released else None),
        "tags": [(int(t["tagid"]), int(t.get("weight") or 0)) for t in item.get("tags") or []],
        "price": price,
    }
