#!/usr/bin/env python3
"""Fetch Wizard404 item detail records, save raw JSON, and extract planner fields.

The list captures under data/raw/Wizard404 Site contain template IDs but not
sockets, sources, badge gates or deck configuration. This script fetches:

    GET /api/v1/items/{templateId}

for every captured gear item, saves the raw response under
data/raw/Wizard404 Details/raw/{templateId}.json, then builds:

    details.jsonl   one extracted record per line
    details.csv     flat summary for Excel/review
    errors.jsonl    failed IDs, if any

Usage:
    python tools/fetch_wizard404_details.py --dry-run
    python tools/fetch_wizard404_details.py --rpm 55
    python tools/fetch_wizard404_details.py --api-key "$env:W404_API_KEY"
    python tools/fetch_wizard404_details.py --extract-only

The detail route is documented at 60 requests/minute. The default is 55/min to
leave headroom. The script is resumable: existing raw files are skipped.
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
DEFAULT_CAPTURE = BASE / 'data' / 'raw' / 'Wizard404 Site'
DEFAULT_OUT = BASE / 'data' / 'raw' / 'Wizard404 Details'

GEAR_FOLDERS = {
    'Hats': 'Hat',
    'Robes': 'Robe',
    'Shoes': 'Boots',
    'Wands': 'Wand',
    'Athames': 'Athame',
    'Amulets': 'Amulet',
    'Rings': 'Ring',
    'Deck': 'Deck',
}
JEWELS_FOLDER = 'Jewels'
SUBTYPE_TO_TYPE = {'hat':'Hat','robe':'Robe','shoes':'Boots','weapon':'Wand','athame':'Athame','amulet':'Amulet','ring':'Ring','deck':'Deck','jewel':'Jewel'}


def collect_ids(capture_root, types, include_jewels):
    """Return ordered, deduplicated (template_id, item_type) pairs."""
    folders = dict(GEAR_FOLDERS)
    if include_jewels:
        folders[JEWELS_FOLDER] = 'Jewel'
    out = []
    seen = set()
    for folder, item_type in folders.items():
        if types and item_type not in types:
            continue
        fdir = capture_root / folder
        if not fdir.exists():
            continue
        files = sorted(fdir.glob('pg*.json'),
                       key=lambda p: int(re.search(r'\d+', p.name).group()))
        for path in files:
            data = json.load(open(path, encoding='utf-8'))
            for item in data.get('data', {}).get('items', []):
                tid = item.get('templateId')
                if tid is None or tid in seen:
                    continue
                seen.add(tid)
                out.append((int(tid), item_type))
    return out


class RateLimiter:
    def __init__(self, rpm):
        self.interval = 60.0 / max(1.0, float(rpm))
        self.next_at = 0.0

    def wait(self):
        now = time.monotonic()
        if now < self.next_at:
            time.sleep(self.next_at - now)
        self.next_at = max(now, self.next_at) + self.interval


def request_json(url, headers, timeout):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        body = response.read()
        return response.status, json.loads(body.decode('utf-8'))


def fetch_one(tid, args, headers, limiter):
    url = f"{args.base_url.rstrip('/')}/{tid}"
    last_error = None
    for attempt in range(args.retries):
        limiter.wait()
        try:
            status, doc = request_json(url, headers, args.timeout)
            if status == 200 and doc.get('success', True):
                return doc, None
            last_error = f'HTTP {status}'
        except urllib.error.HTTPError as exc:
            last_error = f'HTTP {exc.code}'
            retry_after = exc.headers.get('Retry-After') if exc.headers else None
            if exc.code == 429:
                delay = int(retry_after or 10)
                print(f'  429 for {tid}; waiting {delay}s', flush=True)
                time.sleep(delay)
                continue
            if exc.code in (500, 502, 503, 504):
                time.sleep(min(30, 2 ** attempt))
                continue
            break
        except Exception as exc:
            last_error = str(exc)
            time.sleep(min(30, 2 ** attempt))
    return None, last_error


def parse_detail(tid, doc, raw_file):
    data = doc.get('data') or {}
    parsed = data.get('parsed_data') or {}
    acq = parsed.get('acquisition') or {}
    purchase = parsed.get('purchase_requirements') or {}
    equip = parsed.get('equip_requirements') or {}
    sockets = parsed.get('jewel_sockets') or []
    deck = parsed.get('deck_info') or {}

    source_kinds = [k for k, v in acq.items() if v]
    source_names = []
    for value in acq.values():
        if not isinstance(value, list):
            continue
        for entry in value:
            if not isinstance(entry, dict):
                continue
            name = entry.get('display_name') or entry.get('npc_display_name') or entry.get('recipe_display_name')
            if name and name not in source_names:
                source_names.append(name)

    badges = []
    for req in (purchase.get('requirements') or []):
        if req.get('class') == 'ReqHasBadge' or req.get('badge_name'):
            badges.append({
                'badge_name': req.get('badge_name'),
                'badge_display_name': req.get('badge_display_name'),
            })

    equip_classes = [r.get('class') for r in (equip.get('requirements') or [])]
    stats = ((parsed.get('equip_effects') or {}).get('stats')
             or parsed.get('gear_search_stats') or {})

    sub_type = parsed.get('sub_type')
    return {
        'template_id': tid,
        'item_id': data.get('item_id'),
        'name': parsed.get('display_name') or data.get('promoted_display_name'),
        'item_type': parsed.get('item_type') or SUBTYPE_TO_TYPE.get(sub_type, ''),
        'sub_type': sub_type,
        'level': parsed.get('level'),
        'school': parsed.get('school'),
        'rarity': parsed.get('rarity'),
        'retired': parsed.get('retired'),
        'object_name': parsed.get('object_name'),
        'stats': stats,
        'socket_types': [s.get('m_socketType') for s in sockets],
        'sockets': sockets,
        'source_kinds': source_kinds,
        'source_names': source_names,
        'acquisition': acq,
        'purchase_badges': badges,
        'purchase_requirements': purchase,
        'equip_classes': equip_classes,
        'equip_requirements': equip,
        'deck_info': deck,
        'set_id': parsed.get('item_set_bonus_template_id') or None,
        'set_bonus': parsed.get('item_set_bonus'),
        'raw_file': str(raw_file),
    }


def write_outputs(out_dir, records):
    jsonl_path = out_dir / 'details.jsonl'
    with open(jsonl_path, 'w', encoding='utf-8') as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')

    csv_path = out_dir / 'details.csv'
    with open(csv_path, 'w', newline='', encoding='utf-8-sig') as f:
        columns = ['template_id', 'name', 'item_type', 'sub_type', 'level', 'school',
                   'rarity', 'retired', 'object_name', 'socket_types',
                   'source_kinds', 'source_names', 'purchase_badges', 'stats',
                   'deck_info', 'raw_file']
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for record in records:
            writer.writerow({
                'template_id': record['template_id'],
                'name': record['name'],
                'item_type': record['item_type'],
                'sub_type': record['sub_type'],
                'level': record['level'],
                'school': record['school'],
                'rarity': record['rarity'],
                'retired': record['retired'],
                'object_name': record['object_name'],
                'socket_types': '; '.join(filter(None, record['socket_types'])),
                'source_kinds': '; '.join(record['source_kinds']),
                'source_names': '; '.join(record['source_names']),
                'purchase_badges': '; '.join(
                    b.get('badge_display_name') or b.get('badge_name') or '?'
                    for b in record['purchase_badges']),
                'stats': json.dumps(record['stats'], ensure_ascii=False),
                'deck_info': json.dumps(record['deck_info'], ensure_ascii=False),
                'raw_file': record['raw_file'],
            })
    print(f'wrote {jsonl_path}')
    print(f'wrote {csv_path}')


def main():
    parser = argparse.ArgumentParser(description='Fetch and extract Wizard404 item details.')
    parser.add_argument('--capture', default=str(DEFAULT_CAPTURE))
    parser.add_argument('--out', default=str(DEFAULT_OUT))
    parser.add_argument('--base-url', default='https://wizard404.com/api/v1/items')
    parser.add_argument('--rpm', type=float, default=55.0,
                        help='requests per minute (detail endpoint is 60/min)')
    parser.add_argument('--timeout', type=float, default=30.0)
    parser.add_argument('--retries', type=int, default=3)
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--types', default='',
                        help='comma-separated item types, e.g. Hat,Robe,Deck')
    parser.add_argument('--include-jewels', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--extract-only', action='store_true')
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--api-key', default=os.environ.get('W404_API_KEY', ''))
    parser.add_argument('--auth-header', default='Authorization')
    parser.add_argument('--auth-prefix', default='Bearer ')
    args = parser.parse_args()

    capture = Path(args.capture)
    out_dir = Path(args.out)
    raw_dir = out_dir / 'raw'
    if not capture.exists():
        parser.error(f'capture folder not found: {capture}')
    raw_dir.mkdir(parents=True, exist_ok=True)

    types = {x.strip() for x in args.types.split(',') if x.strip()}
    pairs = collect_ids(capture, types, args.include_jewels)
    if args.limit:
        pairs = pairs[:args.limit]
    print(f'items to process: {len(pairs)}', flush=True)

    headers = {
        'Accept': 'application/json',
        'User-Agent': 'W101-Planner/1.0 (personal data capture)',
    }
    if args.api_key:
        headers[args.auth_header] = args.auth_prefix + args.api_key

    errors = []
    if not args.extract_only:
        if args.dry_run:
            for tid, item_type in pairs[:10]:
                print(f'  {tid}  {item_type}')
            print('dry run: no requests made')
            return
        else:
            limiter = RateLimiter(args.rpm)
            ok = 0
            skipped = 0
            for index, (tid, item_type) in enumerate(pairs, 1):
                raw_file = raw_dir / f'{tid}.json'
                if raw_file.exists() and raw_file.stat().st_size > 0 and not args.force:
                    skipped += 1
                    continue
                doc, error = fetch_one(tid, args, headers, limiter)
                if doc is None:
                    errors.append({'template_id': tid, 'item_type': item_type, 'error': error})
                    print(f'  [{index}/{len(pairs)}] {tid} FAILED: {error}', flush=True)
                    continue
                raw_file.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
                ok += 1
                if index % 25 == 0 or index == len(pairs):
                    print(f'  [{index}/{len(pairs)}] fetched={ok} skipped={skipped} failed={len(errors)}', flush=True)

    # Extract every raw file, including files from previous runs.
    records = []
    for path in sorted(raw_dir.glob('*.json'), key=lambda p: int(p.stem) if p.stem.isdigit() else 0):
        try:
            doc = json.load(open(path, encoding='utf-8'))
            tid = int(path.stem)
            records.append(parse_detail(tid, doc, path))
        except Exception as exc:
            errors.append({'template_id': path.stem, 'error': f'extract: {exc}'})
    records.sort(key=lambda r: r['template_id'])

    write_outputs(out_dir, records)
    if errors:
        with open(out_dir / 'errors.jsonl', 'w', encoding='utf-8') as f:
            for error in errors:
                f.write(json.dumps(error, ensure_ascii=False) + '\n')
        print(f'errors: {len(errors)} -> {out_dir / "errors.jsonl"}')
    print(f'extracted {len(records)} records')


if __name__ == '__main__':
    main()
