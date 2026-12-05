# Wizard404 → planner data checklist

Use this to decide whether Wizard404 can replace the wiki for each planner
function. Status:

- **✅** available in the Wizard404 list pages
- **⚠️** available only from item detail (or bulk)
- **❌** not available from Wizard404 item data; needs another source

## Captures already verified

| Capture | Status |
|---|---|
| Eight gear types | 116 pages, 54,961 records |
| Gem/pin jewel feed | 10 pages, 4,674 records |
| Pin-specific feed | 4 pages, **1,486 pins** |
| Pins vs jewel split | Exact same 1,486; no new pins |
| Gear stat match | 99.37% (1,336 conflicts) |

## Confirmed specifics

- `Animated Deity Cap` (1689344): **1 Power pin + 2 Sword pins**; craftable and a
  drop. The craftable recipe has the badge **Grandfather Clock Stopper**.
- `Luminescent Jellyfish Bonnet` (1768679): level **190+** and badge **Earn all
  badges for Ahmarra Challenge Mode** to purchase.
- `Absolute Zero Brim` (532561): Whiteblind Attire bundle for Crowns, creature
  drops, and `Spectral Guardian's Chest` scene object.
- `Balance Blocking Pin (100)`: **7 versions**, one per equip school.
- `Amazing Archmastery Opal +14`: **two shapes**, Square and Tear.
- `Myth Resist Pin (160)`: API level is **150**, Life; the name still says 160.
- `Chivalric Deck` (635552): detail `deck_info` has max spells 64, generic max
  copies 6, Fire max copies 8, treasure cards 32, Archmastery points 5; triangle
  socket is lockable.

## 1. Gear identity and stats

| Planner field | Wizard404 | Check |
|---|---|---|
| Name | ✅ `displayName` | Exact names, including level suffix conventions |
| Type | ✅ `sub_type` | `shoes` = Boots, `weapon` = Wands |
| School | ✅ `school` | API `All` maps to planner `Any` |
| Level | ✅ `level` | API level 0 maps to planner Any Level / 1 |
| Health | ✅ `CanonicalMaxHealth` | |
| Mana | ✅ `CanonicalMaxMana` | |
| Power pips | ✅ `CanonicalPowerPip` | |
| Shadow pip rating | ✅ `CanonicalShadowPipRating` | |
| Archmastery | ✅ `CanonicalAllArchmastery` | |
| Outgoing/Incoming Heal | ✅ `CanonicalOutHealing` / `IncHealing` | |
| Stun resist | ✅ `CanonicalStunResistance` | |
| Global damage/resist/critical/block/accuracy/pierce | ✅ canonical keys | Map carefully |
| Per-school damage/resist/critical/block/accuracy/pierce | ✅ canonical keys | |
| Per-school pip conversion | ✅ `Canonical<School>PipConversion` | |
| Flat damage / flat resist | ✅ `Canonical<School>FlatDamage` / `FlatReduceDamage` | Planner may not extract all |
| Deck size | ⚠️ detail `deck_info.max_spells` | Not in list; confirmed on Chivalric Deck |
| Max copies | ⚠️ detail `deck_info.generic_max_instances` | Also `school_max_instances` |
| Sideboard / treasure cards | ⚠️ detail `deck_info.max_treasure_cards` | |
| Archmastery points | ⚠️ detail `deck_info.max_archmastery_points` | |
| Energy / fishing luck / speed / starting pips | ✅ some canonical keys | Verify planner display uses them |

## 2. Gear detail-only fields

These are not in the 116 list pages. They require:

```
GET /api/v1/items/{templateId}
```

| Planner field | Wizard404 | Check |
|---|---|---|
| Gem sockets | ⚠️ `jewel_sockets` | Map `SOCKETTYPE_*` to Circle/Square/Tear/Triangle |
| Pin sockets | ⚠️ `jewel_sockets` | Map `PINSQUAREPIP/SWORD/SHIELD` |
| Socket locked / unlock cost | ⚠️ `jewel_sockets[].m_bLockable` | UI can show wrench/100 crowns; unlock cost is not in the detail object |
| Acquisition source | ⚠️ `acquisition` | Vendor/craft/bundle present; **drop sources are incomplete** |
| Raid membership | ❌ | No raid field; keep wiki or map separately |
| World | ❌ mostly | Acquisition has bundle/vendor, not the wiki's WorldDropped |
| Retired | ⚠️ `retired` | |
| Trade | ⚠️ flags / detail | |
| Auction | ✅/⚠️ `flag_noauction` | |
| Badge purchase requirement | ⚠️ `purchase_requirements` | Works for vendor purchases; crafted-recipe badges may not be here |
| Equip requirements | ✅/⚠️ `equip_requirements` | Level and school only; no badge equip gate |
| Item cards / maycasts | ⚠️ `equip_effects.spells` / `maycasts` | If planner displays them |
| Item set bonus | ⚠️ `item_set_bonus_template_id` | Not used by current score |

