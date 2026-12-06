#!/usr/bin/env python3
"""Finish the W404 mount scan with a small parallel worker pool."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data' / 'raw' / 'Wizard404 Mounts.json'
OUT = ROOT / 'data' / 'processed' / 'w404_mounts.json'
WORKERS = 3


def fetch(tid, key):
    headers = {'Authorization': 'Bearer ' + key, 'X-API-Key': key,
               'User-Agent': 'W101Planner-local/1.0 (local development)'}
    for attempt in range(8):
        try:
            req = urllib.request.Request(f'https://wizard404.com/api/v1/items/{tid}', headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503):
                wait = int(exc.headers.get('Retry-After') or (2 ** attempt))
                time.sleep(max(1, min(wait, 30)))
                continue
            raise
        except Exception:
            time.sleep(min(2 ** attempt, 8))
    raise RuntimeError(f'failed mount {tid}')


def main():
    key = os.environ.get('W404_API_KEY', '').strip()
    if not key:
        raise SystemExit('Set W404_API_KEY')
    raw = json.loads(RAW.read_text(encoding='utf-8-sig'))
    existing = []
    if OUT.exists():
        existing = json.loads(OUT.read_text(encoding='utf-8')).get('mounts') or []
    seen = {int(m.get('id')) for m in existing}
    out = list(existing)
    pending = [int(r['templateId']) for r in raw if int(r['templateId']) not in seen]
    print(f'existing={len(out)} pending={len(pending)}', flush=True)

    def work(tid):
        time.sleep(0.7)
        payload = fetch(tid, key)
        data = payload.get('data') or {}
        parsed = (data.get('item') or {}).get('parsed_data') or data.get('parsed_data') or {}
        stats = (parsed.get('equip_effects') or {}).get('stats') or {}
        set_id = parsed.get('item_set_bonus_template_id') or 0
        row = next((r for r in raw if int(r['templateId']) == tid), {})
        return {
            'id': tid,
            'name': row.get('displayName') or parsed.get('display_name'),
            'school': row.get('school') or parsed.get('school') or '',
            'level': row.get('level') or parsed.get('level') or 0,
            'icon': row.get('icon_url') or '',
            'stats': stats,
            'gearStats': row.get('gear_search_stats') or {},
            'set': set_id,
        }

    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(work, tid): tid for tid in pending}
        for fut in as_completed(futures):
            tid = futures[fut]
            try:
                out.append(fut.result())
            except Exception as exc:
                print(f'failed {tid}: {exc}', flush=True)
            done += 1
            if done % 50 == 0:
                print(f'fetched {done}/{len(pending)}', flush=True)

    # Keep mounts with a character stat or a set id; SpeedBuff alone is not a
    # character-sheet stat.
    usable = []
    for m in out:
        useful = any(k != 'SpeedBuff' and v for k, v in (m.get('stats') or {}).items())
        if useful or m.get('set'):
            usable.append(m)
    usable.sort(key=lambda m: (m.get('name') or '').lower())
    OUT.write_text(json.dumps({'count': len(usable), 'mounts': usable}, indent=1), encoding='utf-8')
    print(f'wrote {OUT} ({len(usable)} usable of {len(out)})', flush=True)


if __name__ == '__main__':
    main()
