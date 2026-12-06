# Wizard101 Build Planner

A standalone, single-file Wizard101 gear planner. It runs locally in the browser
from one HTML file with no server or network requests.

**Open the planner:** [auggy-bear.github.io/W101-Planner](https://auggy-bear.github.io/W101-Planner/versions/v3/dist/wizard101_build_v3.html?v=20261206-v3)

**Build file on GitHub:** [versions/v3/dist/wizard101_build_v3.html](https://github.com/Auggy-Bear/W101-Planner/blob/main/versions/v3/dist/wizard101_build_v3.html)

The GitHub Pages entry point is [index.html](index.html), which redirects to the
current build.

## Current data

The app is built from Wizard404 data:

```text
54,528 items
16,696 items with creature-drop sources
1,990 gems
1,422 pins
41 item sets
59,635 item-detail records
```

Wizard404 is authoritative for items, stats, levels, sockets, decks, badges,
sets and acquisition. The wiki is used only for the temporary source/world
overlay and the level base-stat table, both stored as compact committed indexes.

## Repository layout

```text
index.html                     GitHub Pages entry point
build.py                       Rebuild + verification
build.ps1                      PowerShell convenience wrapper
versions/v3/
  app_template.html            Current UI and client-side logic
  planner_core.py              Shared item payload helpers
  build_v3_app.py              Wizard404-only build
  wizard404.py                 W404 list/detail normalization
  config.py                    Defaults and number coercion
  assets/                      Embedded game fonts, icons and sheet art
  dist/wizard101_build_v3.html Current standalone app

versions/v2/
  dist/wizard101_build_v2.html Previous standalone app (kept available)

tools/
  build_wiki_source_index.py   Builds the compact source/world overlay
  db_reader.py                 Reads split wiki SQLite parts for the source index
  merge_wizard404_jewels.py    Builds W404-only gems/pins
  fetch_wizard404_details.py   Item-detail capture
  fetch_wizard404_mob_drops.py Mob-drop capture + reverse index
  verify_build.py              Validates the generated payload

data/
  processed/                   Committed small indexes/catalogues
  reference/                   API and capture notes
  raw/                         Local-only captures (ignored)
  items/                       Local-only SQLite parts (ignored)
```

## Rebuild

```powershell
python build.py
```

The script:

1. rebuilds `wiki_sources.json` when `data/items/` is present
2. regenerates the Wizard404 gem/pin catalogues
3. builds `versions/v2/dist/wizard101_build_v2.html`
4. validates item/source/gem/pin counts

The current build is under 25 MB and can be served directly by GitHub Pages.

## GitHub Pages

The site is intended to serve from `main` and `/ (root)`:

`https://auggy-bear.github.io/W101-Planner/versions/v3/dist/wizard101_build_v3.html?v=20261206-v3`

Keep `index.html` and `versions/v2/dist/wizard101_build_v2.html` in the repo.

## Data updates

See [data/README.md](data/README.md). The large capture folders are intentionally
not committed; the committed processed files are enough to run the planner.
