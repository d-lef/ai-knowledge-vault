"""The nightly read of both stores. `python -m games.sync [psn] [steam] [pages]`.

Run by a nightly cron job, never inside an interactive agent: it is some
hundreds of requests, and a store that hangs must not take anything with it.

Three runs, each recorded in `sync_run` whatever happens:

- `psn` — the PlayStation lists: which games exist, and tonight's price for
  most of them.
- `steam` — the whole Steam catalogue.
- `pages` — a budget of PlayStation game pages, for what the lists do not have.

Only a good run of a store moves the line behind which an offer counts as gone
(`db.horizon`), so a store that answers with half its catalogue cannot empty
ours.
"""

import sys
import time
import traceback

from games import db, match, psn, steam
from games.http import SourceError
from games.titles import norm

# A run that reads less than this share of the last good one has failed.
ENOUGH = 0.5
# Steam's pages must hold at least this share of the games it says it has.
# Not all: a few in every thousand are not games on sale to the public.
COMPLETE = 0.9

# A run of game pages is recorded under this name. It is not a store: it never
# moves the line behind which an offer counts as gone.
PAGES = "psn-pages"
# Pages read in one night once the first pass is done, and the pause between two.
PAGE_BUDGET = 1500
PAGE_PAUSE = 0.5
# This many pages refused one after another means the store is refusing us.
GIVE_UP_AFTER = 10


# ---------------------------------------------------------------- Steam

def store_steam(conn, games: list[dict], now: int) -> int:
    """Write parsed Steam games. Returns how many."""
    for g in games:
        sig = ",".join(str(t) for t, _ in g["tags"])
        row = conn.execute(
            "INSERT INTO game (title, norm, steam_appid, description) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (steam_appid) DO UPDATE SET title = excluded.title, norm = excluded.norm, "
            "description = excluded.description RETURNING id, tagsig",
            (g["name"], norm(g["name"]), g["appid"], g["description"])).fetchone()
        game_id = row[0]
        if row[1] != sig:
            conn.execute("DELETE FROM tag WHERE game_id = ?", (game_id,))
            conn.executemany("INSERT OR REPLACE INTO tag (game_id, tagid, weight) VALUES (?, ?, ?)",
                             [(game_id, t, w) for t, w in g["tags"]])
            conn.execute("UPDATE game SET tagsig = ? WHERE id = ?", (sig, game_id))
        offer_id = db.put_offer(
            conn, db.STEAM, str(g["appid"]), g["name"], now, game_id=game_id, matched="steam",
            rating=g["rating"], ratings=g["ratings"], deck=g["deck"], lang_text=g["lang_text"],
            lang_voice=g["lang_voice"], lang_subtitles=g["lang_subtitles"], release_date=g["release_date"], platforms="PC")
        _price(conn, offer_id, g["price"], now)
    return len(games)


def read_steam(conn, now: int, max_pages: int | None = None) -> int:
    conn.executemany("INSERT OR REPLACE INTO tagname (tagid, name) VALUES (?, ?)",
                     list(steam.tag_names().items()))
    seen: set[int] = set()
    start = pages = total = 0
    while True:
        games, total = steam.page(start)
        store_steam(conn, games, now)
        conn.commit()
        seen.update(g["appid"] for g in games)
        start += steam.PAGE
        pages += 1
        if start >= total or (max_pages and pages >= max_pages):
            break
    # Pages that overlap mean pages that were skipped. It happened on the first
    # full read, and looked like a complete one.
    if not max_pages and len(seen) < COMPLETE * total:
        raise SourceError(f"Steam listed {total} games and the pages held {len(seen)} different ones; "
                          "the page order is not stable")
    return len(seen)


# ---------------------------------------------------------------- PlayStation

def store_products(conn, rows, now: int) -> int:
    """Write rows of a PlayStation product list: an offer and tonight's price. Returns how many."""
    n = 0
    for r in rows:
        fields = {"edition": r["edition"]}
        if r["platforms"]:
            fields["platforms"] = r["platforms"]
        offer_id = db.put_offer(conn, db.PSN, r["product_id"], r["name"], now, **fields)
        _price(conn, offer_id, r["price"] and (*r["price"], None), now)
        n += 1
    return n


