"""Command line: python3 -m numberpad [--no-backlight] [--no-passthrough] [--debug]"""

import argparse
import logging

from .driver import Driver


def main():
    parser = argparse.ArgumentParser(prog="numberpad", description=__doc__)
    parser.add_argument("--no-backlight", action="store_true",
                        help="don't try to switch the NumberPad light")
    parser.add_argument("--no-passthrough", action="store_true",
                        help="while on, don't replay swipes to a virtual touchpad "
                             "(the cursor then doesn't move while NumberPad is on)")
    parser.add_argument("--debug", action="store_true", help="log every touchpad frame")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO,
                        format="%(levelname)s %(name)s: %(message)s")
    Driver(backlight=not args.no_backlight, passthrough=not args.no_passthrough).run()


if __name__ == "__main__":
    main()
