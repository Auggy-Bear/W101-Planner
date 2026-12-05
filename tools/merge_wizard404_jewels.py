#!/usr/bin/env python3
"""Merge the captured Wizard404 jewels/pins into the planner catalogues.

Reads:
    data/raw/Wizard404 Site/Jewels/pg*.json
    data/raw/Wizard404 Details/details.jsonl
    data/processed/gems.json
    data/processed/pins.json

Writes compatible gems.json / pins.json. Existing wiki entries are kept when
W404 has no equivalent; W404 values/sources update matching entries.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
CAPTURE = BASE / 'data' / 'raw' / 'Wizard404 Site' / 'Jewels'
DETAILS = BASE / 'data' / 'raw' / 'Wizard404 Details' / 'details.jsonl'
MOBS = BASE / 'data' / 'raw' / 'Wizard404 Mob Drops' / 'item_sources.jsonl'
PROCESSED = BASE / 'data' / 'processed'
MOB_IDS = set()

SOURCES = ['Card Pack', 'Creature Drop', 'Crafted', 'Vendor', 'Quest', 'Fishing',
           'Gift Card', 'Locked Chest', 'Promo Code', 'Unknown', 'Raid']
SRC_BIT = {
    'included_in': 1 << 0,
    'crafted_by': 1 << 2,
    'sold_by': 1 << 3,
    'rewarded_by': 1 << 4,
}
SCHOOLS = ('Fire', 'Ice', 'Storm', 'Myth', 'Life', 'Death', 'Balance')
TEST_NAME = re.compile(r'(^|[_\-\s])(stats|polymorph|qa|test|debug)([_\-\s]|$)', re.I)
PCT = {'f': True, 'c': True, 'p': True, 'a': True, 'pc': True, 'fr': True,
       'd': True, 'r': False, 'b': False, 'hp': False, 'mn': False,
       'en': False, 'pp': False, 'sp': False, 'am': False, 'ho': False,
       'hi': False, 'st': False}
LABEL = {'hp': 'Health', 'mn': 'Mana', 'en': 'Energy', 'd': 'Damage',
         'r': 'Resist', 'c': 'Critical', 'b': 'Block', 'p': 'Armor Piercing',
         'a': 'Accuracy', 'f': 'Flat Damage', 'fr': 'Flat Resist',
         'pc': 'Pip Conversion', 'pp': 'Power Pip', 'sp': 'Shadow Pip',
         'am': 'Archmastery', 'ho': 'Outgoing Healing', 'hi': 'Incoming Healing',
         'st': 'Stun Resist'}
SHAPES = {'circlejewel': 'Circle', 'squarejewel': 'Square',
          'trianglejewel': 'Triangle', 'tearjewel': 'Tear'}
PIN_SHAPES = {'pinsquarepip': 'Power', 'pinsquaresword': 'Sword',
              'pinsquareshield': 'Shield'}


def src_info(detail):
    mask = 0
    labels = []
    for kind in (detail or {}).get('source_kinds') or []:
        bit = SRC_BIT.get(kind)
        if bit:
            mask |= bit
    if not mask:
        mask = 1 << 9
    for i, label in enumerate(SOURCES):
        if mask & (1 << i):
            labels.append(label)
    return mask, labels


def stat_key(api_key):
    if api_key == 'CanonicalMaxHealth': return 'hp', 'Any'
    if api_key == 'CanonicalMaxMana': return 'mn', 'Any'
    if api_key == 'CanonicalMaxEnergy': return 'en', 'Any'
    if api_key == 'CanonicalPowerPip': return 'pp', 'Any'
    if api_key == 'CanonicalShadowPipRating': return 'sp', 'Any'
    if api_key == 'CanonicalAllArchmastery': return 'am', 'Any'
    if api_key == 'CanonicalStunResistance': return 'st', 'Any'
    if api_key == 'CanonicalIncHealing': return 'hi', 'Any'
    if api_key == 'CanonicalOutHealing': return 'ho', 'Any'
    if api_key == 'CanonicalAllAccuracy': return 'a', 'Any'
    if api_key == 'CanonicalAllBlock': return 'b', 'Any'
    if api_key == 'CanonicalAllCriticalHit': return 'c', 'Any'
    if api_key == 'CanonicalAllArmorPiercing': return 'p', 'Any'
    if api_key == 'CanonicalAllReduceDamage': return 'r', 'Any'
    if api_key == 'CanonicalAllDamage': return 'd', 'Any'
    m = re.match(r'Canonical(Fire|Ice|Storm|Myth|Life|Death|Balance)(.+)$', api_key)
    if m:
        school, rest = m.groups()
        rest_map = {'Damage': 'd', 'ReduceDamage': 'r', 'CriticalHit': 'c',
                    'Block': 'b', 'ArmorPiercing': 'p', 'Accuracy': 'a',
                    'FlatDamage': 'f', 'FlatReduceDamage': 'fr',
                    'PipConversion': 'pc'}
        stat = rest_map.get(rest)
        if stat:
            return stat, school
    return None, None


def jewel_type(item):
    for d in item.get('detail_items') or []:
        k = d.get('detail_key', '')
        if k.startswith('jewel_type:'):
            return k.split(':', 1)[1]
    return None


def strip_shape(name):
    return re.sub(r'\s*\((Square|Tear|Circle|Triangle)\)$', '', name).strip()


def load_details():
    out = {}
    if not DETAILS.exists():
        return out
    for line in open(DETAILS, encoding='utf-8'):
        try:
            r = json.loads(line)
            out[int(r['template_id'])] = r
        except Exception:
            pass
    return out


def load_mob_ids(path):
    out = set()
    if not Path(path).exists():
        return out
    for line in open(path, encoding='utf-8'):
        try:
            out.add(int(json.loads(line)['item_id']))
        except Exception:
            pass
    return out


def load_captured():
    out = []
    for path in sorted(CAPTURE.glob('pg*.json'), key=lambda p: int(re.search(r'\d+', p.name).group())):
        out += json.load(open(path, encoding='utf-8'))['data']['items']
    return out


def gem_record(item, detail):
    shape = SHAPES.get(jewel_type(item))
    stats = item.get('gear_search_stats') or {}
    if not shape or not stats:
        return None
    api_key, value = next(iter(stats.items()), (None, None))
    stat, school = stat_key(api_key)
    if not stat or value is None:
        return None
    mask, labels = src_info(detail)
    if int(item['templateId']) in MOB_IDS:
        mask |= 1 << 1
        if 'Creature Drop' not in labels:
            labels = ['Creature Drop'] + labels
        labels = [x for x in labels if x != 'Unknown']
    return {
        'name': item['displayName'],
        'shape': shape,
        'school': 'Any' if (school or item.get('school')) in ('All', 'Any') else (school or item.get('school')),
        'level': int(item['level']) if item.get('level') is not None else None,
        'effect': LABEL[stat],
        'stat': stat,
        'value': float(value),
        'pct': PCT.get(stat, False),
        'src': mask,
        'sources': labels,
        'na': any(d.get('detail_key') == 'badge:flag_noauction' for d in item.get('detail_items') or []),
    }


def pin_requirement(detail):
    req = (detail or {}).get('equip_requirements') or {}
    for row in req.get('requirements') or []:
        if row.get('class') == 'ReqSchoolOfFocus':
            school = row.get('magic_school') or 'Any'
            return ('exclude' if row.get('apply_not') else 'only'), school
    return 'any', 'Any'


def pin_parts(name, level, target, equip):
    m = re.match(r'^(.*) \((\d+)(?:,\s*([^)]+))?\)$', name)
    if m:
        return m.group(1).strip(), int(m.group(2)), m.group(3) or equip, target
    return name, level, equip, target


def pin_target(base, api_school):
    first = base.split(' ', 1)[0]
    return first if first in SCHOOLS else (api_school if api_school not in ('All', 'Any') else 'Any')


def pin_record(item, detail):
    shape = PIN_SHAPES.get(jewel_type(item))
    stats = item.get('gear_search_stats') or {}
    if not shape or not stats:
        return None
    base = re.sub(r'\s*\(\d+\)$', '', item['displayName']).strip()
    equip = item.get('school') or ''
    target = pin_target(base, equip)
    req_mode, req_school = pin_requirement(detail)
    level = int(item['level']) if item.get('level') is not None else None
    name = item['displayName']
    if req_mode == 'only' and equip and equip not in ('All', 'Any') and equip != target:
        name = f'{base} ({level}, {equip})'
    effects = []
    for api_key, value in stats.items():
        stat, school = stat_key(api_key)
        if not stat:
            continue
        effects.append({
            'stat': stat,
            'school': 'Any' if school == 'Any' else school,
            'value': float(value),
            'pct': PCT.get(stat, False),
        })
    if not effects:
        return None
    mask, labels = src_info(detail)
    if int(item['templateId']) in MOB_IDS:
        mask |= 1 << 1
        if 'Creature Drop' not in labels:
            labels = ['Creature Drop'] + labels
        labels = [x for x in labels if x != 'Unknown']
    return {
        'name': name,
        'level': level,
        'school': target,
        'owner': equip or 'Any',
        'req_mode': req_mode,
        'req_school': req_school,
        'shape': shape,
        'effect': LABEL[effects[0]['stat']],
        'effects': effects,
        'src': mask,
        'sources': labels,
        'no_auction': any(d.get('detail_key') == 'badge:flag_noauction' for d in item.get('detail_items') or []),
        'categories': [],
        'stats': {},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--gems', default=str(PROCESSED / 'gems.json'))
    parser.add_argument('--pins', default=str(PROCESSED / 'pins.json'))
    parser.add_argument('--fresh', action='store_true', help='ignore existing wiki catalogues')
    parser.add_argument('--mobs', default=str(MOBS), help='W404 mob item-source JSONL')
    args = parser.parse_args()

    global MOB_IDS
    MOB_IDS = load_mob_ids(args.mobs)
    details = load_details()
    items = load_captured()
    gems = [] if args.fresh else json.load(open(args.gems, encoding='utf-8'))
    pins = [] if args.fresh else json.load(open(args.pins, encoding='utf-8'))

    gem_by = {(strip_shape(g['name']), g['shape'], g['school'], g.get('level')): g for g in gems}
    pin_by = {}
    for p in pins:
        base, level, equip, target = pin_parts(p['name'], p.get('level'), p.get('school'), p.get('school'))
        p.setdefault('owner', equip or p.get('school'))
        pin_by[(base, level, equip)] = p

    gem_added = gem_updated = gem_skipped = 0
    pin_added = pin_updated = pin_skipped = 0
    for item in items:
        if TEST_NAME.search(item.get('displayName') or ''):
            continue
        detail = details.get(int(item['templateId']))
        jt = jewel_type(item)
        if jt in PIN_SHAPES:
            rec = pin_record(item, detail)
            if not rec:
                pin_skipped += 1; continue
            base, level, equip, target = pin_parts(rec['name'], rec['level'], rec['school'], rec['school'])
            key = (base, level, equip)
            if key in pin_by:
                old = pin_by[key]
                if rec['src'] == (1 << 9) and old.get('src') not in (None, 1 << 9):
                    rec['src'] = old['src']
                    rec['sources'] = old.get('sources', [])
                old.update({k: rec[k] for k in ('effect', 'effects', 'src', 'sources', 'no_auction', 'owner', 'req_mode', 'req_school')})
                pin_updated += 1
            else:
                pins.append(rec); pin_by[key] = rec; pin_added += 1
        elif jt in SHAPES:
            rec = gem_record(item, detail)
            if not rec:
                gem_skipped += 1; continue
            key = (strip_shape(rec['name']), rec['shape'], rec['school'], rec['level'])
            if key in gem_by:
                old = gem_by[key]
                if rec['src'] == (1 << 9) and old.get('src') not in (None, 1 << 9):
                    rec['src'] = old['src']
                    rec['sources'] = old.get('sources', [])
                old.update({k: rec[k] for k in ('effect', 'stat', 'value', 'pct', 'src', 'sources', 'na')})
                gem_updated += 1
            else:
                gems.append(rec); gem_by[key] = rec; gem_added += 1
        else:
            gem_skipped += 1

    gems.sort(key=lambda g: (g['shape'], str(g['school']), g.get('level') or 0, g['name']))
    pins.sort(key=lambda p: (p['shape'], str(p['school']), p.get('level') or 0, p['name']))
    json.dump(gems, open(args.gems, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    json.dump(pins, open(args.pins, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'gems: {len(gems)} (added {gem_added}, updated {gem_updated}, skipped {gem_skipped})')
    print(f'pins: {len(pins)} (added {pin_added}, updated {pin_updated}, skipped {pin_skipped})')
    print('sample health gems:', [(g['name'], g['value']) for g in gems if g['stat'] == 'hp'][-5:])


if __name__ == '__main__':
    main()
