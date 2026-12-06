# v3 architecture

The v3 planner is a **single-file browser app**. The source stays readable; the
build embeds data and assets into the distributed HTML.

## Source vs distribution

```text
app_template.html          readable UI source (HTML + CSS + JS)
build_v3_app.py            build pipeline and data normalization
planner_core.py            item payload helpers
wizard404.py               W404 list/detail normalization
config.py                  defaults and numeric helpers
assets/                    embedded fonts, icons and character-sheet art
dist/wizard101_build_v3.html   generated standalone app
```

Build:

```powershell
cd versions/v3
python build_v3_app.py
```

The generated `dist/wizard101_build_v3.html` is the file deployed by GitHub
Pages. Edit `app_template.html` and rebuild; do not hand-edit the generated file.

## Compact payload conventions

The embedded `DATA` object is intentionally compact. Preserve these conventions
when adding data.

### Item acquisition strings

`DATA.items[].acq` is an **integer index** into `DATA.acqStrings`, not the display
string. Many items share the same acquisition text.

```js
function acqText(it) {
  return typeof it.acq === 'number'
    ? (DATA.acqStrings?.[it.acq] || '')
    : (it.acq || '');
}
```

Use `acqText(item)` in UI code. Do not convert `acq` back to a full string on
every item; that reintroduces the multi-megabyte duplication.

### Pet talents

`DATA.petTalents[].effects` is a list of effect-name strings. `power` contains
only the display fields used by the UI:

```json
{
  "effects": ["ProvideSpell"],
  "power": {
    "power_description": "...",
    "power_display_name": "..."
  }
}
```

W404's raw `effect_list[]._unparsed_data` and full `pet_power_info` are not
needed by the planner and are stripped at build time.

### Other data

- `DATA.petJewels`: 391 Star-socket pet jewels.
- `DATA.pets`: captured pet caps/talent pools; currently partial and resumable.
- `DATA.petNames`: unique W404 pet names.
- `DATA.mounts`: stat/set mounts only.
- `DATA.charAssets`: embedded WebP/data-URI game art.

## Runtime rules

- No runtime network requests.
- No API key in the app or repository.
- W404 data is cached into `data/processed/` before build.
- The output is a single HTML file; keep new dependencies local to the template
  or embedded during build.
- `versions/v2/` is retained as the previous published build.

## Publishing

The repository root `index.html` redirects GitHub Pages to the v3 build. Keep
the redirect pointed at:

```text
versions/v3/dist/wizard101_build_v3.html
```

The v2 distribution remains available at its existing path.
