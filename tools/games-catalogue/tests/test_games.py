"""The games catalogue on a handful of games small enough to check by hand. No network."""
import sys, tempfile
from pathlib import Path

root = Path(tempfile.mkdtemp(prefix="games-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from games import db
db.DB_PATH = root / "games.db"
from games import match, psn, query, report, steam, sync
from games.titles import norm, work, display

ok = fails = 0
def check(name, cond, detail=""):
    global ok, fails
    ok, fails = ok + bool(cond), fails + (not cond)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"\n      {str(detail)[:900]}"))

# --- names ------------------------------------------------------------------
check("the platform and the signs come off a name",
      norm("Marvel's Guardians of the Galaxy PS4 & PS5") == norm("Marvel’s Guardians of the Galaxy™"),
      (norm("Marvel's Guardians of the Galaxy PS4 & PS5"), norm("Marvel’s Guardians of the Galaxy™")))
check("an edition is the same game", norm("Hogwarts Legacy: Digital Deluxe Edition") == norm("Hogwarts Legacy"))
check("a sequel is not", norm("The Talos Principle 2") != norm("The Talos Principle"))
check("punctuation does not separate two names",
      norm("BraveDungeon: The Meaning of Justice") != norm("Brave Dungeon - The Meaning of Justice -")
      and norm("Brave Dungeon: The Meaning of Justice") == norm("Brave Dungeon - The Meaning of Justice -"))
check("accents fold", norm("Pokémon") == "pokemon")
check("a name is shown without the platform", display("Stray Souls™ PS4 & PS5") == "Stray Souls")
check("a re-release is the same work", work(norm("DEATH STRANDING DIRECTOR’S CUT")) == "death stranding"
      and work(norm("Disco Elysium - The Final Cut")) == "disco elysium" and work(norm("Dark Souls: Remastered")) == "dark souls")
check("a sequel is not the same work, and a name is never emptied",
      work(norm("The Talos Principle 2")) == "the talos principle 2" and work("special") == "special" and work("gold rush") == "gold rush")

# --- what the PlayStation list says a thing costs ------------------------------
P = psn.price_of
check("a plain price", P(dict(basePrice="£54.99", discountedPrice="£8.24", serviceBranding=["NONE"])) == (5499, 824, None))
check("free to play", P(dict(basePrice="Free", discountedPrice="Free", isFree=True, serviceBranding=["NONE"])) == (0, 0, None))
check("included with a subscription is not your price",
      P(dict(basePrice="£7.99", discountedPrice="Included", isTiedToSubscription=True, serviceBranding=["PS_PLUS"])) == (799, 799, None))
check("a trial for subscribers of a thing with no price is not for sale",
      P(dict(basePrice="Game Trial", discountedPrice="Game Trial", isTiedToSubscription=True, serviceBranding=["PS_PLUS"])) is None)
check("a free upgrade is not a free game",
      P(dict(basePrice=None, discountedPrice="Free", discountText="Free PS5 upgrade", isFree=True, serviceBranding=["NONE"])) is None)
check("unavailable has no price", P(dict(basePrice="Unavailable", discountedPrice="Unavailable")) is None and P({}) is None)
check("an upsell to subscribers leaves the price alone",
      P(dict(basePrice="£9.99", discountedPrice="£4.19", serviceBranding=["NONE"], upsellServiceBranding=["PS_PLUS"], upsellText="Extra 10%")) == (999, 419, None))

# --- what a game's page says an edition costs ----------------------------------------
def cta(kind, pid, base, final, end=None, brand="NONE", tied=False):
    return {f"GameCTA:{kind}:X:{pid}-E001": dict(type=kind, price=dict(
        basePriceValue=base, discountedValue=final, endTime=end, serviceBranding=[brand], isTiedToSubscription=tied))}
page = {**cta("DOWNLOAD_TRIAL", "EP-A", 0, 0), **cta("ADD_TO_CART", "EP-A", 1799, 539, "1792623540000"),
        **cta("UPSELL_EA_ACCESS_DISCOUNT", "EP-B", 3499, 3149, brand="EA_ACCESS"), **cta("ADD_TO_CART", "EP-B", 3499, 3499),
        **cta("UPSELL_PS_PLUS_GAME_CATALOG", "EP-C", 1199, 0, brand="PS_PLUS", tied=True),
        **cta("DOWNLOAD", "EP-D", 0, 0)}
check("a free trial beside the price is not the price", psn.edition_price(page, "EP-A") == (1799, 539, None, 1792623540), psn.edition_price(page, "EP-A"))
check("a subscriber's discount is kept apart from your price", psn.edition_price(page, "EP-B") == (3499, 3499, 3149, None))
check("what only subscribers can have has no price for you", psn.edition_price(page, "EP-C") is None)
check("a game that is free is free", psn.edition_price(page, "EP-D") == (0, 0, None, None))

