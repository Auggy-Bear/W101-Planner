# Wiki dependency audit

Audit of the v3 pipeline and the remaining Wizard101 Wiki inputs.

## What still depends on the Wiki

### 1. Source and world overlay

File:
```text
data/processed/wiki_sources.json
```

Used by:
```text
versions/v3/build_v3_app.py
  load_wiki_sources()
  wiki_sources.get((type, normalized name, level key, school))
```

It supplies:
- acquisition source bitmask, including `Raid`
- world names
- source bits that the current W404 detail records do not provide

The current catalog has **821 Raid items** derived from this overlay. There is no
Raid field on the Wizard404 item-detail API.

### 2. Base character stats

File:
```text
data/processed/base_stats.json
```

This is the only retained Wiki-derived stat table. It supplies health, mana,
power pips, energy, shadow pip rating, archmastery and pip-conversion base values
by level.

The Wizard404 public API does not expose the base-stat progression.

### 3. Build/recapture tools

```text
build.py
tools/build_wiki_source_index.py
tools/db_reader.py
data/items/   (split Wiki SQLite used only to regenerate wiki_sources.json)
```

These are not used at runtime by the built v3 HTML, but they are needed if the
source/world overlay is regenerated.

### 4. What is already Wizard404-only

- Gear names, stats, schools, levels, sockets, jewels and pins come from W404.
- W404 item list/detail captures.
- W404 mob-drop reverse index.
- Set bonuses and acquisition text.

## Wizard404 API replacements and gaps

W404 item detail:
```text
GET /api/v1/items/{template_id}
```

Available fields:
```text
parsed_data.acquisition.sold_by
parsed_data.acquisition.crafted_by
parsed_data.acquisition.included_in
parsed_data.purchase_requirements
parsed_data.equip_requirements
parsed_data.jewel_sockets
```

W404 API source coverage:

| Source | Wizard404 | Notes |
|---|---|---|
| Vendor | Yes | `acquisition.sold_by` |
| Crafted | Yes | `acquisition.crafted_by` |
| Bundle | Yes | `acquisition.included_in` |
| Creature Drop | Partial | use `/api/v1/mobs/{id}/drops` plus item reverse index |
| Card Pack | Not reliable | pack templates exist, full contents need separate capture |
| Quest | No field | keep local source overlay |
| Fishing | No field | keep local source overlay |
| Gift Card | No field | keep local source overlay |
| Locked Chest | Partial | source capture needed |
| Promo Code | No field | keep local source overlay |
| Raid | **No field** | no W404 item API equivalent found |
| World | Not on item detail | keep local overlay |

Badge requirements:
```text
parsed_data.purchase_requirements.requirements[]
  class == "ReqHasBadge"
```

This is usable from W404 and was verified on all **76** current badge-gated items.

## Recommendation

Keep `wiki_sources.json` and `base_stats.json` for now. Replacing them requires:

1. A complete W404 mob-drop and pack-content reverse index.
2. A Raid source list from a non-item-API source (or a maintained W404 capture).
3. A W404 base-stat source, which does not currently exist in the public API.

Do not remove the Wiki overlay until those three are available.
