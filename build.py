#!/usr/bin/env python3
"""Rebuild and verify the standalone Wizard404 planner."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(*args: str) -> None:
    print('>', ' '.join(args))
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


def main() -> int:
    if (ROOT / 'data' / 'items').exists():
        run('tools/build_wiki_source_index.py')
    run('tools/merge_wizard404_jewels.py', '--fresh',
        '--gems', 'data/processed/gems_w404.json',
        '--pins', 'data/processed/pins_w404.json')
    run('versions/v2/build_w404_app.py')
    run('tools/verify_build.py')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
