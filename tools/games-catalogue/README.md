# games-catalogue

A local catalogue of **every game sold on the UK PlayStation Store and on
Steam**, for researching what to play, on sale or not. One row is one game,
with:

- Steam's review score and count, and players' tags (with their strength);
- the PlayStation star rating, genres, PEGI descriptors, number of players;
- every language each store lists for the game (on-screen text and voice on
  both; Steam also says which are subtitles), each store's own answer;
- Steam Deck status (verified, playable, unsupported, untested);
- tonight's price on both stores, the discount and when it ends, and the
  lowest price seen.

It is for research, not for deals: a sale is one filter, never the default.

## How it works

- **A nightly sync** (`python -m games sync`, from cron) reads the PlayStation
  Store's Browse list and its price lists, the whole Steam catalogue (paged
  by app id), and a budget of PlayStation game pages for what the lists lack
  (languages, star ratings, descriptions). Each run is recorded; a run that
  reads much less than the last good one counts as a failure and does not
  make offers disappear.
- **Everything lives in one SQLite file**, `data/games.db` (or `GAMES_DB`).
  It is a cache: deleting it costs one sync and the record of past prices.
- **The search reads one prepared table** (`listing`), rebuilt after every
  sync, a price check or a manual link.

## Matching rules

- Which PlayStation editions are one game is the store's own grouping.
- A PlayStation game and a Steam game are linked by name only, and never
  fuzzily: equal after normalising the title (case, punctuation, trademark
  signs, the platform, "edition" words), or failing that equal as the same work (a
  remaster or director's cut is the same work). A wrong match puts another
  game's tags on a game, so an unsure match is left unmade.
- A match is corrected by hand with `python -m games link <psn-id> <appid>`
  (or `none`); the correction survives every later sync.
- A PlayStation game's languages come from its own UK page and are unknown
  until that page is read; they are never filled in from Steam. Unknown is
  never taken for "no": a language search says how many games it could not
  judge.
- A game with no tags is not a game without horror: a search says how many
  games its tag filters could not see, and `not_on_steam` shows them.
- A subscriber's price (PS Plus) is never shown as the price.

## Your taste ledger

The catalogue knows nothing about you. Pass what you have already played,
and the search leaves those games out and names them with your verdict, so a
recommendation never suggests something you have been through. A ledger is
a JSON list:

```json
[{"title": "Disco Elysium", "verdict": "loved"},
 {"title": "Mass Effect", "verdict": "loved", "series": true},
 {"title": "Hades", "verdict": "queued", "hide": false}]
```

or a markdown list (`- Disco Elysium: loved`). An entry is hidden unless it
says `"hide": false` (a game you want and have not played: shown, marked).
`series` hides the numbered games of a series too (*Mass Effect 2*, but
not *Mass Effect: Andromeda*). In a knowledge
vault, generate this list from your taste ledger.

## Setup

Python 3.11+, standard library only. The stores must be reachable over TLS
from the machine (run it on a server if your laptop's Python cannot).

```bash
cp -r ai-knowledge-vault/tools/games-catalogue ~/games-catalogue && cd ~/games-catalogue
python -m games sync                       # first full read: allow some time
python -m games search '{"platform": "deck", "tags": ["Story Rich"], "min_rating": 85}' --ledger ~/ledger.json
python -m games search '{"platform": "ps5", "language": "Japanese", "language_as": "voice"}'
python -m games detail "Disco Elysium"
```

A file made by an older version gains new columns on first use. Languages
start unknown there: Steam's fill in at the next sync, the PlayStation's as
the nightly round re-reads each game's page.

Nightly, from cron:

```
30 3 * * * cd ~/games-catalogue && python -m games sync >> data/sync.log 2>&1
```

Search filters (the JSON keys): `platform` (any, ps5, deck), `text`,
`on_sale`, `max_price` (pounds), `min_discount`, `tags`, `any_tags`,
`not_tags`, `not_main_tags`, `min_rating`, `min_ratings`, `language` (an
English name such as "German" or a code such as `de` or `pt-br`; a code
without a region matches every region), `language_as` (text, the default:
interface or subtitles; voice; subtitles, Steam only), `deck` (verified, playable), `released_after`, `about` (words in the
store's description), `not_on_steam`, `min_stars`, `sort` (rating, reviews,
discount, price, release), `limit`, `offset`. Wrap `games.report.search` and
`games.report.detail` as MCP tools to give Claude the catalogue.

The PlayStation lists are an unofficial API named by a persisted-query hash
in `games/psn.py`. When a sync fails naming a persisted query, read the new
hash off the store's page; nothing else changes.

## Tests

No network:

```bash
python tests/test_games.py
```
