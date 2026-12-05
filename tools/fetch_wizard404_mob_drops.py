#!/usr/bin/env python3
"""Build an item -> mob drop index from Wizard404's mob endpoints.

Flow:
    GET /api/v1/mobs?page=...&per_page=480
    GET /api/v1/mobs/{templateId}/drops

The raw mob/drop responses are saved, then every template ID found in a mob's
drop payload is intersected with the gear/jewel IDs we already captured. That
produces a compact item -> mobs index without scraping item pages.

Setup:
    $env:W404_API_KEY = 'paste-key-here'

Run:
    python tools/fetch_wizard404_mob_drops.py --rpm 55
    python tools/fetch_wizard404_mob_drops.py --rpm 55 --limit 20
    python tools/fetch_wizard404_mob_drops.py --extract-only

Output:
    data/raw/Wizard404 Mob Drops/mobs.json
    data/raw/Wizard404 Mob Drops/raw/{mobId}.json
    data/raw/Wizard404 Mob Drops/mob_drops.jsonl
    data/raw/Wizard404 Mob Drops/item_sources.jsonl
    data/raw/Wizard404 Mob Drops/item_sources.csv
    data/raw/Wizard404 Mob Drops/errors.jsonl
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / 'data' / 'raw' / 'Wizard404 Mob Drops'
DETAILS = BASE / 'data' / 'raw' / 'Wizard404 Details' / 'raw'
API = 'https://wizard404.com/api/v1'
MOB_TYPES = {'gear', 'jewel', 'housing'}


class Limiter:
    def __init__(self, rpm):
        self.interval = 60.0 / max(1.0, rpm)
        self.next_at = 0.0

    def wait(self):
        now = time.monotonic()
        if now < self.next_at:
            time.sleep(self.next_at - now)
        self.next_at = max(now, self.next_at) + self.interval


def request(url, headers, timeout):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.status, json.loads(response.read().decode('utf-8'))


def fetch(url, headers, timeout, limiter, retries=3):
    last = None
    for attempt in range(retries):
        limiter.wait()
        try:
            status, doc = request(url, headers, timeout)
            if status == 200 and doc.get('success', True):
                return doc, None
            last = f'HTTP {status}'
        except urllib.error.HTTPError as exc:
            last = f'HTTP {exc.code}'
            if exc.code == 429:
                wait = int(exc.headers.get('Retry-After') or 10)
                print(f'  429; waiting {wait}s')
                time.sleep(wait)
                continue
            if exc.code in (500, 502, 503, 504):
                time.sleep(min(30, 2 ** attempt))
                continue
            break
        except Exception as exc:
            last = str(exc)
            time.sleep(min(30, 2 ** attempt))
    return None, last


def load_known():
    known = {}
    if not DETAILS.exists():
        return known
    for path in DETAILS.glob('*.json'):
        try:
            doc = json.load(open(path, encoding='utf-8'))
            p = doc['data']['parsed_data']
            known[int(p['template_id'])] = p.get('display_name') or path.stem
        except Exception:
            continue
    return known


def collect_ids(obj, out):
    if isinstance(obj, dict):
        item_type = obj.get('item_type') or obj.get('itemType')
        tid = obj.get('template_id') or obj.get('templateId') or obj.get('item_template_id')
        if tid is not None and (item_type in MOB_TYPES or not item_type):
            try:
                out.add(int(tid))
            except (TypeError, ValueError):
                pass
        for value in obj.values():
            collect_ids(value, out)
    elif isinstance(obj, list):
        for value in obj:
            collect_ids(value, out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=str(OUT))
    parser.add_argument('--rpm', type=float, default=55.0)
    parser.add_argument('--timeout', type=float, default=30.0)
    parser.add_argument('--limit', type=int, default=0, help='limit mobs (testing)')
    parser.add_argument('--mob-ids', default='', help='comma-separated mob template IDs for a targeted test')
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--extract-only', action='store_true')
    parser.add_argument('--api-key', default=os.environ.get('W404_API_KEY', ''))
    parser.add_argument('--auth-header', default='Authorization')
    parser.add_argument('--auth-prefix', default='Bearer ')
    args = parser.parse_args()

    out_dir = Path(args.out)
    raw_dir = out_dir / 'raw'
    raw_dir.mkdir(parents=True, exist_ok=True)
    headers = {
        'Accept': 'application/json',
        'User-Agent': 'W101-Planner/1.0 (personal data capture)',
    }
    if args.api_key:
        headers[args.auth_header] = args.auth_prefix + args.api_key
    limiter = Limiter(args.rpm)

    mobs_path = out_dir / 'mobs.json'
    mobs = []
    if mobs_path.exists():
        mobs = json.load(open(mobs_path, encoding='utf-8'))
    if args.mob_ids:
        wanted = [int(x.strip()) for x in args.mob_ids.split(',') if x.strip()]
        known_mobs = {int(m['template_id']): m for m in mobs}
        mobs = [known_mobs.get(mid, {'template_id': mid, 'name': ''}) for mid in wanted]
    if not mobs and not args.extract_only:
        page = 1
        while True:
            url = f'{API}/mobs?page={page}&per_page=480'
            doc, error = fetch(url, headers, args.timeout, limiter)
            if doc is None:
                raise SystemExit(f'mob list failed on page {page}: {error}')
            data = doc['data']
            for item in data.get('items', []):
                mobs.append({
                    'template_id': item.get('templateId'),
                    'name': item.get('displayName'),
                })
            print(f'mob list page {page}/{data["pagination"].get("total_pages")}: {len(mobs)}')
            if not data['pagination'].get('has_next'):
                break
            page += 1
        mobs_path.write_text(json.dumps(mobs, indent=1, ensure_ascii=False), encoding='utf-8')
        print(f'wrote {mobs_path}')

    if args.limit:
        mobs = mobs[:args.limit]
    print(f'mobs to process: {len(mobs)}')

    errors = []
    if not args.extract_only:
        for index, mob in enumerate(mobs, 1):
            mid = int(mob['template_id'])
            target = raw_dir / f'{mid}.json'
            if target.exists() and target.stat().st_size > 0 and not args.force:
                continue
            url = f'{API}/mobs/{mid}/drops'
            doc, error = fetch(url, headers, args.timeout, limiter)
            if doc is None:
                errors.append({'mob_id': mid, 'error': error})
                print(f'[{index}/{len(mobs)}] {mid} FAILED {error}')
                continue
            target.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
            if index % 25 == 0 or index == len(mobs):
                print(f'[{index}/{len(mobs)}] saved {mid}')

    known = load_known()
    print(f'known gear/jewel IDs: {len(known)}')
    by_item = {}
    mob_records = []
    for path in sorted(raw_dir.glob('*.json'), key=lambda p: int(p.stem) if p.stem.isdigit() else 0):
        try:
            doc = json.load(open(path, encoding='utf-8'))
            mid = int(path.stem)
            mob_name = next((m['name'] for m in mobs if int(m['template_id']) == mid), '')
            candidates = set()
            collect_ids(doc.get('data') or {}, candidates)
            matched = sorted(candidates & set(known))
            mob_records.append({'mob_id': mid, 'mob_name': mob_name, 'item_ids': matched})
            for iid in matched:
                by_item.setdefault(iid, {'item_id': iid, 'name': known[iid], 'mobs': []})
                by_item[iid]['mobs'].append({'mob_id': mid, 'name': mob_name})
        except Exception as exc:
            errors.append({'file': str(path), 'error': str(exc)})

    with open(out_dir / 'mob_drops.jsonl', 'w', encoding='utf-8') as f:
        for record in mob_records:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
    sources = sorted(by_item.values(), key=lambda r: r['item_id'])
    with open(out_dir / 'item_sources.jsonl', 'w', encoding='utf-8') as f:
        for record in sources:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
    with open(out_dir / 'item_sources.csv', 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['item_id', 'name', 'mobs'])
        for record in sources:
            writer.writerow([
                record['item_id'], record['name'],
                '; '.join(f"{m['name']} ({m['mob_id']})" for m in record['mobs']),
            ])
    if errors:
        with open(out_dir / 'errors.jsonl', 'w', encoding='utf-8') as f:
            for error in errors:
                f.write(json.dumps(error, ensure_ascii=False) + '\n')
    print(f'item -> mobs: {len(sources)}')
    print(f'wrote {out_dir / "item_sources.csv"}')


if __name__ == '__main__':
    main()
