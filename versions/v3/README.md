# Planner v3 (test)

Experimental Wizard404-only planner with:

- **Build** - gear search, optimizer and equipped set
- **Character** - four auto-updating stat pages:
  - Traits
  - Advanced Traits
  - Advanced Traits II
  - Misc. Traits

The stat pages use the W404 base parchment sheets as the main visual layer and
render the values, labels, school icons and stats on top at the W404 sheet
coordinates. The four base files are:

```text
Background_Inspect_Player_Traits.dds
Background_Inspect_Player_Traits_2.dds
Background_Inspect_Player_Traits_3.dds
Background_Donate_Pet.dds
```

All four backgrounds and the school/stat icons are embedded into the HTML.

A **Pet** card accepts final pet talent bonuses. Pet stats are included in the
displayed totals, Character pages and Copy build, but do not change which gear
Best in Slot selects.

## Test build

Open:

```text
versions/v3/dist/wizard101_build_v3.html
```

## Rebuild

From this directory:

```powershell
python build_v3_app.py
```

`assets/` contains the W404 backgrounds and school icons embedded by the builder.

## Pet model

Pets are manual for this test:

```text
name
talent name
stat
school (All schools or one school)
value
```

This is until Wizard404 pet/talent data is captured into the app. Pet bonuses do
not affect the optimizer, only displayed totals.

## Not yet included

- automatic W404 pet/talent catalogue
- pet jewels and pet set bonuses
- in-game screenshot/text import
- the full game icon set; backgrounds and school icons are included


## Pet builder and source enrichment

The pet card now includes five base attributes and a W404 talent picker backed by
all 632 captured talents. Attribute talents add to the displayed pet attributes;
exact W404 talent-effect values still require the protected pet-builder preview.

Item source tooltips now include W404 vendor/craft/drop details and badge
requirements. The W404 API and pet model notes live under `data/reference` and
`data/processed`.


W404 pet names are embedded from `type=gear&sub_type=pet`; the species field uses the same typeahead/datalist pattern as pet talents. Item source tooltips include W404 vendor/craft/drop acquisition details and badge requirements.


The mount line below Pet includes 51 W404 mounts with character stats or set bonuses. Mount stats and mount set membership are included in totals and Best in Slot analysis when enabled in Setup.


Pet talents are fixed to five slots. Pets also expose one Star jewel socket with Type/School/Jewel filters; auto-selection requires the pet to be included and auto-gems enabled.