# --- a list longer than the store will answer for ---------------------------------
# The store answers nothing past row 10,000 and refuses a page reaching past it
# ("Incorrect offset/limit"): the Deals list hit that in November 2026.
LISTED = {None: [f"P{i}" for i in range(10500)], "PS5": [f"P{i}" for i in range(6000)],
          "PS4": [f"P{i}" for i in range(4000, 10500)]}
asked = []
def fake_grid(category, offset, platform=None, size=psn.PAGE):
    rows = LISTED[platform]
    # The store's rule: offset + size may not pass the limit, however many rows exist.
    if offset + size > psn.LIST_LIMIT:
        raise psn.SourceError("Incorrect offset/limit")
    asked.append((platform, offset))
    page = rows[offset:offset + size]
    return {"products": [{"id": p} for p in page],
            "pageInfo": {"totalCount": min(len(rows), psn.LIST_LIMIT), "isLast": offset + size >= len(rows)}}
real_grid, psn._grid = psn._grid, fake_grid
got = [r["id"] for r in psn._rows("deals", "products")]
check("a list at the limit is read one platform at a time, every row once",
      sorted(got) == sorted(LISTED[None]) and len(got) == len(set(got)), (len(got), len(set(got))))
check("and never asks for a page past the limit", all(p for p, _ in asked[1:]), asked[:3])
LISTED["PS5"] = [f"P{i}" for i in range(9908)]
got = [r["id"] for r in psn._rows("ps5 games", "products", "PS5")]
check("a list just under the limit is read whole: the last page asks only for what fits (9,908 rows)",
      got == LISTED["PS5"], len(got))
LISTED["PS5"] = LISTED[None]
try:
    list(psn._rows(psn.BROWSE, "concepts", "PS5")); split_refused = False
except psn.SourceError as e:
    split_refused = "split further" in str(e)
check("one platform over the limit is a failure, not a short list", split_refused)
psn._grid = real_grid

answers, real_fetch = [], psn.fetch_json
psn.fetch_json = lambda u, h: answers.append(u) or {"errors": [{"message": "Incorrect offset/limit", "statusCode": 400}]}
try:
    psn._grid("deals", 9900); msg = ""
except psn.SourceError as e:
    msg = str(e)
check("a request the store calls wrong is not waited out, nor blamed on the hash",
      len(answers) == 1 and "Incorrect offset/limit" in msg and "hash" not in msg, (len(answers), msg))
psn.fetch_json = real_fetch

# --- what a Steam item says -----------------------------------------------------
item = dict(success=1, type=0, appid=10, name="Stray", visible=True,
            reviews=dict(summary_filtered=dict(review_count=158160, percent_positive=97)),
            platforms=dict(steam_deck_compat_category=3),
            supported_languages=[dict(elanguage=0, supported=True, full_audio=True), dict(elanguage=8, supported=True, subtitles=True),
                                 dict(elanguage=10, subtitles=True), dict(elanguage=999, supported=True)],
            release=dict(steam_release_date=1658188800), tags=[dict(tagid=1, weight=900), dict(tagid=2, weight=500)],
            best_purchase_option=dict(final_price_in_cents="1199", original_price_in_cents="2399",
                                      active_discounts=[dict(discount_end_date=1792688400)]),
            basic_info=dict(short_description="A cat."))
g = steam.parse(item)
check("a Steam item is read", (g["rating"], g["ratings"], g["deck"], g["release_date"],
                               g["price"]) == (97, 158160, 3, "2022-07-19", (2399, 1199, None, 1792688400)), g)
check("every language Steam lists is kept, by kind: interface or subtitles, subtitles, voice",
      (g["lang_text"], g["lang_subtitles"], g["lang_voice"]) == (",en,ja,ru,", ",ja,ru,", ",en,"), g)
check("no language list on Steam is unknown, not none",
      steam.parse({**item, "supported_languages": []})["lang_text"] is None)
check("a PlayStation page's languages are its own lists; a list it leaves empty stays unknown",
      psn.languages({"screenLanguages": ["en", "pt-BR", "ru"], "spokenLanguages": []}) == {"lang_text": ",en,pt-br,ru,"}
      and psn.languages({}) == {})

# --- naming a language --------------------------------------------------------------
from games import languages
check("a language is named by name or code", [languages.resolve(x) for x in ("German", "de", "JA", "Brazilian Portuguese")]
      == ["de", "de", "ja", "pt-br"])
