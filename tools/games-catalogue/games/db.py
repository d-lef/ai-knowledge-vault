"""`data/games.db`: the tables, and the few writes every source shares.

A file of its own, apart from any database of your own records. The tables
are made on first use, as the finance mirror's are. `price` is the one table a
change of shape has to carry forward: it is our own record of what things cost.

Money is pence. Times are unix seconds.
"""

import os
import sqlite3
import time
from pathlib import Path

# GAMES_DB in the environment, or a test, points this somewhere else.
DB_PATH: Path | None = Path(os.environ["GAMES_DB"]) if os.environ.get("GAMES_DB") else None

PSN, STEAM = "psn-gb", "steam-gb"

# An offer is still for sale if one of the last few good syncs saw it. One sync
# that misses it proves nothing.
KEEP_FOR_RUNS = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS game (
    id          INTEGER PRIMARY KEY,
    title       TEXT NOT NULL,
    norm        TEXT NOT NULL,
    steam_appid INTEGER UNIQUE,
    description TEXT,
    tagsig      TEXT
);
CREATE INDEX IF NOT EXISTS game_norm ON game(norm);

CREATE TABLE IF NOT EXISTS offer (
    id           INTEGER PRIMARY KEY,
    game_id      INTEGER,
    matched      TEXT,
    store        TEXT NOT NULL,
    product_id   TEXT NOT NULL,
    name         TEXT NOT NULL,
    edition      TEXT,
    platforms    TEXT,
    rating       REAL,
    ratings      INTEGER,
    lang_text    TEXT,
    lang_voice   TEXT,
    lang_subtitles TEXT,
    deck         INTEGER,
    release_date TEXT,
    concept_id   TEXT,
    main         INTEGER,
    price_id     INTEGER,
    first_seen   INTEGER NOT NULL,
    last_seen    INTEGER NOT NULL,
    UNIQUE (store, product_id)
);
CREATE INDEX IF NOT EXISTS offer_game ON offer(game_id, store);
CREATE INDEX IF NOT EXISTS offer_concept ON offer(concept_id);

