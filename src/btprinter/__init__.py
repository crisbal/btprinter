"""Print to X5h-class Bluetooth thermal printers."""

import asyncio

from .printer import Config, Printer, PrinterError, scan
from .protocol import Status

__all__ = ["Config", "Printer", "PrinterError", "Status", "print_text", "scan"]


def print_text(
    text: str,
    address: str | None = None,
    config: Config | None = None,
    size: int | None = None,
    align: str = "left",
    bold: bool | None = None,
    mono: bool | None = None,
) -> None:
    """Sync helper: connect, print one text, disconnect."""

    async def run() -> None:
        async with Printer(address, config) as printer:
            await printer.print_text(text, size, align, bold, mono)

    asyncio.run(run())