check("a code without a region matches every region of it, and unknown stays unknown",
      languages.has(",en,pt-br,", "pt") is True and languages.has(",en,pt-br,", "pt-br") is True
      and languages.has(",en,pt,", "pt-br") is False and languages.has(None, "en") is None)
try:
    languages.resolve("Germn"); bad = ""
except ValueError as e:
    bad = str(e)
check("a language that does not exist names the nearest", "German" in bad, bad)
check("what is not a game is skipped", steam.parse({**item, "type": 4}) is None and steam.parse({**item, "success": 2}) is None)
check("no discount, no end date", steam.parse({**item, "best_purchase_option": dict(final_price_in_cents="2399")})["price"] == (2399, 2399, None, None))

# --- a small world ----------------------------------------------------------------
def sg(appid, name, tags=(), rating=90, ratings=1000, price=(2000, 2000, None, None), deck=3,
       langs=(",en,ru,", ",en,", ",ru,"), year="2022"):
    return dict(appid=appid, name=name, description=None, rating=rating, ratings=ratings, deck=deck,
                lang_text=langs[0], lang_voice=langs[1], lang_subtitles=langs[2], release_date=f"{year}-01-01", tags=[(t, 100 - i) for i, t in enumerate(tags)], price=price)
def pr(pid, name, price, edition="FULL_GAME", platforms="PS5"):
    return dict(product_id=pid, name=name, edition=edition, platforms=platforms, price=price)
def con(name, *product_ids, platforms=("PS5",)):
    return {"name": name, "platforms": set(platforms), "product_ids": set(product_ids)}

HORROR, STORY, JRPG, PUZZLE = 1, 2, 3, 8
conn = db.connect()
conn.executemany("INSERT INTO tagname VALUES (?, ?)", [(HORROR, "Horror"), (STORY, "Story Rich"), (JRPG, "JRPG"), (PUZZLE, "Puzzle"),
                                                         (4, "Adventure"), (5, "Indie"), (6, "Cute"), (7, "2D")])
T0 = 1_790_000_000
DAY = 86400

def night(n, steam_games, psn_rows, concepts, ok_run=True):
    now = T0 + n * DAY
    for store in (db.STEAM, db.PSN):
        conn.execute("INSERT INTO sync_run (source, started, finished, rows, ok) VALUES (?, ?, ?, ?, ?)",
                     (store, now, now + 60, 1, int(ok_run)))
    sync.store_steam(conn, steam_games, now)
    sync.store_products(conn, psn_rows, now)
    sync.store_concepts(conn, concepts, now)
    conn.commit()
    return match.run(conn)

STEAM1 = [
    sg(10, "Stray", [STORY], rating=97, ratings=158000, price=(2399, 1199, None, T0 + 9 * DAY)),
    sg(11, "Dark Thing", [HORROR, STORY], rating=92, ratings=4000, price=(1500, 500, None, None),
       langs=(",de,en,", ",de,en,", ",de,")),
    sg(12, "Party Quest", [JRPG], rating=88, ratings=900),
    sg(22, "Wont Run", [STORY], ratings=3000, deck=1), sg(23, "Never Tested", [STORY], ratings=3000, deck=0),
    sg(24, "Story With Puzzles", [STORY, 4, 5, 6, 7, PUZZLE], ratings=2000), sg(25, "Pure Puzzle", [PUZZLE, STORY], ratings=2000),
    sg(13, "Twin", [STORY], ratings=20000), sg(14, "Twin", [HORROR], ratings=30),
    sg(15, "Clash", ratings=500), sg(16, "Clash", ratings=400),
    sg(17, "Tiny Indie", [STORY], rating=100, ratings=12, price=(500, 500, None, None)),
    sg(18, "Old Tale: Director's Cut", [STORY], ratings=7000),
    sg(19, "Saga", ratings=9000), sg(20, "Saga 2 (2010) Edition", ratings=8000), sg(21, "Saga: Andromeda", ratings=6000),
]
STEAM1[11 - 10]["description"] = "A fox detective hunts a dragon through the fog."
PSN1 = [
    pr("EP-STRAY", "Stray", (2499, 2499, None), platforms="PS4,PS5"),
    pr("EP-DARK", "Dark Thing PS4 & PS5", (1999, 399, None)),
    pr("EP-DARK-DLX", "Dark Thing: Deluxe Edition", (2999, 899, None), edition="PREMIUM_EDITION"),
    pr("EP-ONLY", "Console Only Game", (1000, 300, None)),
    pr("EP-TWIN", "Twin™", (1500, 1500, None)),
    pr("EP-CLASH", "Clash", (900, 900, None)),
    pr("EP-PLUS", "Plus Thing", (799, 799, 0)),
    pr("EP-OLD", "Old Tale", (1200, 1200, None)),
    pr("EP-HID-BUNDLE", "Hidden Classic: Gold Bundle", (5000, 5000, None), edition="PREMIUM_EDITION"),
    pr("EP-LOOSE", "Loose Product", (700, 700, None)),
    pr("EP-GONE", "Withdrawn Game", None),
]
CONCEPTS1 = {
    "c-stray": con("Stray", "EP-STRAY", platforms=("PS4", "PS5")), "c-dark": con("Dark Thing", "EP-DARK", "EP-DARK-DLX"),
    "c-only": con("Console Only Game", "EP-ONLY"), "c-twin": con("Twin", "EP-TWIN"), "c-clash": con("Clash", "EP-CLASH"),
    "c-plus": con("Plus Thing", "EP-PLUS"), "c-old": con("Old Tale", "EP-OLD"),
    "c-hid": con("Hidden Classic", "EP-HID-BUNDLE", "EP-HID-ONLINE"),
}
how = night(0, STEAM1, PSN1, CONCEPTS1)
check("games are placed by name, and each way is counted",
      (how.get("name"), how.get("name-dominant"), how.get("work"), how.get("ambiguous"), how.get("none")) == (2, 1, 1, 1, 5), how)

