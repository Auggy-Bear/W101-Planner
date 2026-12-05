# Manually using the Wizard404 API

Docs: https://wizard404.com/api/v1/docs#/items

The docs page is Cloudflare-protected for scripts, but loads normally in a browser.

## Can I use it without the API key?

Yes for the normal read/list endpoints. A test request returned JSON without any
key:

```
https://wizard404.com/api/v1/items?page=1&per_page=2
```

API keys are for bots/higher access; the bulk endpoint is wikimaster-only.
Until the key is available, use the public read/list endpoints.

## Easiest: browser

Paste a URL into the address bar:

```
https://wizard404.com/api/v1/items?page=1&per_page=50
```

The browser displays JSON. Save with `Ctrl+S` or copy it into a file.

The same public search endpoint used by the website:

```
https://wizard404.com/api/search?view=items&type=gear&sub_type=Hat&page=1&per_page=480
```

Change `page=2`, `page=3`, ... to collect the rest. The 480-hat capture is page 1
of 21.

## Easiest with parameters: Swagger "Try it out"

1. Open the docs URL in a browser.
2. Open **items**.
3. Click `GET /api/v1/items`.
4. Click **Try it out**.
5. Fill `page`, `per_page`, filters.
6. Click **Execute**.
7. Copy the **Request URL** or the JSON response.

If the docs shows an **Authorize** button, enter the key there after Dec 5. The
OpenAPI file does not declare the auth scheme, so use whatever the docs/key page
specifies rather than guessing.

## PowerShell

```powershell
$uri = 'https://wizard404.com/api/v1/items?page=1&per_page=50'
$response = Invoke-RestMethod -Uri $uri
$response.data.pagination
$response.data.items | Select-Object -First 5 displayName, type, level
```

Save a page:

```powershell
Invoke-RestMethod $uri |
  ConvertTo-Json -Depth 100 |
  Set-Content 'w404-items-page1.json' -Encoding UTF8
```

Capture all 21 hat pages (one request per second):

```powershell
$base = 'https://wizard404.com/api/search?view=items&type=gear&sub_type=Hat&per_page=480'
1..21 | ForEach-Object {
  Invoke-RestMethod "$base&page=$_" |
    ConvertTo-Json -Depth 100 |
    Set-Content ("hats-{0:D2}.json" -f $_) -Encoding UTF8
  Start-Sleep -Seconds 1
}
```

## With the API key after Dec 5

Store it as an environment variable, never in the repo:

```powershell
$env:W404_API_KEY = 'paste-key-here'
```

Use the header the docs/key page specifies, for example:

```powershell
$headers = @{ Authorization = "Bearer $env:W404_API_KEY" }
Invoke-RestMethod $uri -Headers $headers
```

If the docs says `X-API-Key`, use that instead. Confirm the exact scheme first.

## Important endpoints

| Endpoint | Use |
|---|---|
| `GET /api/v1/items` | List/search all item categories |
| `GET /api/v1/items/{template_id}` | One item |
| `GET /api/v1/items/{template_id}/preview` | Tooltip stats |
| `GET /api/v1/bulk/gear` | All gear, cursor paging; **wikimaster only** |
| `GET /api/search?...` | Public site search/list used by the HTML page |

Bulk parameters: `limit` 1–200, `cursor`, `fields`, `name`, `template_ids`.

## Rate limits

Shared budget: **50 requests / 10 seconds** and **120 / minute**.
List/search: 120/minute. Detail: 60/minute.

For 21 pages, one request per second is plenty. On `429`, read `Retry-After` and
wait; do not retry in a tight loop.

## Do not

- Do not put the key in a URL or commit it.
- Do not crawl the 6,784 mixed pages; filter by `type=gear` / `sub_type`.
- Do not use the full site search for bulk; use the gear type filter or bulk
  endpoint.


## Detail fetch script

`tools/fetch_wizard404_details.py` walks every captured gear list, fetches the
item-detail endpoint, saves the raw response, and extracts the fields the planner
needs.

Dry run first:

```powershell
python tools/fetch_wizard404_details.py --dry-run
```

Fetch gear details at 55 requests/minute:

```powershell
python tools/fetch_wizard404_details.py --rpm 55
```

With a key:

