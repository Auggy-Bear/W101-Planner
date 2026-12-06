#!/usr/bin/env python3
"""Build the W404 pet-jewel (Star socket) catalogue from captured jewels."""
from __future__ import annotations

import glob
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / 'data' / 'raw' / 'Wizard404 Site' / 'Jewels'
OUT = ROOT / 'data' / 'processed' / 'pet_jewels_w404.json'

# Collapse W404's raw talent tokens into usable picker categories.
CATEGORY = {
    'Damage': 'Damage', 'CriticalHit': 'Critical', 'Resist': 'Resist',
    'Accuracy': 'Accuracy', 'ArmorPiercing': 'Armor Piercing',
    'Block': 'Block', 'IncHealing': 'Healing', 'LifeHealing': 'Healing',
    'StunResistance': 'Stun Resist', 'Spell': 'Spell',
}
PET_STAT = {
    'Stat01', 'Stat02', 'Health01', 'Health02', 'Health03', 'Health04',
    'Mana01', 'Mana02', 'Mana03', 'Mana04', 'Energy', 'Pips',
    'Archmastery', 'Conversion', 'Fishing', 'Gold', 'ModAgi',
    'ModAllStats', 'All',
}
UTILITY = {
    'ModMrl', 'ModRate', 'RmvCheer', 'RmvBuff', 'RmvDebuff', 'RmvDuck',
    'RmvJump', 'LaneLock', 'LaneChange', 'StealMrl', 'ModCheer',
    'ModCheerCost01', 'ModCheerCost02', 'ModCheerCost03', 'ModCheerCost04',
    'Teleport01', 'Wisp', 'ObBanana01', 'ObBanana02', 'ObBarrier01',
    'ObBarrier02', 'ObBomb01', 'ObBomb02', 'ObSlick01', 'ObSlick02',
}


def classify(effect: str) -> str:
    if effect in CATEGORY:
        return CATEGORY[effect]
    if effect in PET_STAT or effect.startswith(('Stat', 'Health', 'Mana')):
        return 'Pet Stats'
    if effect in UTILITY or effect.startswith(('Rmv', 'Ob', 'Mod', 'Lane', 'Steal', 'Teleport')):
        return 'Utility'
    if effect in {'BOOST', 'Boost', 'Combat', 'CombatAlly'}:
        return 'Talent'
    return 'Other'


def main() -> None:
    rows = []
    for filename in glob.glob(str(CAPTURE / '*.json')):
        data = json.load(open(filename, encoding='utf-8'))
        for item in data.get('data', {}).get('items') or []:
            if 'PetJewel' not in ' '.join(item.get('adjectives') or []):
                continue
            obj = item.get('objectName') or ''
            parts = obj.split('-')
            effect = parts[3] if len(parts) > 3 else ''
            school = item.get('school') or 'All'
            rows.append({
                'id': item['templateId'],
                'n': item.get('displayName') or obj,
                'level': item.get('level') or 0,
                'school': 'Any' if school == 'All' else school,
                'object': obj,
                'type': classify(effect),
                'effect': effect,
                'icon': item.get('icon_url') or '',
            })
    rows.sort(key=lambda row: (row['type'], row['school'], row['n']))
    OUT.write_text(json.dumps({'count': len(rows), 'jewels': rows}, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f'wrote {OUT} ({len(rows)} pet jewels)')


if __name__ == '__main__':
    main()
