"""Command-line entry point: parse flags, then hand over to the app."""

import argparse
import sys
from collections.abc import Sequence

from tacet import __version__


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tacet", description="A small, quiet space-trading game.")
    p.add_argument("--version", action="version", version=f"tacet {__version__}")
    p.add_argument("--debug", action="store_true", help="fps overlay and debug log")
    p.add_argument("--viewer", action="store_true", help="open the model viewer")
    p.add_argument("--flight", action="store_true", help="fly the test system (until New game)")
    p.add_argument("--bench", action="store_true", help="run the 20 s performance scene")
    p.add_argument("--profile", action="store_true", help="with --bench: write bench.prof")
    p.add_argument("--seed", type=int, default=None, help="galaxy seed for a new game")
    p.add_argument("--data-dir", default=None, help="override the save/settings directory")
    p.add_argument("--strict-pixels", action="store_true", help="force pixel scale S = 1")
    p.add_argument("--balance", metavar="DIR", default=None, help="balance override folder")
    p.add_argument(
        "--write-balance-config",
        action="store_true",
        help="copy the default balance files, commented out, into the override folder",
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    opts = build_parser().parse_args(argv)
    if opts.write_balance_config:
        from tacet.balance import override_dir, write_balance_config
        from tacet.settings import data_dir

        target = override_dir(data_dir(opts.data_dir), opts.balance)
        write_balance_config(target)
        sys.stdout.write(f"{target}\n")
        return 0
    try:
        from tacet import app
    except ImportError:
        sys.stderr.write("tacet: the app window is not implemented yet (ROADMAP M0.5)\n")
        return 1
    return app.run(opts) or 0


if __name__ == "__main__":
    sys.exit(main())