def game_of(pid):
    return conn.execute("SELECT g.* FROM offer o JOIN game g ON g.id = o.game_id WHERE o.product_id = ?", (pid,)).fetchone()
check("a PlayStation game joins its Steam game", game_of("EP-STRAY")["steam_appid"] == 10)
check("its editions are the store's grouping, and go with it",
      game_of("EP-DARK")["id"] == game_of("EP-DARK-DLX")["id"] and game_of("EP-DARK")["steam_appid"] == 11)
check("of two Steam games with one name, the plainly bigger one is meant", game_of("EP-TWIN")["steam_appid"] == 13)
check("of two that are close, neither", game_of("EP-CLASH")["steam_appid"] is None)
check("a re-release on Steam is the same game", game_of("EP-OLD")["steam_appid"] == 18)
check("a console-only game is a game of its own", game_of("EP-ONLY")["steam_appid"] is None and game_of("EP-ONLY")["title"] == "Console Only Game")
check("a game is named as the store names the game, not its edition", game_of("EP-HID-BUNDLE")["title"] == "Hidden Classic")
check("a product no game names stands for itself", game_of("EP-LOOSE")["title"] == "Loose Product")

# --- search ---------------------------------------------------------------------
def titles(**kw):
    return [r["title"] for r in query.search(conn, **kw)["rows"]]

ON_PS = {"Stray", "Dark Thing", "Console Only Game", "Twin", "Clash", "Plus Thing", "Old Tale: Director's Cut",
         "Hidden Classic", "Loose Product"}
check("ps5 lists what the PlayStation Store sells, not what it only lists", set(titles(platform="ps5")) == ON_PS, titles(platform="ps5"))
check("deck lists what Steam sells and the Deck can run: untested stays, unsupported does not",
      len(titles(platform="deck", limit=50)) == 15 and "Never Tested" in titles(platform="deck", limit=50)
      and "Wont Run" not in titles(platform="deck", limit=50) and "Wont Run" in titles(text="wont run"), titles(platform="deck", limit=50))
check("and the answer says how many it left out for that",
      "1 more match but Valve marks them unsupported" in report.search(platform="deck", text="wont run"),
      report.search(platform="deck", text="wont run"))
check("a tag excluded outright takes a story game that has some of it",
      not {"Story With Puzzles", "Pure Puzzle"} & set(titles(platform="deck", not_tags=["Puzzle"], limit=50)))
check("excluded as a main tag, it takes only the game that is that kind",
      "Story With Puzzles" in titles(platform="deck", not_main_tags=["Puzzle"], limit=50)
      and "Pure Puzzle" not in titles(platform="deck", not_main_tags=["Puzzle"], limit=50))
check("one of several tags is enough when asked that way",
      {"Party Quest", "Dark Thing", "Twin"} <= set(titles(platform="deck", any_tags=["JRPG", "Horror"], limit=50))
      and titles(platform="deck", tags=["JRPG", "Horror"]) == [])
check("on sale is about the platform asked for", set(titles(platform="ps5", on_sale=True)) == {"Dark Thing", "Console Only Game"}
      and set(titles(platform="deck", on_sale=True)) == {"Stray", "Dark Thing"})
r = query.search(conn, platform="ps5", text="dark")["rows"][0]
check("the price shown is the game's own edition, beside Steam's", (r["psn_id"], r["pf"], r["sf"]) == ("EP-DARK", 399, 500), r)
check("a price cap is in pounds", set(titles(platform="ps5", max_price=4)) == {"Dark Thing", "Console Only Game"})
check("a subscriber's price is never yours", query.search(conn, platform="ps5", text="plus")["rows"][0]["pf"] == 799)

