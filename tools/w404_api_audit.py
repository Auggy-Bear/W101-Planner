#!/usr/bin/env python3
"""Audit Wizard404 raid items and badge requirements.

The API key is intentionally NOT stored in this file. Supply it through the
environment:

    $env:W404_API_KEY = "w404_dev_..."
    python tools/w404_api_audit.py

This script:
  * reads the locally built v3 catalog,
  * finds items carrying the Raid source bit,
  * finds items with badge requirements,
  * for each badge item, reads /api/v1/items/{template_id},
  * extracts purchase_requirements entries whose class is ReqHasBadge,
  * writes JSON and Markdown reports under data/processed/.

The public API does not expose the Raid source bit on item detail records.
Raid membership comes from the local Wizard404 source overlay (wiki_sources).
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'versions' / 'v3' / 'dist' / 'wizard101_build_v3.html'
OUT = ROOT / 'data' / 'processed'

TYPE_NAMES = ['Hat', 'Robe', 'Boots', 'Wand', 'Athame', 'Amulet', 'Ring', 'Deck']
RAID_BIT = 10


def load_catalog() -> dict:
    import json as _json
    text = BUILD.read_text(encoding='utf-8')
    match = re.search(r'const DATA = (\{.*?\});\n', text)
    if not match:
        raise SystemExit(f'Could not find DATA in {BUILD}')
    return _json.loads(match.group(1))


def fetch_item(tid: int, key: str) -> dict:
    headers = {
        'Authorization': 'Bearer ' + key,
        'X-API-Key': key,
        'User-Agent': 'W101Planner-local/1.0 (local development)',
    }
    url = f'https://wizard404.com/api/v1/items/{tid}'
    for attempt in range(5):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503):
                wait = int(exc.headers.get('Retry-After') or (2 ** attempt))
                time.sleep(max(1, min(wait, 60)))
                continue
            raise
        except Exception:
            time.sleep(2 ** attempt)
    raise RuntimeError(f'Could not fetch item {tid}')


def badge_requirements(payload: dict) -> list[dict]:
    parsed = (payload.get('data') or {}).get('parsed_data') or {}
    out = []
    for req in ((parsed.get('purchase_requirements') or {}).get('requirements') or []):
        if req.get('class') != 'ReqHasBadge':
            continue
        out.append({
            'badge_name': req.get('badge_name'),
            'badge_display_name': req.get('badge_display_name'),
            'apply_not': bool(req.get('apply_not')),
        })
    return out


def main() -> None:
    key = os.environ.get('W404_API_KEY', '').strip()
    if not key:
        raise SystemExit('Set W404_API_KEY in the environment first.')

    data = load_catalog()
    items = data.get('items') or []
    raid = [it for it in items if (int(it.get('src') or 0) >> RAID_BIT) & 1]
    badge = [it for it in items if it.get('bd')]

    raid_doc = {
        'source': 'Wizard404 local catalog / wiki_sources source mask',
        'source_bit': RAID_BIT,
        'source_name': 'Raid',
        'count': len(raid),
        'items': [
            {k: it.get(k) for k in ('tid', 'n', 'l', 't', 's', 'src', 'bd', 'bg')}
            for it in sorted(raid, key=lambda x: (x.get('t', 0), x.get('l', 0), x.get('n', '')))
        ],
    }
    (OUT / 'w404_raid_items.json').write_text(
        json.dumps(raid_doc, indent=1, ensure_ascii=False), encoding='utf-8')

    badge_items = []
    for number, item in enumerate(badge, 1):
        tid = int(item['tid'])
        payload = fetch_item(tid, key)
        parsed = (payload.get('data') or {}).get('parsed_data') or {}
        badge_items.append({
            'template_id': tid,
            'name': item.get('n'),
            'level': item.get('l'),
            'local_badge_names': item.get('bg'),
            'local_badge_flag': bool(item.get('bd')),
            'badge_requirements': badge_requirements(payload),
            'purchase_requirements': parsed.get('purchase_requirements'),
            'acquisition': parsed.get('acquisition'),
        })
        if number % 10 == 0:
            print(f'badge audit {number}/{len(badge)}')
        time.sleep(0.55)

    audit = {
        'raid_count': len(raid),
        'raid_types': {TYPE_NAMES[k]: v for k, v in sorted(Counter(it.get('t') for it in raid).items())},
        'raid_levels': dict(sorted(Counter(it.get('l') for it in raid).items())),
        'badge_count': len(badge),
        'badge_items': badge_items,
    }
    (OUT / 'w404_api_badge_audit.json').write_text(
        json.dumps(audit, indent=1, ensure_ascii=False), encoding='utf-8')

    badge_names = Counter(
        req.get('badge_display_name')
        for item in badge_items
        for req in item.get('badge_requirements') or []
    )
    acquisition_keys = Counter(
        key for item in badge_items for key in (item.get('acquisition') or {})
    )
    report = [
        '# Wizard404 raid and badge audit',
        '',
        f'- Raid items: **{len(raid)}**',
        f'- Badge-required items: **{len(badge)}**',
        f'- Badge items with API ReqHasBadge data: **{sum(1 for x in badge_items if x["badge_requirements"])}**',
        '',
        '## Raid item types',
        '',
        '| Type | Count |',
        '|---|---:|',
    ]
    for name, count in sorted(audit['raid_types'].items(), key=lambda kv: -kv[1]):
        report.append(f'| {name} | {count} |')
    report += ['', '## Raid level distribution', '', '| Level | Count |', '|---|---:|']
    for level, count in sorted(audit['raid_levels'].items()):
        report.append(f'| {level} | {count} |')
    report += ['', '## Badge requirements', '', '| Badge | Items |', '|---|---:|']
    for name, count in badge_names.most_common():
        report.append(f'| {name or "(unnamed)"} | {count} |')
    report += [
        '',
        '## Method',
        '',
        '- Raid membership uses the Wizard404 local source overlay bit 10.',
        '- Badge requirements were read from `/api/v1/items/{template_id}` at',
        '  `data.parsed_data.purchase_requirements.requirements[]` where',
        '  `class == "ReqHasBadge"`.',
        '- The public item-detail API does not expose a Raid source field; the',
        '  local Wizard404 source overlay is required for that classification.',
        '',
        '## Acquisition fields on badge items',
        '',
        ', '.join(f'`{k}`: {v}' for k, v in acquisition_keys.most_common()) or '(none)',
        '',
    ]
    (OUT / 'w404_raid_badge_report.md').write_text('\n'.join(report), encoding='utf-8')
    print(f'raid={len(raid)} badge={len(badge)} badge-api={sum(1 for x in badge_items if x["badge_requirements"])}')


if __name__ == '__main__':
    main()
