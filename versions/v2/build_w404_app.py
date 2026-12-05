#!/usr/bin/env python3
"""Build a Wizard404-only planner.

Items come from the captured Wizard404 gear lists, enriched with item details
(sockets, sets, badges, acquisition), and with creature-drop sources from the
completed mob-drop reverse index. No Wizard101 wiki item rows are read.

Base stat tables are the one retained local reference because Wizard404 does not
publish level base stats in the captured endpoints.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from planner_core import payload, drop_phantom_bases, TYPES, SOURCES
import config
import wizard404

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data' / 'raw'
PROCESSED = ROOT / 'data' / 'processed'

SRC_BITS = {
    'included_in': 1 << 0,
    'crafted_by': 1 << 2,
    'sold_by': 1 << 3,
    'rewarded_by': 1 << 4,
}


def source_info(detail, mobs):
    mask = 0
    for kind in (detail or {}).get('source_kinds') or []:
        mask |= SRC_BITS.get(kind, 0)
    if mobs:
        mask |= 1 << 1
    if not mask:
        mask = 1 << 9
    labels = [SOURCES[i] for i in range(len(SOURCES)) if mask & (1 << i)]
    return mask, labels


def acquisition(detail, mobs):
    labels = []
    for kind in (detail or {}).get('source_kinds') or []:
        label = wizard404.ACQ_LABEL.get(kind)
        if label and label not in labels:
            labels.append(label)
    if mobs:
        labels.append('Creature Drop')
    return ', '.join(labels) if labels else 'Unknown'


def load_wiki_sources(path):
    if not Path(path).exists():
        return {}
    data = json.load(open(path, encoding='utf-8'))
    out = {}
    for row in data.get('keys') or []:
        # type, normalized name, level, school, source mask, worlds
        out[(row[0], row[1], row[2], row[3])] = {'mask': row[4], 'worlds': row[5]}
    return out


def load_mobs(path):
    out = {}
    if not path.exists():
        return out
    for line in open(path, encoding='utf-8'):
        try:
            row = json.loads(line)
            out[int(row['item_id'])] = row.get('mobs') or []
        except Exception:
            pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--w404', default=str(RAW / 'Wizard404 Site'))
    ap.add_argument('--details', default=str(RAW / 'Wizard404 Details' / 'details.jsonl'))
    ap.add_argument('--mobs', default=str(RAW / 'Wizard404 Mob Drops' / 'item_sources.jsonl'))
    ap.add_argument('--gems', default=str(PROCESSED / 'gems_w404.json'))
    ap.add_argument('--pins', default=str(PROCESSED / 'pins_w404.json'))
    ap.add_argument('--base', default=str(PROCESSED / 'base_stats.json'))
    ap.add_argument('--wiki-sources', default=str(PROCESSED / 'wiki_sources.json'),
                    help='Compact wiki source/world index')
    ap.add_argument('--template', default=str(Path(__file__).with_name('app_template.html')))
    ap.add_argument('--out', default=str(Path(__file__).with_name('dist') / 'wizard101_build_v2.html'))
    args = ap.parse_args()

    t0 = time.time()
    overlay = wizard404.GearOverlay(args.w404)
    details = wizard404.load_details(args.details)
    mobs_by_tid = load_mobs(Path(args.mobs))
    wiki_sources = load_wiki_sources(args.wiki_sources)
    print(f'wiki source overlay keys: {len(wiki_sources)}')
    print(f'wizard404 records: {len(overlay)} (filtered test: {overlay.filtered})')
    print(f'wizard404 details: {len(details)}')
    print(f'mob-drop items: {len(mobs_by_tid)}')

    sets = {}
    for detail in details.values():
        bonus = detail.get('set_bonus')
        if not bonus:
            continue
        sid = bonus.get('template_id') or detail.get('set_id')
        if sid is None:
            continue
        sets[int(sid)] = {
            'name': bonus.get('display_name'),
            'tiers': [
                {'n': tier.get('num_items_to_equip'),
                 'stats': tier.get('equip_effects', {}).get('stats', {})}
                for tier in (bonus.get('tiers') or [])
            ],
        }
    print(f'wizard404 sets: {len(sets)}')

    items = []
    seen_name = set()
    dropped = 0
    for record in overlay.records:
        tid = int(record['tid'])
        detail = details.get(tid)
        name = wizard404.display_name(record)
        # The API can have multiple records with the same display key; keep one.
        name_key = (record['type'], name, record['school'], wizard404._level_key(record['level']))
        if name_key in seen_name:
            dropped += 1
            continue
        seen_name.add(name_key)

        props = wizard404.new_props(record, detail)
        if detail:
            props['Retired'] = bool(detail.get('retired'))
            props['Acquisition'] = acquisition(detail, mobs_by_tid.get(tid))
        mobs = mobs_by_tid.get(tid) or []
        mask, labels = source_info(detail, mobs)
        wiki = wiki_sources.get((record['type'], wizard404.normalize_name(record['name']),
                                 wizard404._level_key(record['level']), record['school']))
        worlds = []
        if wiki:
            mask = (mask & ~(1 << 9)) | (wiki['mask'] & ~(1 << 9))
            if not mask:
                mask = 1 << 9
            worlds = wiki['worlds']
        badges = wizard404.detail_badges(detail)
        item = payload(
            name, record['type'], record['school'],
            wizard404._level_key(record['level']), props, tid, badges,
            detail.get('set_id') if detail else None,
            'badge:pvp' in record.get('flags', set()),
        )
        item['src'] = mask
        item['md'] = len(mobs)
        item['w'] = worlds
        item['tr'] = 1 if 'flag_notrade' not in record.get('flags', set()) else 0
        item['au'] = 1 if 'flag_noauction' not in record.get('flags', set()) else 0
        items.append(item)

    items, phantoms = drop_phantom_bases(items)
    print(f'phantoms: {phantoms} base-name duplicates removed (raw duplicates {dropped})')

    max_level = max((it['l'] for it in items), default=1)
    base_data = {}
    if os.path.exists(args.base):
        base_data = config.extend_base(json.load(open(args.base, encoding='utf-8')), max_level)
    print(f'max level: {max_level}  base levels extended to {max_level}')

    data = {
        'generated': time.strftime('%Y-%m-%d %H:%M'),
        'schools': list(('Fire', 'Ice', 'Storm', 'Myth', 'Life', 'Death', 'Balance', 'Shadow')),
        'types': list(TYPES),
        'weights': config.DEFAULT_WEIGHTS,
        'sources': SOURCES,
        'worlds': sorted({w for it in items for w in it['w']}),
        'base': base_data,
        'maxLevel': max_level,
        'w404': {'records': len(overlay), 'items': len(items),
                 'details': len(details), 'sets': len(sets),
                 'mob_items': len(mobs_by_tid)},
        'sets': sets,
        'gems': json.load(open(args.gems, encoding='utf-8')),
        'pins': json.load(open(args.pins, encoding='utf-8')),
        'items': items,
    }
    data['catalogStamp'] = f"{len(data['gems'])}|{len(data['pins'])}|src11"
    blob = json.dumps(data, separators=(',', ':'), ensure_ascii=False).replace('</', '<\\/')
    html = open(args.template, encoding='utf-8').read().replace('/*__DATA__*/', blob)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    open(args.out, 'w', encoding='utf-8').write(html)

    print(f'items   : {len(items)}  gems: {len(data["gems"])}  pins: {len(data["pins"])}')
    print(f'drops   : {sum(1 for x in items if x.get("md"))} items with creature-drop source')
    print(f'wrote   : {args.out}  ({len(html)/1024/1024:.1f} MB) in {time.time()-t0:.1f}s')


if __name__ == '__main__':
    main()