found = query.search(conn, platform="ps5", not_tags=["horror"])
check("excluding a tag keeps the untagged and counts them",
      "Dark Thing" not in [r["title"] for r in found["rows"]] and "Console Only Game" in [r["title"] for r in found["rows"]]
      and found["untagged"] == 5, (found["untagged"], [r["title"] for r in found["rows"]]))
found = query.search(conn, platform="ps5", tags=["Story Rich"])
check("requiring a tag drops the untagged and counts them",
      {r["title"] for r in found["rows"]} == {"Stray", "Dark Thing", "Twin", "Old Tale: Director's Cut"} and found["unseen"] == 5, found)
try:
    query.search(conn, tags=["Horor"]); refused = ""
except query.Refused as e:
    refused = str(e)
check("a tag that does not exist names the nearest", "NOT DONE" in refused and "horror" in refused, refused)

check("by rating, a handful of reviews does not come first",
      titles(platform="deck", sort="rating")[0] == "Stray" and titles(platform="deck", sort="rating").index("Tiny Indie") > 3,
      titles(platform="deck", sort="rating"))
found = query.search(conn, platform="ps5", language="Russian")
check("Steam's languages are never a PlayStation game's: unread pages are unknown, and counted",
      found["total"] == 0 and found["language_unknown"] == 9, found)
check("on Steam, Steam's own answer, for any language",
      "Stray" in titles(platform="deck", language="ru") and titles(platform="deck", language="ru", language_as="voice") == []
      and titles(platform="deck", language="German") == ["Dark Thing"]
      and titles(platform="deck", language="de", language_as="voice") == ["Dark Thing"]
      and titles(platform="deck", language="Japanese") == [])
check("subtitles are Steam's own distinction",
      "Stray" in titles(platform="deck", language="ru", language_as="subtitles")
      and titles(platform="deck", language="en", language_as="subtitles") == [])
for bad_ask in (dict(platform="ps5", language="de", language_as="subtitles"), dict(language="Klingonese"),
                dict(language="de", language_as="sung")):
    try:
        query.search(conn, **bad_ask); refused = ""
    except query.Refused as e:
        refused = str(e)
    check(f"refused, saying what to ask instead: {bad_ask}", refused.startswith("NOT DONE"), refused)
found = query.search(conn, language="German", text="stray")
check("on any platform, a store that has not said is counted, not taken for no",
      found["total"] == 0 and found["language_unknown"] == 1, found)
check("deck status", titles(platform="deck", deck="verified", text="stray") == ["Stray"])

def led(title, verdict="loved", series=False, hide=True):
    return dict(title=title, verdict=verdict, series=series, hide=hide)
found = query.search(conn, platform="ps5", ledger=[led("Stray"), led("Not In The Catalogue"), led("Dark Thing", "mixed")])
check("what is in the ledger is left out, counted and named with its verdict",
      not {"Stray", "Dark Thing"} & {r["title"] for r in found["rows"]} and found["hidden"] == 2
      and sorted(found["hidden_titles"]) == [("Dark Thing", "mixed"), ("Stray", "loved")], found)
found = query.search(conn, platform="deck", ledger=[led("Saga", series=True)])
check("an entry for a series hides its numbered games, and not a game that only begins the same way",
      "Saga: Andromeda" in [r["title"] for r in found["rows"]] and found["hidden"] == 2
      and sorted(t for t, _ in found["hidden_titles"]) == ["Saga", "Saga 2 (2010) Edition"], found)
check("a theme no tag covers is found in the store's own words about a game",
      titles(about=["fox", "dragon"]) == ["Dark Thing"] and titles(about=["unicorn"]) == [])
found = query.search(conn, platform="ps5", not_on_steam=True)
check("what a tag filter could not see can be asked for by itself",
      {r["title"] for r in found["rows"]} == {"Console Only Game", "Clash", "Plus Thing", "Hidden Classic", "Loose Product"}, found)
check("the ledger's name for a game hides its re-release", "Old Tale: Director's Cut" not in titles(platform="ps5", ledger=[led("Old Tale")]))
found = query.search(conn, platform="ps5", ledger=[led("Stray", "queued", hide=False)])
check("a game the ledger queues is shown, and marked",
      found["hidden"] == 0 and [r["ledger"] for r in found["rows"] if r["title"] == "Stray"] == ["queued"], found)
found = query.search(conn, platform="ps5", on_sale=True, max_price=1)
check("an empty result says which filter emptied it", found["total"] == 0 and found["emptied_by"] == ("max_price", 2), found)
check("any platform shows a game once", titles(text="stray") == ["Stray"])
check("a game is found by the name of the work", [g["title"] for g in query.find(conn, "old tale")] == ["Old Tale: Director's Cut"])