**Important:** `acquisition` is not a complete drop source. Example:
`Absolute Zero Brim` has `included_in` the Whiteblind Attire bundle in the item
detail, while the wiki has creature drops (Elephant/Gorilla/Zebra Spectral
Guardian, Tim-tim Snakeeye) and the scene object `Spectral Guardian's Chest`.
Those need mob/scene-object data, not the gear record.

Likewise, `Animated Deity Cap` gives `crafted_by` in item detail, but the
crafting badge `Grandfather Clock Stopper` is not exposed there. The recipe
preview only reports `purchase_count: 2`, not the badge names. Badge gating for
crafted gear must be captured at the recipe/NPC level.

## 3. Source filters

The planner's 12 source bits are:

```
Card Pack, Creature Drop, Crafted, Vendor, Quest, Fishing,
Gift Card, Locked Chest, Promo Code, Unknown, Gardened, Raid
```

| Source | Wizard404 |
|---|---|
| Vendor | ⚠️ `sold_by` |
| Crafted | ⚠️ `crafted_by` |
| Bundle | ⚠️ `included_in` |
| Creature drop | ❌ not on item detail; use mob drops |
| Card pack | ❌ not on item detail |
| Quest / fishing / gardening / gift card / locked chest / promo | ❌ not reliable |
| Raid | ❌ absent |

**Conclusion:** keep the wiki acquisition/source data unless you build a separate
mob-drop pipeline. Wizard404 can supply vendor/crafted/bundle and badge purchase
data, but not the full source bitmask.

## 4. Gems

| Field | Wizard404 | Check |
|---|---|---|
| Name | ✅ `displayName` | Planner shape suffixes differ |
| Shape | ✅ `jewel_type` (circle/square/triangle/tear) | |
| School | ✅ `school` | |
| Level | ✅ `level` | |
| Effect/stat/value | ✅ `gear_search_stats` | Map canonical stats to `effect/stat/value/pct` |
| No auction | ✅ flag | |
| Source / sources | ❌ list, ⚠️ detail | Planner has `src` and `sources` |
| Duplicate shape variants | ⚠️ | Deduplicate by name/level/school/shape |

Normalized comparison: **1,889 matched, 1,163 API-only, 238 planner-only**.
Do not import the 1,163 as new until shape/PvP/school suffixes are reconciled.

## 5. Pins

| Field | Wizard404 | Check |
|---|---|---|
| Name | ✅ `displayName` | API omits equip school from name |
| School | ✅ `school` | Planner puts it in the name suffix |
| Level | ✅ `level` | |
| Shape | ✅ `jewel_type` | Power/Sword/Shield |
| Effect(s) | ✅ `gear_search_stats` | Map to planner `effects` |
| No auction | ✅ flag | |
| Source | ❌ list, ⚠️ detail | |

Normalized comparison is excellent:

```
1,217 of 1,218 planner pins matched
269 API-only candidates
1 planner-only: Myth Resist Pin (160), Life
```

## 6. Global data

| Data | Wizard404 | Action |
|---|---|---|
| Base stats by level | ❌ | Keep existing `base_stats.json` |
| Level chart | ❌ | Keep existing |
| Raid item list | ❌ | Keep current 866-name list |
| Seasonal heuristic | ❌ | Keep name heuristic or inspect event fields |
| Item IDs | ✅ `templateId` | Store for detail lookups |
| Icons | ✅ URLs | Only if UI adds icons |

## 7. Normalization checks

- [ ] API `All` → planner `Any`
- [ ] API level 0 → planner Any Level / 1
- [ ] `shoes` → Boots
- [ ] `weapon` → Wands (includes staffs/relics)
- [ ] Pin names: API school suffix vs planner `(level, school)`
- [ ] Gem names: planner `(Square)`/`(Tear)`/`(PvP)` suffixes
- [ ] API duplicate names at same level across schools/shapes
- [ ] Phantom base duplicates: API uses template IDs, so the old phantom cleanup may be unnecessary
- [ ] Keep planner source/raid/socket fields when adding Wizard404 stats

## Minimum data needed before switching

1. All eight gear lists — **done**
2. All gems/pins — **done**
3. Item detail enrichment for sockets — **not done**
4. Acquisition/drop/raid fallback — **not possible from item API alone**
5. Badge purchase requirements — **detail only**
6. Base stats and raid list — **keep wiki**
7. Gem/pin name normalization — **partially done**

The planner can switch its **stat/level** source to Wizard404 now. It cannot yet
switch its **source, raid, socket, base-stat or badge** data without the detail
pipeline or a retained wiki fallback.
