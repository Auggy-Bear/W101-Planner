#!/usr/bin/env python3
"""Validate the generated standalone planner payload."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / 'versions' / 'v2' / 'dist' / 'wizard101_build_v2.html'


def main() -> int:
    if not HTML.exists():
        print(f'missing build: {HTML}')
        return 1
    text = HTML.read_text(encoding='utf-8')
    m = re.search(r'const DATA = ([\s\S]*?);\nconst SCHOOLS', text)
    if not m:
        print('could not locate DATA payload')
        return 1
    data = json.loads(m.group(1).replace('<\\/', '</'))
    sources = data.get('sources') or []
    items = data.get('items') or []
    checks = {
        'items > 50,000': len(items) > 50_000,
        'sources == 11': len(sources) == 11,
        'Gardened absent': 'Gardened' not in sources,
        'gems > 1,900': len(data.get('gems') or []) > 1_900,
        'pins > 1,400': len(data.get('pins') or []) > 1_400,
        'sets == 41': len(data.get('sets') or {}) == 41,
        'creature-drop items > 16,000': sum(1 for x in items if x.get('md')) > 16_000,
        'max level >= 190': (data.get('maxLevel') or 0) >= 190,
    }
    for label, ok in checks.items():
        print(('PASS  ' if ok else 'FAIL  ') + label)
    print(f"items={len(items):,} gems={len(data.get('gems') or []):,} "
          f"pins={len(data.get('pins') or []):,} drops="
          f"{sum(1 for x in items if x.get('md')):,} sources={len(sources)}")
    return 0 if all(checks.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