# --- a game's own page ---------------------------------------------------------------
# The list knew only a bundle of Hidden Classic. Its page names the game itself and its online mode.
hid_page = dict(name="Hidden Classic", default_product="EP-HID", pegi="18,violence", genres="Adventure", players="1",
                release_date="2018-10-25", description="A western.", products=[
    dict(product_id="EP-HID", name="Hidden Classic", edition="FULL_GAME", platforms="PS4", rating=4.8, ratings=90000,
         lang_text=",en,ru,", lang_voice=",en,", price=(6000, 1500, 0, T0 + 20 * DAY)),
    dict(product_id="EP-HID-BUNDLE", name="Hidden Classic: Gold Bundle", edition="PREMIUM_EDITION", platforms="PS4",
         price=(5000, 5000, None, None)),
    dict(product_id="EP-HID-ONLINE", name="Hidden Classic Online", edition="FULL_GAME", platforms="PS4",
         price=(2000, 300, None, T0 + 20 * DAY))])
before = query.search(conn, platform="ps5", text="hidden")["rows"][0]
sync.store_concept_page(conn, "c-hid", hid_page, T0 + 3600); conn.commit(); match.run(conn)
after = query.search(conn, platform="ps5", text="hidden")["rows"][0]
check("a game's page names editions no list has, and the game's own price is the one shown — not its cheapest add-on",
      (before["psn_id"], before["pf"]) == ("EP-HID-BUNDLE", 5000) and (after["psn_id"], after["pf"], after["pe"]) == ("EP-HID", 1500, T0 + 20 * DAY),
      (before, after))
check("and it carries what is true of the game", (after["pegi"], after["genres"], after["players"], after["released"], after["ptext"], after["pstar"])
      == ("18,violence", "Adventure", "1", "2018-10-25", ",en,ru,", 4.8), after)
check("then a language on PlayStation is the page's own answer", titles(platform="ps5", language="Russian") == ["Hidden Classic"])

dark_page = dict(name="Dark Thing", default_product="EP-DARK", pegi="16,fear,violence", genres="Horror", players="1",
                 release_date="2021-10-26", description=None, products=[
    dict(product_id="EP-DARK", name="Dark Thing PS4 & PS5", edition="FULL_GAME", platforms="PS4,PS5", rating=4.6, ratings=34372,
         lang_text=",en,ja,", lang_voice=",ja,", price=(1999, 399, None, T0 + 20 * DAY)),
    dict(product_id="EP-DARK-DLX", name="Dark Thing: Deluxe Edition", edition="PREMIUM_EDITION", platforms="PS5",
         price=(2999, 899, None, T0 + 20 * DAY))])
sync.store_concept_page(conn, "c-dark", dark_page, T0 + 3600); conn.commit(); match.run(conn)
o = conn.execute("SELECT p.ends_at, (SELECT COUNT(*) FROM price WHERE offer_id = o.id) FROM offer o "
                 "JOIN price p ON p.id = o.price_id WHERE o.product_id = 'EP-DARK'").fetchone()
check("a page that agrees with the list adds when the sale ends, not a second price", tuple(o) == (T0 + 20 * DAY, 1), tuple(o))
found = query.search(conn, platform="ps5", language="German")
check("Steam's German is not the PlayStation version's: its page says no, and the unread are counted",
      found["total"] == 0 and found["language_unknown"] == 7, found)
check("a page's voice list answers a voice search",
      titles(platform="ps5", language="ja", language_as="voice") == ["Dark Thing"]
      and titles(platform="ps5", language="ru", language_as="voice") == [])
check("on any platform, either store's yes is enough", "Dark Thing" in titles(language="German"))

# --- prices over time ---------------------------------------------------------------
STEAM2 = [dict(g, price=(2399, 2399, None, None)) if g["appid"] == 10 else g for g in STEAM1]
PSN2 = [pr("EP-STRAY", "Stray", (2499, 999, None), platforms="PS4,PS5")] + PSN1[1:]
night(1, STEAM2, PSN2, CONCEPTS1)
night(2, STEAM2, PSN1, CONCEPTS1)
stray = query.game(conn, game_of("EP-STRAY")["id"])
ps = next(o for o in stray["offers"] if o["store"] == db.PSN)
st = next(o for o in stray["offers"] if o["store"] == db.STEAM)
check("a price row is written when the price changes, not every night",
      (ps["price_changes"], st["price_changes"]) == (3, 2), (ps["price_changes"], st["price_changes"]))
