#!/usr/bin/env python3
"""Build the compact wiki source/world index used by the W404 planner.

The full wiki SQLite database is a large local input. This script extracts only
the fields the planner still needs from it: acquisition source bits and worlds,
keyed by item type + normalized name + level + school.

Run after replacing data/items/:
    python tools/build_wiki_source_index.py
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'versions' / 'v2'))
from db_reader import iter_item_rows  # noqa: E402
import config  # noqa: E402

TYPES = ('Hat', 'Robe', 'Boots', 'Wand', 'Athame', 'Amulet', 'Ring', 'Deck')
SOURCES = ['Card Pack', 'Creature Drop', 'Crafted', 'Vendor', 'Quest', 'Fishing',
           'Gift Card', 'Locked Chest', 'Promo Code', 'Unknown', 'Raid']
TEST_NAME = re.compile(r'(^|[_\-\s])(stats|polymorph|qa|test|debug)([_\-\s]|$)', re.I)


def normalize_name(name):
    return re.sub(r'\s*\((?:Any Level|Level \d+\+?)\)$', '', str(name)).strip()


def level_key(level):
    try:
        n = int(level)
    except (TypeError, ValueError):
        n = 0
    return 1 if n <= 0 else n


def school(value):
    return 'Any' if value in (None, '', 'All', 'Any') else value


def raid_names():
    out = set()
    folder = ROOT / 'data' / 'raw' / 'Raid'
    for path in glob.glob(str(folder / '*.html')):
        text = open(path, encoding='utf-8', errors='replace').read()
        m = re.search(r'<table\b[^>]*class="[^"]*smwtable[^"]*"[^>]*>', text)
        if not m:
            continue
        chunk = text[m.start():text.find('</table>', m.start())]
        for row in re.findall(r'<tr\b.*?</tr>', chunk, re.S):
            cells = re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S)
            if cells:
                name = html.unescape(re.sub(r'<[^>]+>', '', cells[0])).strip()
                if name:
                    out.add(name)
    return out


RAIDS = raid_names()


def source_mask(props, name):
    a = props.get('Acquisition')
    if isinstance(a, list):
        a = ', '.join(str(x) for x in a)
    low = str(a or '').lower()
    mask = 0
    if 'card pack' in low: mask |= 1 << 0
    if 'creature' in low: mask |= 1 << 1
    if 'recipe' in low: mask |= 1 << 2
    if 'vendor' in low: mask |= 1 << 3
    if 'quest' in low: mask |= 1 << 4
    if 'fish chest' in low or config.as_bool(props.get('FishChestDrop')): mask |= 1 << 5
    if 'gift card' in low: mask |= 1 << 6
    if 'locked chest' in low: mask |= 1 << 7
    if 'promotional' in low or 'promo code' in low: mask |= 1 << 8
    if name in RAIDS or 'raid' in low or 'ghastly conspiracy' in str(props.get('WorldDropped') or '').lower():
        mask |= 1 << 10
    if mask == 0:
        mask |= 1 << 9
    return mask


def worlds_of(props):
    out = []
    for key in ('WorldDropped', 'WorldBought', 'WorldRewarded'):
        v = props.get(key)
        vals = v if isinstance(v, list) else ([v] if v else [])
        for x in vals:
            s = str(x)
            if s and s not in out:
                out.append(s)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=str(ROOT / 'data' / 'items'))
    ap.add_argument('--out', default=str(ROOT / 'data' / 'processed' / 'wiki_sources.json'))
    args = ap.parse_args()
    if not Path(args.db).exists():
        raise SystemExit(f'wiki database not found: {args.db}')

    keys = {}
    for name, itype, sch, level, blob in iter_item_rows(args.db):
        if itype not in TYPES or not name or TEST_NAME.search(name):
            continue
        props = json.loads(blob)
        key = (itype, normalize_name(name), level_key(level), school(sch))
        mask = source_mask(props, name)
        worlds = worlds_of(props)
        old = keys.get(key)
        if old:
            old[0] |= mask
            for w in worlds:
                if w not in old[1]:
                    old[1].append(w)
        else:
            keys[key] = [mask, worlds]

    rows = [[k[0], k[1], k[2], k[3], v[0], v[1]] for k, v in sorted(keys.items())]
    out = {
        'generated': __import__('time').strftime('%Y-%m-%d %H:%M'),
        'sources': SOURCES,
        'keys': rows,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(args.out, 'w', encoding='utf-8'), separators=(',', ':'), ensure_ascii=False)
    print(f'wrote {args.out}: {len(rows):,} keys, {Path(args.out).stat().st_size/1e6:.1f} MB')


if __name__ == '__main__':
    main()
