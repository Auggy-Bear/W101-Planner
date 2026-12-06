#!/usr/bin/env python3
"""Fetch every W404 mount detail and keep only mounts with stats or a set id."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data' / 'raw' / 'Wizard404 Mounts.json'
OUT = ROOT / 'data' / 'processed' / 'w404_mounts.json'


def fetch(tid, key):
    headers = {'Authorization': 'Bearer ' + key, 'X-API-Key': key,
               'User-Agent': 'W101Planner-local/1.0 (local development)'}
    for attempt in range(6):
        try:
            req = urllib.request.Request(f'https://wizard404.com/api/v1/items/{tid}', headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503):
                wait = int(exc.headers.get('Retry-After') or (2 ** attempt))
                time.sleep(max(1, min(wait, 60)))
                continue
            raise
        except Exception:
            time.sleep(2 ** attempt)
    raise RuntimeError(f'failed mount {tid}')


def main():
    key = os.environ.get('W404_API_KEY', '').strip()
    if not key:
        raise SystemExit('Set W404_API_KEY')
    rows = json.loads(RAW.read_text(encoding='utf-8-sig'))
    out = []
    for index, row in enumerate(rows, 1):
        tid = int(row['templateId'])
        payload = fetch(tid, key)
        parsed = ((payload.get('data') or {}).get('item') or {}).get('parsed_data') or payload.get('data', {}).get('parsed_data') or {}
        stats = (parsed.get('equip_effects') or {}).get('stats') or {}
        set_id = parsed.get('item_set_bonus_template_id') or 0
        if set_id or any(k != 'SpeedBuff' and v for k, v in stats.items()):
            out.append({
                'id': tid,
                'name': row.get('displayName') or parsed.get('display_name'),
                'school': row.get('school') or parsed.get('school') or '',
                'level': row.get('level') or parsed.get('level') or 0,
                'icon': row.get('icon_url') or '',
                'stats': stats,
                'gearStats': row.get('gear_search_stats') or {},
                'set': set_id,
            })
        if index % 50 == 0:
            print(f'{index}/{len(rows)} kept={len(out)}', flush=True)
            OUT.write_text(json.dumps({'count': len(out), 'mounts': out}, indent=1), encoding='utf-8')
        time.sleep(1.0)
    OUT.write_text(json.dumps({'count': len(out), 'mounts': out}, indent=1), encoding='utf-8')
    print(f'wrote {OUT} ({len(out)} mounts)')


if __name__ == '__main__':
    main()
