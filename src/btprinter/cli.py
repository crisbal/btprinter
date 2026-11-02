"""Command line interface: btprinter {scan,status,feed,text}."""

import argparse
import asyncio
import logging
import sys

from .printer import Config, Printer, PrinterError, scan
from .protocol import DEFAULT_ENERGY, DEFAULT_SPEED
from .render import DEFAULT_FONT_SIZE


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="btprinter")
    parser.add_argument("--address", help="BLE address (default: first X5h-* printer)")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("scan", help="list printers")
    sub.add_parser("status", help="show status and firmware")

    feed = sub.add_parser("feed", help="feed paper")
    feed.add_argument("lines", type=int, nargs="?", default=64)

    text = sub.add_parser("text", help="print text ('-' reads stdin)")
    text.add_argument("text")
    text.add_argument("--energy", type=int, default=DEFAULT_ENERGY)
    text.add_argument("--speed", type=int, default=DEFAULT_SPEED)
    text.add_argument("--size", type=int, default=DEFAULT_FONT_SIZE)
    text.add_argument("--font", help="path to a TrueType font (default: bundled DejaVu)")
    text.add_argument("--bold", action="store_true", help="use the bold font")
    text.add_argument("--mono", action="store_true", help="use the monospace font")
    text.add_argument("--align", choices=["left", "center", "right"], default="left")
    text.add_argument("--feed", type=int, default=80, help="lines to feed after printing")
    return parser


async def run(args: argparse.Namespace) -> None:
    if args.command == "scan":
        for device in await scan():
            print(f"{device.address}  {device.name}")
        return

    config = Config()
    if args.command == "text":
        config = Config(
            energy=args.energy,
            speed=args.speed,
            feed_after=args.feed,
            font_path=args.font,
            font_size=args.size,
            bold=args.bold,
            mono=args.mono,
        )
    async with Printer(args.address, config) as printer:
        if args.command == "status":
            status = await printer.status()
            print(f"firmware:  {await printer.firmware()}")
            print(f"ok:        {status.ok}")
            print(f"flags:     {status.flags:#04x}")
            print(f"raw:       {status.raw.hex(' ')}")
        elif args.command == "feed":
            await printer.feed(args.lines)
        elif args.command == "text":
            text = sys.stdin.read() if args.text == "-" else args.text
            await printer.print_text(text.rstrip("\n"), align=args.align)


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING)
    try:
        asyncio.run(run(args))
    except PrinterError as e:
        sys.exit(f"error: {e}")
