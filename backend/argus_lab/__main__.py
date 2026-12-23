"""`python -m argus_lab <command>` from `backend/`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from argus_lab.bundle import BundleError, verify_bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="argus_lab")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify", help="check bundle integrity").add_argument("bundles", nargs="+", type=Path)
    legacy = commands.add_parser("convert-legacy", help="rebuild the bundles of the recorded investigations")
    legacy.add_argument("out", type=Path)
    args = parser.parse_args(argv)

    if args.command == "convert-legacy":
        from argus_lab.convert import convert_all

        for path in convert_all(args.out):
            print(path)
        return 0

    failures = 0
    for path in args.bundles:
        try:
            manifest = verify_bundle(path)
            print(f"ok      {path} ({manifest['origin']}, {len(manifest['files'])} files)")
        except BundleError as error:
            failures += 1
            print(f"FAILED  {path}: {error}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
