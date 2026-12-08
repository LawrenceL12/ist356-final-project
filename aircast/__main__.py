"""__main__.py — ``python -m aircast run`` / ``verify``.

One documented command is the whole interface, which is what makes the
project reproducible for someone who has never seen the code.
"""

from __future__ import annotations

import argparse
import sys

from .errors import AircastError
from .pipeline import run
from .verify import verify


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m aircast",
        description="Build the summer outdoor-conditions dataset and its figures.",
    )
    sub = parser.add_subparsers(dest="command")

    run_parser = sub.add_parser("run", help="run the full pipeline (default)")
    run_parser.add_argument(
        "--refresh", action="store_true",
        help="ignore data/raw and re-acquire every response from the live APIs",
    )
    run_parser.add_argument(
        "--offline", action="store_true",
        help="never touch the network; fail if a raw response is missing",
    )
    sub.add_parser("verify", help="check the committed outputs against run_report.json")

    args = parser.parse_args(argv)
    command = args.command or "run"
    try:
        if command == "run":
            run(refresh=getattr(args, "refresh", False), offline=getattr(args, "offline", False))
        else:
            verify()
    except AircastError as exc:
        print(f"aircast failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
