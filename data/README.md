# Data layout

The committed files are the small, reproducible outputs needed to build and run
the planner:

```
processed/
  base_stats.json       Level base-stat tables
  gems_w404.json        1,990 usable Wizard404 gems
  pins_w404.json        1,422 usable Wizard404 pins
  wiki_sources.json     51,516-key source/world overlay (2.8 MB)
  w404_pet_talents.json 632 W404 pet talents with attribute/effect data
  w404_mounts.json      51 W404 mounts with character stats or set bonuses
  pet_jewels_w404.json  391 W404 Star-socket pet jewels
  w404_raid_badge_report.md Raid/badge audit summary
```

`base_stats.json` is the one retained wiki-derived table. Wizard404 does not
expose level base-stat progression in the captured API.

## Local-only inputs

These are required to recapture or rebuild the data but are not committed:

```
data/raw/Wizard404 Site/          Wizard404 list captures
data/raw/Wizard404 Details/       Item detail JSONL + raw responses
data/raw/Wizard404 Mob Drops/     Mob drops + item_sources.jsonl
data/items/                       Split wiki SQLite parts for source overlay
```

The raw captures total roughly 1.7 GB. Keep them outside source control or in a
release asset.

## Rebuilding the source overlay

If the wiki database under `data/items/` changes:

```powershell
python tools/build_wiki_source_index.py
```

This produces the committed `data/processed/wiki_sources.json`. The current
planner reads that index, not the SQLite database.

## Refreshing Wizard404 data

1. Recapture the W404 lists under `data/raw/Wizard404 Site/`.
2. Fetch details with `tools/fetch_wizard404_details.py`.
3. Fetch mob drops with `tools/fetch_wizard404_mob_drops.py`.
4. Run `build.py` from the repository root.

The build script regenerates the W404-only jewel catalogues, rebuilds the app,
and runs `tools/verify_build.py`.

## Reference material

`data/reference/` contains the Wizard404 API notes and data checklist. Large
capture spreadsheets under `data/reports/` are local-only and ignored.