```powershell
$env:W404_API_KEY = 'paste-key-here'
python tools/fetch_wizard404_details.py --rpm 55
```

If the key uses a different header:

```powershell
python tools/fetch_wizard404_details.py --auth-header X-API-Key --auth-prefix ''
```

Include gems/pins too:

```powershell
python tools/fetch_wizard404_details.py --include-jewels --rpm 55
```

Extract again from already-saved raw files:

```powershell
python tools/fetch_wizard404_details.py --extract-only
```

Outputs:

```
data/raw/Wizard404 Details/raw/{templateId}.json
data/raw/Wizard404 Details/details.jsonl
data/raw/Wizard404 Details/details.csv
data/raw/Wizard404 Details/errors.jsonl
```

Raw files are skipped on rerun, so the job is resumable. The whole output folder
is gitignored because it can contain tens of thousands of files.

At 55/minute, 54,872 gear items takes about **16.6 hours**. At 120/minute it is
about **7.6 hours**. The detail endpoint is documented at 60/minute, so 55 is the
safe default.


## Save item pages as HTML (Ctrl+S equivalent)

`tools/save_wizard404_pages.py` opens gear pages in a real Chrome window via
Playwright, waits for the acquisition section, and writes the rendered HTML.

Install once:

```powershell
python -m pip install playwright
```

Chrome channel does not need the Playwright Chromium download. If Chrome is not
installed:

```powershell
python -m playwright install chromium
python tools/save_wizard404_pages.py --channel chromium --limit 30
```

Save the first 30 items:

```powershell
python tools/save_wizard404_pages.py --limit 30
```

Dry run:

```powershell
python tools/save_wizard404_pages.py --limit 30 --dry-run
```

Specific IDs:

```powershell
python tools/save_wizard404_pages.py --ids 532561,537273 --limit 30
```

Output:

```
data/raw/Wizard404 Pages/gear-{templateId}.html
data/raw/Wizard404 Pages/manifest.jsonl
```

The first run opens a Cloudflare challenge. Solve it in the Chrome window; the
script waits up to 90 seconds per page and then retries on the next run.

The page HTML contains machine-readable acquisition sections:

```html
<div class="spell-acquisition-section drop-category-section"
     data-category="dropped-by">
```

Each source has `data-template-id`, `data-item-type` and `data-item-name`.

Scene objects use:

```html
data-category="scene-objects"
data-template-id="643221"
data-item-type="ground_object"
```

The page output/HTML is gitignored; it is local source material.


## Mob drop reverse index

The mob list has **7,338 mobs**, far fewer than 59,635 items.

`tools/fetch_wizard404_mob_drops.py`:

1. Fetches `/api/v1/mobs` pages.
2. Fetches `/api/v1/mobs/{templateId}/drops` for each mob.
3. Collects every item template ID in the resolved drop payload.
4. Intersects those IDs with the 59,635 gear/jewel detail IDs.
5. Writes an item -> mobs index.

Run:

```powershell
$env:W404_API_KEY = 'paste-key-here'
python tools/fetch_wizard404_mob_drops.py --rpm 55
```

Test with 20 mobs:

```powershell
python tools/fetch_wizard404_mob_drops.py --rpm 55 --limit 20
```

Rebuild outputs from saved raw mob files:

```powershell
python tools/fetch_wizard404_mob_drops.py --extract-only
```

Outputs:

```
data/raw/Wizard404 Mob Drops/mobs.json
data/raw/Wizard404 Mob Drops/raw/{mobId}.json
data/raw/Wizard404 Mob Drops/mob_drops.jsonl
data/raw/Wizard404 Mob Drops/item_sources.jsonl
data/raw/Wizard404 Mob Drops/item_sources.csv
data/raw/Wizard404 Mob Drops/errors.jsonl
```

Runtime at 55/minute:

```
7,338 mobs ≈ 2.2 hours
At 120/minute ≈ 1.0 hour
```

This covers creature drops. Scene-object drops still need a separate pass, but
the mob drop payloads also expose chest IDs such as `643221`.

Targeted gear-dropper test:

```powershell
python tools/fetch_wizard404_mob_drops.py --mob-ids 537273 --rpm 55
```

That should produce an `item_sources.csv` containing gear drops from Elephant
Spectral Guardian, including `Absolute Zero Brim` if the resolved loot table
contains it.
