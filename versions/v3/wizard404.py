from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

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
SCHOOL_MAP = {'All': 'Any', 'Any': 'Any'}

SCHOOLS = ('Fire', 'Ice', 'Storm', 'Myth', 'Life', 'Death', 'Balance')
STAT_MAP = {
    'CanonicalMaxHealth': ['Health'],
    'CanonicalMaxMana': ['Mana'],
    'CanonicalPowerPip': ['PowerPipChance'],
    'CanonicalShadowPipRating': ['ShadowPipRating'],
    'CanonicalAllArchmastery': ['Archmastery'],
    'CanonicalAllDamage': ['GlobalDamage'],
    'CanonicalAllCriticalHit': ['GlobalCritical'],
    'CanonicalAllBlock': ['GlobalCriticalBlock', 'AllCriticalBlock'],
    'CanonicalAllAccuracy': ['GlobalAccuracy'],
    'CanonicalAllArmorPiercing': ['GlobalArmorPiercing', 'ArmorPiercing'],
    'CanonicalAllPipConversion': ['GlobalPipConversion', 'PipConversion'],
    'CanonicalAllReduceDamage': ['GlobalResist'],
    'CanonicalIncHealing': ['IncomingHealBoost'],
    'CanonicalOutHealing': ['OutgoingHealBoost'],
    'CanonicalStunResistance': ['StunResist'],
    'CanonicalMaxEnergy': ['Energy'],
    'CanonicalAllFishingLuck': ['FishingLuck'],
}
for _s in SCHOOLS:
    STAT_MAP[f'Canonical{_s}Damage'] = [f'{_s}Damage']
    STAT_MAP[f'Canonical{_s}CriticalHit'] = [f'{_s}Critical']
    STAT_MAP[f'Canonical{_s}Block'] = [f'{_s}CriticalBlock']
    STAT_MAP[f'Canonical{_s}Accuracy'] = [f'{_s}Accuracy']
    STAT_MAP[f'Canonical{_s}ArmorPiercing'] = [f'{_s}ArmorPiercing']
    STAT_MAP[f'Canonical{_s}ReduceDamage'] = [f'{_s}Resist']
    STAT_MAP[f'Canonical{_s}FlatDamage'] = [f'{_s}FlatDamage']
    STAT_MAP[f'Canonical{_s}FlatReduceDamage'] = [f'{_s}FlatResist']
    STAT_MAP[f'Canonical{_s}PipConversion'] = [f'{_s}PipConversion']

CLEAR_STATS = set()
for _keys in STAT_MAP.values():
    CLEAR_STATS.update(_keys)
CLEAR_STATS.discard('DeckSize')
CLEAR_STATS.discard('MaxCopies')
CLEAR_STATS.discard('Sideboard')

TEST_NAMES = {'Stats Amulet', 'The One Ring'}
TEST_NAME = re.compile(r'(^|[_\-\s])(stats|polymorph|qa|test|debug)([_\-\s]|$)', re.I)
TEST_OBJECT = re.compile(r'(^|[_\- ])(qa|test|debug)([_\- ]|$)|polymorph', re.I)


def normalize_name(name):
    return re.sub(r'\s*\((?:Any Level|Level \d+\+?)\)$', '', str(name)).strip()


def _level_key(level):
    try:
        n = int(level)
    except (TypeError, ValueError):
        n = 0
    return 1 if n <= 0 else n


def _school(school):
    return SCHOOL_MAP.get(school, school or 'Any')


def _is_test_record(name, object_name):
    if name in TEST_NAMES or TEST_NAME.search(str(name)):
        return True
    return bool(TEST_OBJECT.search(str(object_name or '')))


def _name_for(record):
    name = record['name']
    if re.search(r'\((?:Any Level|Level \d+\+?)\)$', name):
        return name
    if record['level'] <= 0:
        return f'{name} (Any Level)'
    return f"{name} (Level {int(record['level'])}+)"


class GearOverlay:
    def __init__(self, root):
        self.records = []
        self.used = set()
        self.filtered = 0
        self.by_key = {}
        root = Path(root)
        if not root.exists():
            return
        for folder, app_type in GEAR_FOLDERS.items():
            folder_path = root / folder
            if not folder_path.exists():
                continue
            files = sorted(folder_path.glob('pg*.json'),
                           key=lambda p: int(re.search(r'\d+', p.name).group()))
            for path in files:
                payload = json.load(open(path, encoding='utf-8'))
                for raw in payload.get('data', {}).get('items', []):
                    name = raw.get('displayName') or ''
                    object_name = raw.get('objectName') or ''
                    if _is_test_record(name, object_name):
                        self.filtered += 1
                        continue
                    record = {
                        'name': name,
                        'object': object_name,
                        'type': app_type,
                        'school': _school(raw.get('school')),
                        'level': int(raw.get('level') or 0),
                        'tid': raw.get('templateId'),
                        'stats': raw.get('gear_search_stats') or {},
                        'flags': {d.get('detail_key') for d in (raw.get('detail_items') or [])},
                        'base_cost': raw.get('base_cost'),
                    }
                    if not name:
                        continue
                    self.records.append(record)
                    key = (record['type'], normalize_name(record['name']), _level_key(record['level']))
                    self.by_key.setdefault(key, []).append(record)

    def __len__(self):
        return len(self.records)

    def take(self, name, app_type, level, school):
        """Find and consume one API record for a wiki row."""
        key = (app_type, normalize_name(name), _level_key(level))
        candidates = self.by_key.get(key, [])
        if not candidates:
            return None
        same_school = [r for r in candidates
                       if r['school'] == _school(school) or r['school'] == 'Any']
        record = (same_school or candidates)[0]
        self.used.add(record['tid'])
        return record

    def unused(self):
        return [r for r in self.records if r['tid'] not in self.used]