check("the lowest seen is remembered", (ps["final"], ps["low"], ps["low_at"]) == (2499, 999, T0 + DAY), ps)
n = conn.execute("SELECT COUNT(*) FROM price p JOIN offer o ON o.id = p.offer_id WHERE o.product_id = 'EP-ONLY'").fetchone()[0]
check("an unchanged price is one row", n == 1, n)

# --- gone, and a sync that failed ------------------------------------------------------
NO_STRAY = {k: v for k, v in CONCEPTS1.items() if k != "c-stray"}
night(3, STEAM2, PSN1[1:], NO_STRAY); night(4, STEAM2, PSN1[1:], NO_STRAY)
check("one sync that misses a game does not remove it", "Stray" in titles(platform="ps5"))
night(5, STEAM2, PSN1[1:], NO_STRAY)
check("several do", "Stray" not in titles(platform="ps5") and "Stray" in titles(platform="deck"))
check("a listed game keeps alive an edition that only its page names",
      query.search(conn, platform="ps5", text="hidden")["rows"][0]["psn_id"] == "EP-HID")
r = query.search(conn, platform="ps5", text="hidden")["rows"][0]
check("and its price is marked with the day it was last read",
      r["pseen"] == T0 + 3600 and "as of" in report.search(platform="ps5", text="hidden"), report.search(platform="ps5", text="hidden"))
night(6, STEAM2, [], {}, ok_run=False); night(7, STEAM2, [], {}, ok_run=False); night(8, STEAM2, [], {}, ok_run=False)
check("a failed sync removes nothing", "Dark Thing" in titles(platform="ps5"), titles(platform="ps5"))

psn.products = lambda name: iter(())
psn.concepts = lambda platform: iter(())
steam.tag_names = lambda: {}
steam.page = lambda start: ([], 0)
good, line = sync.run(conn, db.PSN)
check("a run that reads far less than the last good one is a failure", not good and "FAILED" in line, line)
check("and the answer says so", "the last sync FAILED" in report.ages(conn), report.ages(conn))

# --- a decision made by hand ---------------------------------------------------------
check("a product can be told which Steam game it is", "is now Clash" in match.link(conn, "EP-CLASH", 15)
      and game_of("EP-CLASH")["steam_appid"] == 15)
night(9, STEAM2, PSN1[1:], NO_STRAY)
check("and the next sync keeps that", game_of("EP-CLASH")["steam_appid"] == 15)
check("or that it is none of them", "of its own" in match.link(conn, "EP-TWIN", None) and game_of("EP-TWIN")["steam_appid"] is None)
check("a product that is not there is refused", match.link(conn, "EP-NOPE", 15).startswith("NOT DONE"))

# --- what a model is shown ---------------------------------------------------------------
text = report.search(platform="ps5", on_sale=True, not_tags=["Horror"])
check("the search reads as text and says how old the data is",
      "#" in text and "Console Only Game" in text and "Not on Steam: no tags" in text and "Data: PlayStation" in text, text)
text = report.search(text="old tale", language="Russian")
check("before a page is read, a language on PS is said to be unknown, beside Steam's own answer",
      "Russian on PS unknown" in text and "Russian text on Steam" in text, text)
text = report.search(text="dark", language="German")
check("after, the page's own answers are shown: the language, the rating, what PEGI is for",
      "no German on PS" in text and "German voice and text on Steam" in text and "PEGI 16: fear, violence" in text
      and "4.6★" in text and "1 player" in text, text)
text = report.search(text="dark", language="Japanese", language_as="voice")
check("each store's answer for the language asked, named",
      "Japanese voice and text on PS" in text and "no Japanese on Steam" in text, text)
text = report.search(platform="ps5", language="German")
check("a search for a language says how many it could not judge", "whether they have German text is unknown" in text, text)
text = report.detail("dark thing", live=False)
check("one game shows every edition and both stores",
      "Deluxe Edition" in text and "Steam" in text and "£3.99" in text and "Horror" in text and "/concept/c-dark" in text, text)
check("and every language each store lists, by kind",
      "languages: text: English, Japanese; voice: Japanese" in text
      and "languages: text: German, English; subtitles: German; voice: German, English" in text, text)
text = report.detail("hidden classic", live=False)
check("and what only subscribers get is not called your price", "subscribers: free — not your price" in text and "Hidden Classic Online" in text, text)
check("a name nothing matches is not a dead end", report.detail("zzzz", live=False).startswith("NOT DONE"))
check("a name several games share asks which", "Several games match" in report.detail("thing", live=False),
      report.detail("thing", live=False))

# --- the nightly read of game pages ---------------------------------------------------
asked = []
def fake_concept(cid):
    asked.append(cid)
    if cid == "c-only":
        raise sync.SourceError("no game on the page")
    return dict(name="x", default_product=None, products=[])
