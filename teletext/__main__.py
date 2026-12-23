"""Command line entry point: python3 -m teletext [output directory]"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from teletext.build import build_site
from teletext.config import TIMEZONE


def main() -> int:
    parser = argparse.ArgumentParser(prog="teletext", description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("site"))
    arguments = parser.parse_args()

    logging.basicConfig(format="%(levelname)s: %(message)s")
    succeeded = build_site(arguments.output, datetime.now(ZoneInfo(TIMEZONE)))
    print(f"Site written to {arguments.output}")
    return 0 if succeeded else 1


if __name__ == "__main__":
    sys.exit(main())
