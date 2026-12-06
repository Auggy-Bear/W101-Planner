"""Shared item-payload helpers for the Wizard404-only planner."""
from __future__ import annotations

import re

import config

GAME_SCHOOLS = ('Fire', 'Ice', 'Storm', 'Myth', 'Life', 'Death', 'Balance', 'Shadow')
TYPES = ('Hat', 'Robe', 'Boots', 'Wand', 'Athame', 'Amulet', 'Ring', 'Deck')
SOURCES = ['Card Pack', 'Creature Drop', 'Crafted', 'Vendor', 'Quest', 'Fishing',
           'Gift Card', 'Locked Chest', 'Promo Code', 'Unknown', 'Raid']
SEASONAL_KEYWORDS = ('deckathlete', 'yuletide', 'hallow', 'spooky', 'holiday',
                     'birthday', 'festival', 'autumn', 'midsummer', 'festive',
                     'carnival')


def num(props, key):
    return config.num(props.get(key))


def short(x):
    return int(x) if float(x).is_integer() else round(x, 2)


def dsum(*vals):
    seen = set()
    total = 0
    for v in vals:
        if v and v not in seen:
            seen.add(v)
            total += v
    return total


def normalize_family(school_vals, generic, universal, own):
    universal_dup = bool(universal and generic and abs(universal - generic) < 1e-9)
    owners = [k for k, v in school_vals.items() if v and generic and abs(v - generic) < 1e-9]
    if universal_dup:
        owner = None
    elif not generic:
        owner = None
    elif owners:
        owner = own if own in owners else owners[0]
    elif own in GAME_SCHOOLS:
        owner = own
    else:
        owner = None
    univ = 0
    if universal and not universal_dup:
        matches = any(v and abs(v - universal) < 1e-9 for v in school_vals.values())
        if not matches:
            univ = universal
    out = {}
    for k in GAME_SCHOOLS:
        parts = []
        if school_vals.get(k): parts.append(school_vals[k])
        if generic and (owner == k or owner is None): parts.append(generic)
        if univ: parts.append(univ)
        val = dsum(*parts)
        if val: out[k] = val
    return out


SOCKET_KEYS = ('CircleSockets', 'SquareSockets', 'TriangleSockets', 'TearSockets')
PIN_KEYS = ('PowerPins', 'SwordPins', 'ShieldPins')


def socket_shapes(props):
    out = []
    for key in SOCKET_KEYS:
        n = int(num(props, key))
        out += [key[:-7]] * max(0, min(n, 4))
    return out


def pin_shapes(props):
    out = []
    for key in PIN_KEYS:
        n = int(num(props, key))
        out += [key[:-4]] * max(0, min(n, 3))
    return out


def is_seasonal(name):
    low = str(name).lower()
    return 1 if any(k in low for k in SEASONAL_KEYWORDS) else 0


def payload(name, itype, school, level, props, template_id=None, badges=None,
            set_id=None, pvp=False):
    pierce_raw = {k: num(props, f'{k}ArmorPiercing') for k in GAME_SCHOOLS}
    pip_raw = {k: num(props, f'{k}PipConversion') for k in GAME_SCHOOLS}
    pierce = normalize_family(pierce_raw, num(props, 'ArmorPiercing'),
                              num(props, 'GlobalArmorPiercing'), school)
    pip = normalize_family(pip_raw, num(props, 'PipConversion'),
                           num(props, 'GlobalPipConversion'), school)
    pip.pop('Shadow', None)

    sch = {}
    for s in GAME_SCHOOLS:
        vals = [
            num(props, f'{s}Damage'), num(props, f'{s}FlatDamage'),
            num(props, f'{s}Critical'), num(props, f'{s}CriticalBlock'),
            pierce.get(s, 0), num(props, f'{s}Resist'),
            num(props, f'{s}Accuracy'), pip.get(s, 0),
        ]
        if any(vals):
            sch[s] = [short(v) for v in vals]

    return {
        'n': name,
        'tid': template_id or 0,
        't': TYPES.index(itype),
        's': GAME_SCHOOLS.index(school) if school in GAME_SCHOOLS else -1,
        'l': int(level) if level is not None else 0,
        'r': 1 if config.as_bool(props.get('Retired')) else 0,
        'hp': short(num(props, 'Health')),
        'mn': short(num(props, 'Mana')),
        'pp': short(num(props, 'PowerPipChance')),
        'sp': short(num(props, 'ShadowPipRating')),
        'am': short(num(props, 'Archmastery')),
        'ho': short(num(props, 'OutgoingHealBoost')),
        'hi': short(num(props, 'IncomingHealBoost')),
        'st': short(num(props, 'StunResist')),
        'ds': short(num(props, 'DeckSize')),
        'mc': short(num(props, 'MaxCopies')),
        'sb': short(num(props, 'Sideboard')),
        'gd': short(num(props, 'GlobalDamage')),
        'gc': short(num(props, 'GlobalCritical')),
        'gcb': short(num(props, 'GlobalCriticalBlock')),
        'acb': short(num(props, 'AllCriticalBlock')),
        'gpa': 0,
        'pa': 0,
        'gr': short(num(props, 'GlobalResist')),
        'ga': short(num(props, 'GlobalAccuracy')),
        'gpc': 0,
        'pc': 0,
        'sch': sch,
        'so': socket_shapes(props),
        'pi': pin_shapes(props),
        'src': 1 << 9,
        'w': [],
        'tr': 1 if config.as_bool(props.get('Trade')) else 0,
        'au': 1 if config.as_bool(props.get('Auction')) else 0,
        'seas': is_seasonal(name),
        'bd': 1 if badges else 0,
        'bg': '; '.join(badges) if badges else '',
        'sid': set_id or 0,
        'pvp': 1 if (pvp or '(pvp)' in str(name).lower()) else 0,
    }


def stat_sig(it):
    return (it.get('hp'), it.get('mn'), it.get('pp'), it.get('sp'), it.get('am'),
            it.get('ho'), it.get('hi'), it.get('st'), it.get('ds'), it.get('mc'),
            it.get('sb'), tuple(sorted((it.get('sch') or {}).items())))


def drop_phantom_bases(items):
    by = {it['n']: it for it in items}
    drop = set()
    for it in items:
        if re.search(r'\(Level \d+\+?\)$', it['n']):
            continue
        sib = by.get(f"{it['n']} (Level {int(it['l'])}+)")
        if not sib:
            continue
        if (sib['t'] == it['t'] and sib['s'] == it['s'] and sib['l'] == it['l']
                and stat_sig(sib) == stat_sig(it)):
            drop.add(it['n'])
    return [it for it in items if it['n'] not in drop], len(drop)
