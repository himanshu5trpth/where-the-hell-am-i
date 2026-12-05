#!/usr/bin/env python3
"""Standalone skill launcher for Where the Hell Am I? (`whereami`)."""

from __future__ import annotations

import sys
from pathlib import Path


def _bootstrap_src() -> None:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "src" / "where_the_hell_am_i"
        if candidate.is_dir():
            src_str = str(parent / "src")
            if src_str not in sys.path:
                sys.path.insert(0, src_str)
            return


def main() -> int:
    _bootstrap_src()
    from where_the_hell_am_i.cli import main as cli_main

    return cli_main()


if __name__ == "__main__":
    raise SystemExit(main())