-- A game as the PlayStation Store has it; its editions are offers. What is
-- true of the game whatever the edition is here, and comes from its own page.
CREATE TABLE IF NOT EXISTS concept (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    platforms    TEXT,
    pegi         TEXT,
    genres       TEXT,
    players      TEXT,
    release_date TEXT,
    description  TEXT,
    default_product TEXT,
    detail_at    INTEGER,
    first_seen   INTEGER NOT NULL,
    last_seen    INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS price (
    id         INTEGER PRIMARY KEY,
    offer_id   INTEGER NOT NULL,
    base       INTEGER NOT NULL,
    final      INTEGER NOT NULL,
    sub_final  INTEGER,
    ends_at    INTEGER,
    first_seen INTEGER NOT NULL,
    last_seen  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS price_offer ON price(offer_id, id);

CREATE TABLE IF NOT EXISTS tag (
    game_id INTEGER NOT NULL,
    tagid   INTEGER NOT NULL,
    weight  INTEGER NOT NULL,
    PRIMARY KEY (game_id, tagid)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS tag_id ON tag(tagid, game_id);

CREATE TABLE IF NOT EXISTS tagname (
    tagid INTEGER PRIMARY KEY,
    name  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS link (
    product_id  TEXT PRIMARY KEY,
    steam_appid INTEGER
);

CREATE TABLE IF NOT EXISTS sync_run (
    id       INTEGER PRIMARY KEY,
    source   TEXT NOT NULL,
    started  INTEGER NOT NULL,
    finished INTEGER,
    rows     INTEGER,
    ok       INTEGER NOT NULL DEFAULT 0,
    error    TEXT
);
"""


def path() -> Path:
    return DB_PATH or Path(__file__).resolve().parent.parent / "data" / "games.db"


def connect() -> sqlite3.Connection:
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=30000")    # the nightly sync and a live check can meet
    _reshape(conn)
    conn.executescript(SCHEMA)
    return conn


def _reshape(conn) -> None:
    """Bring a file made by an older version of SCHEMA to today's columns, before
    SCHEMA's indexes are made on them: a
    column SCHEMA has gained is added (empty, so unknown until the next read), one
    it has lost is dropped. Prices and offers are kept."""
    want = sqlite3.connect(":memory:")
    want.executescript(SCHEMA)
    for (table,) in want.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
        cols = {r[1]: r[2] for r in want.execute(f"PRAGMA table_info({table})")}
        have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if not have:
            continue        # not made yet: SCHEMA makes it whole
        for col in cols.keys() - have:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {cols[col]}")
        for col in have - cols.keys():
            try:
                conn.execute(f"ALTER TABLE {table} DROP COLUMN {col}")
            except sqlite3.OperationalError:
                pass        # an older SQLite, or a column an index holds: left, and unused
    want.close()
    conn.commit()


def put_offer(conn, store: str, product_id: str, name: str, now: int, **fields) -> int:
    """Record that a store has this product today. Returns the offer's id."""
    cols = ["store", "product_id", "name", "first_seen", "last_seen", *fields]
    vals = [store, product_id, name, now, now, *fields.values()]
    updates = ", ".join(f"{c} = excluded.{c}" for c in ("name", "last_seen", *fields))
    row = conn.execute(
        f"INSERT INTO offer ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) "
        f"ON CONFLICT (store, product_id) DO UPDATE SET {updates} RETURNING id", vals).fetchone()
    return row[0]


def put_price(conn, offer_id: int, base: int, final: int, now: int,
              sub_final: int | None = None, ends_at: int | None = None) -> bool:
    """Record what an offer costs today. A row is added only when the price has
    changed; otherwise the row it already has is seen again. True if it changed.

    `offer.price_id` points at the offer's current row. It could be worked out
    as the newest row for the offer; it is kept because every search joins on it.
    """
    cur = conn.execute(
        "SELECT p.id, p.base, p.final, p.sub_final, p.ends_at FROM offer o "
        "JOIN price p ON p.id = o.price_id WHERE o.id = ?", (offer_id,)).fetchone()
    if cur and (cur["base"], cur["final"]) == (base, final):
        # The same price, seen again. A list does not say when a sale ends and
        # is vaguer about a subscriber's price than a game's page is, so what
        # one source knows is kept when the other does not say.
        conn.execute("UPDATE price SET last_seen = ?, ends_at = COALESCE(?, ends_at), "
                     "sub_final = COALESCE(?, sub_final) WHERE id = ?", (now, ends_at, sub_final, cur["id"]))
        return False
    pid = conn.execute(
        "INSERT INTO price (offer_id, base, final, sub_final, ends_at, first_seen, last_seen) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", (offer_id, base, final, sub_final, ends_at, now, now)).lastrowid
    conn.execute("UPDATE offer SET price_id = ? WHERE id = ?", (pid, offer_id))
    return True


def put_concept(conn, concept_id: str, name: str, platforms: str, now: int) -> None:
    """Record that the store lists this game today."""
    conn.execute(
        "INSERT INTO concept (id, name, platforms, first_seen, last_seen) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT (id) DO UPDATE SET name = excluded.name, platforms = excluded.platforms, "
        "last_seen = excluded.last_seen", (concept_id, name, platforms, now, now))


def no_price(conn, offer_id: int) -> None:
    """The store lists it and is not selling it: unreleased, withdrawn, subscription only."""
    conn.execute("UPDATE offer SET price_id = NULL WHERE id = ?", (offer_id,))


def horizon(conn, store: str) -> int:
    """Offers of `store` seen at or after this moment are still for sale."""
    rows = conn.execute(
        "SELECT started FROM sync_run WHERE source = ? AND ok = 1 ORDER BY id DESC LIMIT ?",
        (store, KEEP_FOR_RUNS)).fetchall()
    return rows[-1][0] if rows else 0


def last_run(conn, store: str):
    """(the last good run, the last run of any kind) for a store; either may be None."""
    good = conn.execute("SELECT * FROM sync_run WHERE source = ? AND ok = 1 ORDER BY id DESC LIMIT 1",
                        (store,)).fetchone()
    last = conn.execute("SELECT * FROM sync_run WHERE source = ? AND finished IS NOT NULL "
                        "ORDER BY id DESC LIMIT 1", (store,)).fetchone()
    return good, last


def now() -> int:
    return int(time.time())
