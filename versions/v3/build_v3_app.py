#!/usr/bin/env python3
"""Build the Wizard404-only v3 planner.

Items come from the captured Wizard404 gear lists, enriched with item details
(sockets, sets, badges, acquisition), and with creature-drop sources from the
completed mob-drop reverse index. No Wizard101 wiki item rows are read.

Base stat tables are the one retained local reference because Wizard404 does not
publish level base stats in the captured endpoints.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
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


def acquisition_detail(detail, mobs):
    """Human-readable W404 acquisition detail for the item source tooltip."""
    parts = []
    acq = (detail or {}).get('acquisition') or {}
    for row in acq.get('sold_by') or []:
        name = row.get('shop_title') or row.get('npc_display_name') or 'Vendor'
        who = row.get('npc_display_name') or ''
        price = row.get('cost')
        cur = row.get('currency_label') or ''
        p = name
        if who and who != name:
            p += ' — ' + who
        if price is not None:
            p += f' ({price} {cur})'
        parts.append(p)
    for row in acq.get('crafted_by') or []:
        parts.append('Crafted: ' + (row.get('recipe_display_name') or row.get('recipe_object_name') or 'recipe'))
    for key, label in (('rewarded_by', 'Quest reward'), ('included_in', 'Bundle'), ('dropped_by', 'Drop')):
        for row in acq.get(key) or []:
            n = row.get('display_name') or row.get('name') or row.get('object_name') or ''
            if n:
                parts.append(f'{label}: {n}')
    if mobs:
        names = [m.get('name') for m in mobs if isinstance(m, dict) and m.get('name')]
        if names:
            shown = ', '.join(names[:5])
            more = len(names) - 5
            parts.append('Creature Drop: ' + shown + (f' +{more} more' if more > 0 else ''))
    badges = wizard404.detail_badges(detail)
    if badges:
        parts.append('Requires badge: ' + '; '.join(badges))
    return ' | '.join(parts) if parts else 'Unknown'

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
    ap.add_argument('--out', default=str(Path(__file__).with_name('dist') / 'wizard101_build_v3.html'))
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
    set_members = {}
    placeholder_sets = set()
    for detail in details.values():
        bonus = detail.get('set_bonus')
        if not bonus:
            continue
        sid = bonus.get('template_id') or detail.get('set_id')
        if sid is None:
            continue
        sid = int(sid)
        member_name = (detail.get('name') or '').strip()
        if member_name:
            set_members.setdefault(sid, []).append(member_name)
        set_name = (bonus.get('display_name') or '').strip()
        placeholder = not set_name or set_name.lower() in ('display name', 'none', 'set')
        if placeholder:
            placeholder_sets.add(sid)
        sets[sid] = {
            'name': '' if placeholder else set_name,
            'tiers': [
                {'n': tier.get('num_items_to_equip'),
                 'stats': tier.get('equip_effects', {}).get('stats', {})}
                for tier in (bonus.get('tiers') or [])
            ],
        }

    def common_prefix(values):
        if not values:
            return ''
        prefix = values[0]
        for value in values[1:]:
            i = 0
            while i < min(len(prefix), len(value)) and prefix[i].lower() == value[i].lower():
                i += 1
            prefix = prefix[:i]
        return prefix.strip(' -:,')

    for sid in placeholder_sets:
        names = set_members.get(sid) or []
        base_name = common_prefix(names)
        if len(base_name) < 4 or any(base_name.lower() == name.lower() for name in names):
            base_name = re.sub(r'\s*\((?:\d+\s*-?\s*day|perm(?:anent)?)\)\s*$', '', names[0] if names else '', flags=re.I)
        if not base_name:
            base_name = f'Set {sid}'
        if not base_name.lower().endswith(' set'):
            base_name += ' Set'
        sets[sid]['name'] = base_name

    print(f'wizard404 sets: {len(sets)}')

    items = []
    # Acquisition text repeats across thousands of items; store it once.
    acq_strings = []
    acq_index = {}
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
        acq = acquisition_detail(detail, mobs)
        if acq not in acq_index:
            acq_index[acq] = len(acq_strings)
            acq_strings.append(acq)
        item['acq'] = acq_index[acq]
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

    assets_dir = Path(__file__).with_name('assets')
    char_assets = {'backgrounds': {}, 'schools': {}, 'icons': {}, 'headers': {}}
    for key, filename in [('traits','Background_Inspect_Player_Traits.dds.webp'),
                          ('advanced','Background_Inspect_Player_Traits_2.dds.webp'),
                          ('advanced2','Background_Inspect_Player_Traits_3.dds.webp'),
                          ('misc','Background_Donate_Pet.dds.webp')]:
        path = assets_dir / filename
        if path.exists():
            char_assets['backgrounds'][key] = 'data:image/webp;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')
    for school in ('Fire','Ice','Storm','Myth','Life','Death','Balance'):
        path = assets_dir / f'school_{school.lower()}.webp'
        if path.exists():
            char_assets['schools'][school] = 'data:image/webp;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')
    for key, filename in [('scroll','Art_Scroll03.dds.webp'), ('level','Art_Text03.dds.webp'), ('arrow','arrow.webp')]:
        path = assets_dir / filename
        if path.exists():
            char_assets['headers'][key] = 'data:image/webp;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')
    font_path = assets_dir / 'wizard_fancy.ttf'
    font_uri = ''
    if font_path.exists():
        font_uri = 'data:font/ttf;base64,' + base64.b64encode(font_path.read_bytes()).decode('ascii')
    icons_dir = assets_dir / 'icons'
    if icons_dir.exists():
        for path in icons_dir.glob('*.webp'):
            char_assets['icons'][path.stem] = 'data:image/webp;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')

    pet_names_path = RAW / 'Wizard404 Pets' / 'pet_names.json'
    pet_names = []
    if pet_names_path.exists():
        raw_pet_names = json.load(open(pet_names_path, encoding='utf-8-sig'))
        seen_pet_names = set()
        for pet in raw_pet_names:
            name = pet.get('displayName')
            if not name or name in seen_pet_names:
                continue
            seen_pet_names.add(name)
            pet_names.append({
                'id': pet.get('templateId'),
                'n': name,
                'school': pet.get('school') or '',
                'icon': pet.get('icon_url') or '',
            })
    print(f'pet names: {len(pet_names)}')
    mounts_path = PROCESSED / 'w404_mounts.json'
    mounts = []
    if mounts_path.exists():
        raw_mounts = json.load(open(mounts_path, encoding='utf-8'))
        for mount in raw_mounts.get('mounts') or []:
            mounts.append({
                'id': mount.get('id'),
                'n': mount.get('name'),
                'school': mount.get('school') or '',
                'level': mount.get('level') or 0,
                'icon': mount.get('icon') or '',
                'stats': mount.get('stats') or {},
                'set': mount.get('set') or 0,
            })
    print(f'mounts: {len(mounts)}')
    pets_path = PROCESSED / 'w404_pets.json'
    pets = []
    if pets_path.exists():
        raw_pets = json.load(open(pets_path, encoding='utf-8'))
        pets = raw_pets.get('pets') or []
    print(f'pets: {len(pets)}')
    pet_jewels_path = PROCESSED / 'pet_jewels_w404.json'
    pet_jewels = []
    if pet_jewels_path.exists():
        raw_pet_jewels = json.load(open(pet_jewels_path, encoding='utf-8'))
        pet_jewels = raw_pet_jewels.get('jewels') or []
    print(f'pet jewels: {len(pet_jewels)}')
    pet_talents_path = PROCESSED / 'w404_pet_talents.json'
    pet_talents = []
    if pet_talents_path.exists():
        raw_pet_talents = json.load(open(pet_talents_path, encoding='utf-8'))
        for talent in raw_pet_talents.get('talents') or []:
            pet_talents.append({
                'id': talent.get('template_id'),
                'n': talent.get('name'),
                'r': talent.get('rank'),
                'd': talent.get('description') or '',
                'stats': talent.get('max_stat_list') or [],
                'effects': [e.get('effect_name') for e in (talent.get('effect_list') or []) if e.get('effect_name')],
                'power': (
                    {
                        'power_description': talent['pet_power_info'].get('power_description') or '',
                        'power_display_name': talent['pet_power_info'].get('power_display_name') or '',
                    } if talent.get('pet_power_info') else None
                ),
            })
    print(f'pet talents: {len(pet_talents)}')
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
        'acqStrings': acq_strings,
        'charAssets': char_assets,
        'petTalents': pet_talents,
        'petJewels': pet_jewels,
        'pets': pets,
        'petNames': pet_names,
        'mounts': mounts,
    }
    data['catalogStamp'] = f"{len(data['gems'])}|{len(data['pins'])}|src11"
    blob = json.dumps(data, separators=(',', ':'), ensure_ascii=False).replace('</', '<\\/')
    html = open(args.template, encoding='utf-8').read().replace('/*__DATA__*/', blob).replace('/*__FONT__*/', font_uri)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    open(args.out, 'w', encoding='utf-8').write(html)

    print(f'items   : {len(items)}  gems: {len(data["gems"])}  pins: {len(data["pins"])}')
    print(f'drops   : {sum(1 for x in items if x.get("md"))} items with creature-drop source')
    print(f'wrote   : {args.out}  ({len(html)/1024/1024:.1f} MB) in {time.time()-t0:.1f}s')


if __name__ == '__main__':
    main()
