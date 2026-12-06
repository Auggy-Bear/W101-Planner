#!/usr/bin/env python3
"""Fetch every Wizard404 pet talent detail and normalize the fields the pet
builder needs.

The API key is read from W404_API_KEY and is never stored in the output.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data' / 'raw' / 'Wizard404 Pets' / 'talents.json'
OUT = ROOT / 'data' / 'processed' / 'w404_pet_talents.json'


def fetch(tid: int, key: str) -> dict:
    headers = {
        'Authorization': 'Bearer ' + key,
        'X-API-Key': key,
        'User-Agent': 'W101Planner-local/1.0 (local development)',
    }
    url = f'https://wizard404.com/api/v1/talents/{tid}'
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers=headers)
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
    raise RuntimeError(f'failed talent {tid}')


def normalize(payload: dict, fallback: dict) -> dict:
    parsed = ((payload.get('data') or {}).get('talent') or {}).get('parsed_data') or {}
    return {
        'template_id': parsed.get('template_id') or fallback.get('templateId'),
        'name': parsed.get('display_name') or fallback.get('displayName'),
        'object_name': parsed.get('object_name') or fallback.get('objectName'),
        'rank': parsed.get('rank') if parsed.get('rank') is not None else fallback.get('rank'),
        'description': parsed.get('description') or fallback.get('description') or '',
        'max_stat_list': parsed.get('max_stat_list') or [],
        'effect_list': parsed.get('effect_list') or [],
        'pet_power_info': parsed.get('pet_power_info'),
        'breeds_as_talent_name': parsed.get('breeds_as_talent_name') or '',
        'retired': bool(parsed.get('retired')),
        'unsearchable': bool(parsed.get('unsearchable')),
    }


def main() -> None:
    key = os.environ.get('W404_API_KEY', '').strip()
    if not key:
        raise SystemExit('Set W404_API_KEY in the environment first.')
    talents = json.loads(SOURCE.read_text(encoding='utf-8-sig'))
    rows = []
    for index, item in enumerate(talents, 1):
        tid = int(item['templateId'])
        payload = fetch(tid, key)
        rows.append(normalize(payload, item))
        if index % 25 == 0:
            print(f'fetched {index}/{len(talents)}', flush=True)
        time.sleep(1.0)
    OUT.write_text(json.dumps({
        'source': 'Wizard404 /api/v1/talents and /api/v1/talents/{template_id}',
        'count': len(rows),
        'talents': rows,
    }, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f'wrote {OUT} ({len(rows)} talents)')


if __name__ == '__main__':
    main()
