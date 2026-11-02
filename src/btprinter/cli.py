"""Command line interface: btprinter {scan,status,feed,text,md}."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from .markdown import markdown_blocks
from .printer import Config, Printer, PrinterError, scan
from .protocol import DEFAULT_ENERGY, DEFAULT_SPEED
from .render import DEFAULT_FONT_SIZE, Block, render_image, text_blocks, threshold


def add_print_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--energy", type=int, default=DEFAULT_ENERGY)
    parser.add_argument("--speed", type=int, default=DEFAULT_SPEED)
    parser.add_argument("--size", type=int, default=DEFAULT_FONT_SIZE, help="base font size in dots")
    parser.add_argument("--align", choices=["left", "center", "right"], default="left")
    parser.add_argument("--feed", type=int, default=80, help="lines to feed after printing")
    parser.add_argument("--preview", metavar="PNG", help="save the rendered output to a PNG, do not print")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="btprinter")
    parser.add_argument("--address", help="BLE address (default: first X5h-* printer)")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("scan", help="list printers")
    sub.add_parser("status", help="show status and firmware")

    feed = sub.add_parser("feed", help="feed paper")
    feed.add_argument("lines", type=int, nargs="?", default=64)

    text = sub.add_parser("text", help="print plain text ('-' reads stdin)")
    text.add_argument("text")
    add_print_options(text)
    text.add_argument("--font", help="path to a TrueType font (default: bundled DejaVu)")
    text.add_argument("--bold", action="store_true", help="use the bold font")
    text.add_argument("--mono", action="store_true", help="use the monospace font")

    md = sub.add_parser("md", help="print Markdown ('-' reads stdin)")
    source = md.add_mutually_exclusive_group(required=True)
    source.add_argument("text", nargs="?")
    source.add_argument("--file", type=Path, help="read Markdown from a file")
    add_print_options(md)
    return parser


def read_input(args: argparse.Namespace) -> str:
    if getattr(args, "file", None):
        return args.file.read_text(encoding="utf-8")
    return sys.stdin.read() if args.text == "-" else args.text


def blocks_for(args: argparse.Namespace, text: str) -> list[Block]:
    if args.command == "md":
        return markdown_blocks(text, args.size, args.align)
    return text_blocks(text, args.font, args.size, args.align, args.bold, args.mono)


async def run(args: argparse.Namespace) -> None:
    if args.command == "scan":
        for device in await scan():
            print(f"{device.address}  {device.name}")
        return

    text = None
    if args.command in ("text", "md"):
        text = read_input(args).rstrip("\n")
        if args.preview:
            threshold(render_image(blocks_for(args, text))).save(args.preview)
            return

    config = Config()
    if args.command in ("text", "md"):
        config = Config(energy=args.energy, speed=args.speed, feed_after=args.feed, font_size=args.size)
    if args.command == "text":
        config.font_path, config.bold, config.mono = args.font, args.bold, args.mono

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
            await printer.print_text(text, align=args.align)
        elif args.command == "md":
            await printer.print_markdown(text, align=args.align)


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING)
    try:
        asyncio.run(run(args))
    except PrinterError as e:
        sys.exit(f"error: {e}")
