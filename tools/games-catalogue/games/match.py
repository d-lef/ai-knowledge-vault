"""Which PlayStation game is which Steam game.

Every Steam app is a game of its own. A PlayStation game — a concept, with all
its editions — joins the Steam game whose name it shares, and so gets that
game's tags, reviews and Deck status. One that matches nothing becomes a game
with no Steam side.

Which editions are one game is the store's own grouping, not a guess from
names. Only the link across the two stores is made by name, in two passes:

1. the names are equal once `titles.norm` has taken off what a store adds;
2. failing that, they are equal once `titles.work` has also taken off what
   marks a re-release — *Death Stranding* is *Death Stranding Director's Cut*.

There is no fuzzy matching: a wrong match puts another game's tags on a game,
which is worse than leaving it without any.

The whole assignment is redone after every sync from what is in the tables, so
it never has to be repaired. A decision made by hand (`link`) is the one thing
that is kept, and it wins.
"""

from games import db, query
from games.titles import display, norm, work

# When several Steam games share a name, the PlayStation game joins one of them
# only if that one is plainly the game meant: this many reviews, and this many
# times more than the next.
DOMINANT_REVIEWS = 50
DOMINANT_RATIO = 10


def _pick(candidates: list[tuple[int, int]]) -> tuple[int | None, bool]:
    """(the game meant, was it the only one) from [(reviews, game_id)]."""
    ranked = sorted(candidates, reverse=True)
    if len(ranked) == 1:
        return ranked[0][1], True
    if ranked[0][0] >= DOMINANT_REVIEWS and ranked[0][0] >= DOMINANT_RATIO * max(ranked[1][0], 1):
        return ranked[0][1], False
    return None, False


def run(conn) -> dict:
    """Assign every PlayStation offer to a game. Returns how many games were placed each way."""
    by_norm: dict[str, list[tuple[int, int]]] = {}
    by_work: dict[str, list[tuple[int, int]]] = {}
    by_appid: dict[int, int] = {}
    for r in conn.execute(
            "SELECT g.id, g.norm, g.steam_appid, COALESCE(o.ratings, 0) FROM game g "
            "LEFT JOIN offer o ON o.game_id = g.id AND o.store = ? "
            "WHERE g.steam_appid IS NOT NULL", (db.STEAM,)):
        by_appid[r[2]] = r[0]
        if r[1]:
            by_norm.setdefault(r[1], []).append((r[3], r[0]))
            by_work.setdefault(work(r[1]), []).append((r[3], r[0]))
    own = {r[1]: r[0] for r in conn.execute("SELECT id, norm FROM game WHERE steam_appid IS NULL")}
    links = {r[0]: r[1] for r in conn.execute("SELECT product_id, steam_appid FROM link")}

    # A PlayStation game is a concept and its editions; an edition no concept
    # names stands for itself.
    groups: dict[str, dict] = {}
    for o in conn.execute(
            "SELECT o.id, o.product_id, o.name, o.concept_id, c.name AS concept_name, c.default_product "
            "FROM offer o LEFT JOIN concept c ON c.id = o.concept_id WHERE o.store = ?", (db.PSN,)).fetchall():
        key = f"c:{o['concept_id']}" if o["concept_id"] else f"p:{o['product_id']}"
        g = groups.setdefault(key, {"name": o["concept_name"] or o["name"], "offers": [], "products": []})
        g["offers"].append(o["id"])
        g["products"].append(o["product_id"])
        # The edition that is the game itself: the one its page calls the default,
        # and until the page is read, the one that carries the game's own name.
        main = (o["product_id"] == o["default_product"] if o["default_product"]
                else norm(o["name"]) == norm(g["name"]))
        conn.execute("UPDATE offer SET main = ? WHERE id = ?", (int(main), o["id"]))

    how: dict[str, int] = {}
    for g in groups.values():
        key = norm(g["name"])
        game_id, method = None, "none"
        linked = [p for p in g["products"] if p in links]
        if linked:
            appid = links[linked[0]]
            game_id, method = (by_appid.get(appid), "hand") if appid else (None, "hand-none")
        elif key:
            for index, lookup, label in ((by_norm, key, "name"), (by_work, work(key), "work")):
                if lookup in index:
                    game_id, only = _pick(index[lookup])
                    method = label if game_id and only else f"{label}-dominant" if game_id else "ambiguous"
                    if game_id or method == "ambiguous":
                        break
        if game_id is None:
            # A game of its own. A PS4 and a PS5 version of one name share it.
            own_key = key or g["products"][0]
            game_id = own.get(own_key)
            if game_id is None:
                game_id = conn.execute("INSERT INTO game (title, norm) VALUES (?, ?)",
                                       (display(g["name"]), own_key)).lastrowid
                own[own_key] = game_id
        marks = ", ".join("?" * len(g["offers"]))
        conn.execute(f"UPDATE offer SET game_id = ?, matched = ? WHERE id IN ({marks})",
                     (game_id, method, *g["offers"]))
        how[method] = how.get(method, 0) + 1

    conn.execute("DELETE FROM game WHERE steam_appid IS NULL "
                 "AND id NOT IN (SELECT game_id FROM offer WHERE game_id IS NOT NULL)")
    conn.commit()
    # Which offers belong to which game has changed, so the table the search reads is made again.
    query.rebuild(conn)
    return how


def link(conn, product_id: str, steam_appid: int | None) -> str:
    """Say by hand which Steam game a PlayStation product is — or, with None,
    that it is none of them. It holds for every edition of the same game, and
    is kept across syncs."""
    offer = conn.execute("SELECT name FROM offer WHERE store = ? AND product_id = ?",
                         (db.PSN, product_id)).fetchone()
    if not offer:
        return f"NOT DONE. There is no PlayStation product {product_id} in the catalogue."
    if steam_appid is not None:
        game = conn.execute("SELECT title FROM game WHERE steam_appid = ?", (steam_appid,)).fetchone()
        if not game:
            return f"NOT DONE. There is no Steam game {steam_appid} in the catalogue."
    conn.execute("INSERT INTO link (product_id, steam_appid) VALUES (?, ?) "
                 "ON CONFLICT (product_id) DO UPDATE SET steam_appid = excluded.steam_appid",
                 (product_id, steam_appid))
    run(conn)
    return (f"{offer['name']} is now {game['title']} on Steam ({steam_appid})." if steam_appid is not None
            else f"{offer['name']} is now a game of its own, matched to nothing on Steam.")
