# Wizard404 pet model notes

## Data captured

Source list:
```text
/data/raw/Wizard404 Pets/talents.json
```

All 632 pet talents were fetched from:
```text
GET /api/v1/talents?page=1&per_page=480
GET /api/v1/talents?page=2&per_page=480
```

Every talent was then fetched from:
```text
GET /api/v1/talents/{template_id}
```

Normalized output:
```text
/data/processed/w404_pet_talents.json
```

Counts:
```text
632 total talents
57  talents with max_stat_list (Strength / Intellect / Agility / Will / Power)
116 talents with StatisticEffectInfo
186 talents with ProvidePetPowerInfo
```

## W404 pet-editor input shape

The gear builder opens the pet builder with a compressed payload:

```js
{
  p: petTemplateId,
  t: { talentSlot: talentTemplateId, ... },
  s: { str: strength, int: intellect, agi: agility, wil: will, pow: power }
}
```

The relevant W404 fields are:

- `petData.templateId`
- `talentsData[slot].templateId`
- `baseStats.Strength`
- `baseStats.Intellect`
- `baseStats.Agility`
- `baseStats.Will`
- `baseStats.Power`

The pet preview endpoint in the W404 site is:

```text
POST /tools/pet-builder/api/build-preview
```

It is not part of the public API and is protected by the pet-builder page/CSRF
flow. The public API key cannot call it.

## Talent detail fields

Each captured talent contains:

```json
{
  "template_id": 1479843500,
  "name": "Mighty",
  "rank": 4,
  "max_stat_list": [
    {"stat_id": 0, "stat_name": "Strength", "value": 65}
  ],
  "effect_list": [],
  "pet_power_info": null
}
```

Attribute talents use `max_stat_list`:

```text
Strength
Intellect
Agility
Will
Power
```

Stat-effect talents use `effect_list` entries such as:

```text
PetTalentFireDamage02
PetTalentFireCriticalHit02
PetTalentAllReduceDamage02
PetTalentDeathReduceDamage03
```

Power/maycast talents use `pet_power_info`:

```text
effect_name
power_display_name
power_description
cooldown
happiness_cost
combat_talent
```

## Trait calculation

The gear builder's pet-trait calculator handles these effect names:

```text
StartingPips              -> pips / power pips
CanonicalMaxEnergy        -> energy
CanonicalAllArchmastery   -> archmastery
SpeedBuff                 -> speed
CanonicalAllFishingLuck   -> fishing luck
Canonical<School>Mastery  -> masteries
```

This is visible in `gear_builder_traits.js`.

## Attribute-based pet values

The public talent API does **not** expose the numeric value for effect names such
as `PetTalentFireDamage02`. It gives the effect identifier only. The pet builder
resolves those values through its private `/tools/pet-builder/api/build-preview`
response.

To mimic W404 exactly, capture that response for:

1. each pet template,
2. each selected talent combination,
3. each five-attribute input set,
4. each pet level/rank.

The returned payload contains the resolved talent effects and preview stats. Do
not invent a Strength/Will/Agility formula; use the builder response as the
authority.

## Suggested local pet model

```js
pet = {
  templateId,
  name,
  school,
  baseAttributes: {
    strength, intellect, agility, will, power
  },
  attributeBonuses: {
    strength, intellect, agility, will, power
  },
  talents: [
    {
      slot,
      templateId,
      name,
      rank,
      maxStatList: [...],
      effects: [...],
      powerInfo: {...}
    }
  ],
  traits: [...],
  derivedStats: {
    // populated by the W404 build-preview formula/capture
  }
}
```

The final pet totals should be:

```text
baseAttributes
+ max_stat_list bonuses from equipped talents
+ attribute-derived stat values
+ direct talent effects
+ traits
```

## Missing public-data piece

There is no public pet-species catalog endpoint:

```text
/api/v1/items?type=pet          -> 0 results
/api/v1/pets                    -> 404
/api/v1/pet-traits              -> 404
/tools/pet-builder/api/...      -> 403
```

The pet species/base-attribute catalog must be captured from the W404 pet
builder page or a published pet build. Talent data is complete; pet species/base
data is the remaining blocker.