def overlay_stats(props, record, app_type):
    stats = record.get('stats') or {}
    if not stats:
        return
    for key in CLEAR_STATS:
        if app_type == 'Deck' and key in ('DeckSize', 'MaxCopies', 'Sideboard'):
            continue
        props.pop(key, None)
    for api_key, value in stats.items():
        for planner_key in STAT_MAP.get(api_key, []):
            props[planner_key] = value


def new_props(record, detail=None):
    props = {
        'ItemName': _name_for(record),
        'ItemType': record['type'],
        'School': record['school'],
        'Level': _level_key(record['level']),
        'Acquisition': detail_acquisition(detail),
        'Retired': False,
        'Sell': True,
        'Trade': 'flag_notrade' not in record['flags'],
        'Auction': 'flag_noauction' not in record['flags'],
        'WorldDropped': [],
        'UsesTemplate': 'ItemInfobox',
        'CircleSockets': 0,
        'SquareSockets': 0,
        'TriangleSockets': 0,
        'TearSockets': 0,
        'PowerPins': 0,
        'SwordPins': 0,
        'ShieldPins': 0,
    }
    if record.get('base_cost'):
        props['VendorSellPrice'] = record['base_cost']
    overlay_stats(props, record, record['type'])
    apply_detail(props, detail, record['type'], preserve_sockets=False)
    return props


def display_name(record):
    return _name_for(record)


# Detail enrichment ---------------------------------------------------------

SOCKET_MAP = {
    'SOCKETTYPE_CIRCLE': 'CircleSockets',
    'SOCKETTYPE_SQUARE': 'SquareSockets',
    'SOCKETTYPE_TRIANGLE': 'TriangleSockets',
    'SOCKETTYPE_TEAR': 'TearSockets',
    'SOCKETTYPE_PINSQUAREPIP': 'PowerPins',
    'SOCKETTYPE_PINSQUARESWORD': 'SwordPins',
    'SOCKETTYPE_PINSQUARESHIELD': 'ShieldPins',
}
ACQ_LABEL = {
    'included_in': 'Card Pack',
    'crafted_by': 'Recipe',
    'sold_by': 'Vendor',
    'rewarded_by': 'Quest',
}


def load_details(path):
    """Load details.jsonl into {template_id: record}."""
    out = {}
    path = Path(path)
    if not path.exists():
        return out
    for line in open(path, encoding='utf-8'):
        try:
            record = json.loads(line)
            out[int(record['template_id'])] = record
        except (ValueError, KeyError, TypeError):
            continue
    return out


def detail_badges(detail):
    if not detail:
        return []
    names = []
    for badge in detail.get('purchase_badges') or []:
        name = badge.get('badge_display_name') or badge.get('badge_name')
        if name and name not in names:
            names.append(name)
    return names


def detail_acquisition(detail):
    if not detail:
        return 'Unknown'
    labels = []
    for kind in detail.get('source_kinds') or []:
        label = ACQ_LABEL.get(kind)
        if label and label not in labels:
            labels.append(label)
    return ', '.join(labels) if labels else 'Unknown'


def apply_detail(props, detail, app_type, preserve_sockets=True):
    """Apply detail stats, sockets and deck config to planner props."""
    if not detail:
        return
    stats = detail.get('stats') or {}
    if stats:
        overlay_stats(props, {'stats': stats}, app_type)

    socket_types = detail.get('socket_types') or []
    if socket_types or not preserve_sockets:
        counts = Counter(socket_types)
        for key in SOCKET_MAP.values():
            props[key] = 0
        for socket_type, count in counts.items():
            key = SOCKET_MAP.get(socket_type)
            if key:
                props[key] = count

    deck = detail.get('deck_info') or {}
    if deck:
        if deck.get('max_spells') is not None:
            props['DeckSize'] = deck['max_spells']
        if deck.get('generic_max_instances') is not None:
            props['MaxCopies'] = deck['generic_max_instances']
        if deck.get('max_treasure_cards') is not None:
            props['Sideboard'] = deck['max_treasure_cards']