def store_concepts(conn, found: dict, now: int) -> int:
    """Write the games Browse listed tonight: {concept_id: {name, platforms, product_ids}}.

    A game that is listed keeps its editions alive. Some editions are in no
    product list — a game's page is the only place that names them — and would
    otherwise look withdrawn every night."""
    for concept_id, c in found.items():
        db.put_concept(conn, concept_id, c["name"], ",".join(sorted(c["platforms"], reverse=True)), now)
        if c["product_ids"]:
            marks = ", ".join("?" * len(c["product_ids"]))
            conn.execute(f"UPDATE offer SET concept_id = ? WHERE store = ? AND product_id IN ({marks})",
                         (concept_id, db.PSN, *c["product_ids"]))
    conn.execute("UPDATE offer SET last_seen = ? WHERE store = ? AND concept_id IN "
                 "(SELECT id FROM concept WHERE last_seen = ?)", (now, db.PSN, now))
    return len(found)


def store_concept_page(conn, concept_id: str, page: dict, now: int) -> None:
    """Write what one game's own page said: the game's facts, and every edition with its price."""
    facts = {k: page.get(k) for k in ("pegi", "genres", "players", "release_date", "description", "default_product")}
    conn.execute(f"UPDATE concept SET {', '.join(f'{k} = ?' for k in facts)}, detail_at = ? WHERE id = ?",
                 (*facts.values(), now, concept_id))
    on_page = []
    for p in page["products"]:
        fields = {k: p[k] for k in ("rating", "ratings", "lang_text", "lang_voice") if k in p}
        if p.get("edition"):
            fields["edition"] = p["edition"]
        if p.get("platforms"):
            fields["platforms"] = p["platforms"]
        offer_id = db.put_offer(conn, db.PSN, p["product_id"], p["name"], now, concept_id=concept_id, **fields)
        _price(conn, offer_id, p["price"], now)
        on_page.append(p["product_id"])
    if not on_page:
        return          # an announced game, or a page that did not parse: nothing is concluded from it
    # An edition the page no longer names is let go; it lapses like any offer not seen.
    marks = ", ".join("?" * len(on_page))
    conn.execute(f"UPDATE offer SET concept_id = NULL WHERE store = ? AND concept_id = ? "
                 f"AND product_id NOT IN ({marks})", (db.PSN, concept_id, *on_page))


def _price(conn, offer_id: int, price, now: int) -> None:
    if price is None:
        db.no_price(conn, offer_id)
    else:
        base, final, sub_final, ends_at = price
        db.put_price(conn, offer_id, base, final, now, sub_final=sub_final, ends_at=ends_at)


def read_psn(conn, now: int, max_pages: int | None = None) -> int:
    def some(rows):
        return (r for i, r in enumerate(rows) if i < max_pages * psn.PAGE) if max_pages else rows

    for name in psn.PRODUCT_LISTS:
        # Read whole, then written: a list takes a minute or two to arrive, and
        # nothing else could write to the catalogue while a write stood open.
        rows = list(some(psn.products(name)))
        store_products(conn, rows, now)
        conn.commit()
    found: dict[str, dict] = {}
    for platform in psn.PLATFORMS:
        for c in some(psn.concepts(platform)):
            entry = found.setdefault(c["concept_id"], {"name": c["name"], "platforms": set(), "product_ids": set()})
            entry["platforms"].add(platform)
            entry["product_ids"].update(c["product_ids"])
    rows = store_concepts(conn, found, now)
    conn.commit()
    return rows


