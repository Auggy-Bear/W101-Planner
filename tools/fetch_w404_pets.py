#!/usr/bin/env python3
"""Capture W404 pet max attributes and per-pet talent pools."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data' / 'raw' / 'Wizard404 Pets' / 'pet_names.json'
OUT = ROOT / 'data' / 'processed' / 'w404_pets.json'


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
                time.sleep(max(1, min(int(exc.headers.get('Retry-After') or 2 ** attempt), 30)))
                continue
            raise
        except Exception:
            time.sleep(min(2 ** attempt, 8))
    raise RuntimeError(f'failed pet {tid}')


def main():
    key = os.environ.get('W404_API_KEY', '').strip()
    if not key:
        raise SystemExit('Set W404_API_KEY')
    raw = json.loads(RAW.read_text(encoding='utf-8-sig'))
    seen, ids = set(), []
    for row in raw:
        name = row.get('displayName')
        tid = int(row['templateId'])
        if name and name not in seen:
            seen.add(name)
            ids.append((tid, name, row.get('school') or ''))
    print(f'pets to fetch: {len(ids)}', flush=True)

    def work(row):
        tid, name, school = row
        time.sleep(0.7)
        payload = fetch(tid, key)
        data = payload.get('data') or {}
        parsed = (data.get('item') or {}).get('parsed_data') or data.get('parsed_data') or {}
        info = parsed.get('pet_info') or {}
        max_stats = {}
        for stat in info.get('max_stats_list') or []:
            if stat.get('name'):
                max_stats[stat['name']] = stat.get('value') or 0
        talents = []
        for talent in info.get('talents') or []:
            talents.append({
                'n': talent.get('display_name') or '',
                'r': talent.get('rank') or 0,
                'effects': [e.get('effect_name') for e in (talent.get('effect_list') or []) if e.get('effect_name')],
            })
        return {
            'id': tid,
            'n': name,
            'school': school,
            'max': max_stats,
            'talents': talents,
            'exclusive': bool(info.get('exclusive_pet')),
            'egg': info.get('egg_name') or '',
        }

    out = []
    if OUT.exists():
        try:
            out = json.load(open(OUT, encoding='utf-8')).get('pets') or []
        except Exception:
            out = []
    seen_ids = {int(p.get('id')) for p in out if p.get('id')}
    ids = [row for row in ids if int(row[0]) not in seen_ids]
    print(f'pending after existing: {len(ids)}', flush=True)
    done = 0
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(work, row) for row in ids]
        for fut in as_completed(futures):
            try:
                out.append(fut.result())
            except Exception as exc:
                print(f'failed: {exc}', flush=True)
            done += 1
            if done % 25 == 0:
                out.sort(key=lambda p: p['n'].lower())
                OUT.write_text(json.dumps({'count': len(out), 'pets': out}, indent=1, ensure_ascii=False), encoding='utf-8')
                print(f'{done}/{len(ids)}', flush=True)
    out.sort(key=lambda p: p['n'].lower())
    OUT.write_text(json.dumps({'count': len(out), 'pets': out}, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f'wrote {OUT} ({len(out)})', flush=True)


if __name__ == '__main__':
    main()