psn.concept = fake_concept
sync.PAGE_PAUSE = 0
n = sync.read_pages(conn, T0 + 11 * DAY, budget=3)
check("pages are read for games never read, what is on sale first",
      asked[0] == "c-only" and not {"c-dark", "c-hid"} & set(asked) and len(asked) == 3 and n == 2, (asked, n))
first = len(asked)
sync.read_pages(conn, T0 + 12 * DAY, budget=2)
check("a page that could not be read goes to the back, not to the front of every night",
      "c-only" not in asked[first:], asked[first:])
sync.read_pages(conn, T0 + 13 * DAY, budget=50)
check("once every game has been read, the round starts again with the longest unread",
      set(asked[first + 2:]) >= {"c-dark", "c-hid", "c-only"}, asked[first + 2:])

# Withdrawn games come first in a night's queue; a run of their empty pages is not the
# store refusing us (ten in a row once stopped a night's sync).
def withdrawn(cid):
    raise psn.NoGame("has no game on it")
psn.concept = withdrawn
saved, sync.GIVE_UP_AFTER = sync.GIVE_UP_AFTER, 2
try:
    n = sync.read_pages(conn, T0 + 14 * DAY, budget=50)
    check("pages with no game on them never stop the night's read", n == 0)
except sync.SourceError as e:
    check("pages with no game on them never stop the night's read", False, e)
def refusing(cid):
    raise sync.SourceError("did not answer")
psn.concept = refusing
try:
    sync.read_pages(conn, T0 + 15 * DAY, budget=50)
    check("a store that refuses page after page still stops it", False)
except sync.SourceError as e:
    check("a store that refuses page after page still stops it", "in a row" in str(e), e)
sync.GIVE_UP_AFTER = saved
psn.concept = fake_concept

# --- a file made before languages were kept --------------------------------------------
import sqlite3
old = root / "old.db"
c = sqlite3.connect(old)
c.execute("CREATE TABLE offer (id INTEGER PRIMARY KEY, store TEXT NOT NULL, product_id TEXT NOT NULL, name TEXT NOT NULL, "
          "first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL, flag_text INTEGER, UNIQUE (store, product_id))")
c.execute("INSERT INTO offer (store, product_id, name, first_seen, last_seen, flag_text) VALUES ('psn-gb', 'EP-1', 'One', 1, 1, 1)")
c.commit(); c.close()
real_path, db.DB_PATH = db.DB_PATH, old
c = db.connect()
cols = {r[1] for r in c.execute("PRAGMA table_info(offer)")}
kept = c.execute("SELECT name, lang_text FROM offer").fetchone()
c.close(); db.DB_PATH = real_path
check("an older file gains today's columns, loses retired ones, and keeps its rows, languages unknown",
      {"lang_text", "lang_voice", "lang_subtitles"} <= cols and "flag_text" not in cols and tuple(kept) == ("One", None),
      (cols, tuple(kept)))

# --- the command line: a ledger from a file -------------------------------------------
import json
from games import __main__ as cli
lf = root / "ledger.json"
lf.write_text(json.dumps([{"title": "Old Tale", "verdict": "loved"}, {"title": "Dark Thing", "verdict": "mixed"},
                          {"title": "Party Quest", "verdict": "queued", "hide": False},
                          {"title": "Saga", "verdict": "loved", "series": True}]), encoding="utf-8")
entries = cli.load_ledger(str(lf))
check("a ledger file is read as the search takes it: hidden unless it says not",
      [(e["title"], e["verdict"], e["series"], e["hide"]) for e in entries]
      == [("Old Tale", "loved", False, True), ("Dark Thing", "mixed", False, True),
          ("Party Quest", "queued", False, False), ("Saga", "loved", True, True)], entries)
text = report.search(platform="deck", ledger=entries)
check("a search leaves out what the ledger has been through, and names it with its verdict",
      "#" in text and "4 left out" in text and "Dark Thing (mixed)" in text
      and "Old Tale: Director's Cut (loved)" in text and "Saga 2 (2010) Edition (loved)" in text
      and "Saga: Andromeda (2022)" in text and "Dark Thing (2022)" not in text, text)
check("a game the ledger queues is shown, and marked", "Party Quest (2022) \u2014 QUEUED in your ledger" in text, text)
check("a ledger written as a markdown list of titles is read too",
      [e["title"] for e in cli.load_ledger_text("- Old Tale\n- Dark Thing: mixed\n\nnot a line\n")] == ["Old Tale", "Dark Thing"]
      and cli.load_ledger_text("- Dark Thing: mixed")[0]["verdict"] == "mixed")

print(f"\n{ok} passed, {fails} failed")
sys.exit(1 if fails else 0)