def read_pages(conn, now: int, budget: int | None = None) -> int:
    """Read PlayStation game pages: each edition's price and when a sale ends,
    the rating, the languages, PEGI, genres and the release date — none of which
    a list has.

    A night's budget goes, in this order, to games never read; then to games
    with a price the lists did not refresh tonight, which is the only way that
    price is ever corrected; then to whatever was read longest ago. Within each,
    what is on sale comes first."""
    budget = budget or PAGE_BUDGET
    good = conn.execute("SELECT started FROM sync_run WHERE source = ? AND ok = 1 ORDER BY id DESC LIMIT 1",
                        (db.PSN,)).fetchone()
    tonight = good[0] if good else 0
    queue = conn.execute(
        """SELECT c.id,
                  EXISTS (SELECT 1 FROM offer o JOIN price p ON p.id = o.price_id
                          WHERE o.concept_id = c.id AND p.final < p.base) AS on_sale,
                  NOT EXISTS (SELECT 1 FROM offer o JOIN price p ON p.id = o.price_id
                              WHERE o.concept_id = c.id AND p.last_seen >= :tonight) AS stale
           FROM concept c WHERE c.last_seen >= :horizon
           ORDER BY c.detail_at IS NOT NULL, stale DESC, on_sale DESC, COALESCE(c.detail_at, 0), c.id
           LIMIT :budget""",
        {"tonight": tonight, "horizon": db.horizon(conn, db.PSN), "budget": budget}).fetchall()
    read = refused = 0
    for c in queue:
        try:
            page = psn.concept(c["id"])
        except psn.NoGame:
            # Withdrawn games sit together at the front of the queue (their prices
            # are stale because the lists dropped them), so they must not count
            # as the store refusing us. Back of the queue, like any unread page.
            conn.execute("UPDATE concept SET detail_at = ? WHERE id = ?", (db.now(), c["id"]))
            conn.commit()
            time.sleep(PAGE_PAUSE)
            continue
        except SourceError:
            refused += 1
            if refused >= GIVE_UP_AFTER:
                raise SourceError(f"{refused} PlayStation game pages in a row could not be read "
                                  f"({read} were); stopped")
            # Sent to the back of the queue, so one broken page is not asked for every night.
            conn.execute("UPDATE concept SET detail_at = ? WHERE id = ?", (db.now(), c["id"]))
            conn.commit()
            continue
        refused = 0
        store_concept_page(conn, c["id"], page, db.now())
        # Committed page by page: a search or a live check must never wait on this.
        conn.commit()
        read += 1
        time.sleep(PAGE_PAUSE)
    return read


# ---------------------------------------------------------------- runs

READERS = {db.PSN: read_psn, db.STEAM: read_steam, PAGES: read_pages}
NAMES = {"psn": db.PSN, "steam": db.STEAM, "pages": PAGES}


def run(conn, store: str, max_pages: int | None = None) -> tuple[bool, str]:
    """One recorded run. (good?, a line about it)."""
    now = db.now()
    before = conn.execute("SELECT rows FROM sync_run WHERE source = ? AND ok = 1 ORDER BY id DESC LIMIT 1",
                          (store,)).fetchone()
    run_id = conn.execute("INSERT INTO sync_run (source, started) VALUES (?, ?)", (store, now)).lastrowid
    conn.commit()
    rows, error = 0, None
    try:
        rows = READERS[store](conn, now, max_pages)
        if store == PAGES:
            pass                                 # a budget, not a catalogue: any count is a good run
        elif max_pages:
            error = f"partial: stopped after {max_pages} pages"
        elif before and rows < ENOUGH * before[0]:
            error = (f"read {rows} rows where the last good run read {before[0]}; "
                     "treated as a failure, nothing is marked as gone")
    except SourceError as e:
        error = str(e)
    except Exception as e:                       # recorded, then shown; the run must not vanish
        error = f"{type(e).__name__}: {e}"
        traceback.print_exc()
    conn.rollback()
    conn.execute("UPDATE sync_run SET finished = ?, rows = ?, ok = ?, error = ? WHERE id = ?",
                 (db.now(), rows, int(error is None), error, run_id))
    conn.commit()
    took = db.now() - now
    return error is None, f"{store}: {rows} rows in {took}s" + (f" — FAILED: {error}" if error else "")


def main(argv: list[str]) -> int:
    max_pages = None
    stores = []
    for a in argv:
        if a.startswith("--pages=") and a[8:].isdigit() and int(a[8:]) > 0:
            max_pages = int(a[8:])
        elif a in NAMES:
            stores.append(NAMES[a])
        else:
            print(f"usage: python -m games.sync [psn] [steam] [pages] [--pages=N]   (not {a!r})")
            print("  --pages=N  stop a store after N list pages (a trial run), "
                  "or read N game pages instead of the nightly budget")
            return 2
    conn = db.connect()
    good = True

    def rematch():
        how = match.run(conn)
        print("matched: " + ", ".join(f"{k} {v}" for k, v in sorted(how.items())), flush=True)

    chosen = [s for s in (db.PSN, db.STEAM, PAGES) if not stores or s in stores]
    for store in chosen:
        ok, line = run(conn, store, max_pages)
        good = good and (ok or bool(max_pages))
        print(line, flush=True)
    # A page can name an edition no list had, so the matching comes last.
    rematch()
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
