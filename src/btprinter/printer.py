"""BLE connection to an X5h-class printer."""

import asyncio
import logging
import time
from dataclasses import dataclass
from pathlib import Path

from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice
from PIL import Image

from . import protocol
from .protocol import DEFAULT_ENERGY, DEFAULT_SPEED, Frame, Status
from .dither import DEFAULT_GAMMA, DEFAULT_METHOD, DEFAULT_SHARPEN, dither_image
from .markdown import markdown_blocks
from .render import DEFAULT_FONT_SIZE, pack_image, render_blocks, render_text

log = logging.getLogger(__name__)

NAME_PREFIX = "X5h-"
ADV_SERVICE = "0000af30-0000-1000-8000-00805f9b34fb"
WRITE_CHAR = "0000ae01-0000-1000-8000-00805f9b34fb"
NOTIFY_CHAR = "0000ae02-0000-1000-8000-00805f9b34fb"

CHUNK_SIZE = 180  # MTU 185 minus 3 bytes ATT header, rounded down
CHUNK_DELAY = 0.02
CONNECT_TIMEOUT = 30.0
REPLY_TIMEOUT = 5.0
DONE_TIMEOUT = 60.0
SEGMENT_BYTES = 6000  # about 100 raw (A2) lines
SEGMENT_LINES = 100  # also limit lines, because BF lines are short
SEGMENTS_IN_FLIGHT = 2
DOTS_PER_MM = 8  # 203 dpi


class PrinterError(Exception):
    pass


@dataclass
class Config:
    energy: int = DEFAULT_ENERGY
    speed: int = DEFAULT_SPEED
    feed_after: int = 80
    font_path: str | None = None  # None: bundled DejaVu Sans / Sans Mono
    font_size: int = DEFAULT_FONT_SIZE
    bold: bool = False
    mono: bool = False
    rle: bool = True  # send lines run-length coded (BF) where that is shorter


def _matches(device: BLEDevice, adv) -> bool:
    name = adv.local_name or device.name or ""
    return name.startswith(NAME_PREFIX) or ADV_SERVICE in adv.service_uuids


async def scan(timeout: float = 10.0) -> list[BLEDevice]:
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    return [device for device, adv in found.values() if _matches(device, adv)]


async def find(address: str | None = None, timeout: float = 15.0) -> BLEDevice:
    log.info("scanning for %s", address or NAME_PREFIX + "* printer")
    if address:
        device = await BleakScanner.find_device_by_address(address, timeout=timeout)
    else:
        device = await BleakScanner.find_device_by_filter(_matches, timeout=timeout)
    if device is None:
        raise PrinterError(f"printer not found ({address or NAME_PREFIX + '*'})")
    log.info("found %s (%s)", device.name, device.address)
    return device


class Printer:
    """Async printer client. Use as `async with Printer() as p: await p.print_text("hi")`."""

    def __init__(self, address: str | None = None, config: Config | None = None):
        self.address = address
        self.config = config or Config()
        self._client: BleakClient | None = None
        self._rx = bytearray()
        self._resume = asyncio.Event()
        self._resume.set()
        self._waiters: dict[int, list[asyncio.Future[Frame]]] = {}

    async def __aenter__(self) -> "Printer":
        await self.connect()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.disconnect()

    async def connect(self) -> None:
        device = await find(self.address)
        log.info("connecting")
        self._client = BleakClient(device, timeout=CONNECT_TIMEOUT)
        await self._client.connect()
        await self._client.start_notify(NOTIFY_CHAR, self._on_notify)
        log.info("connected (MTU %d)", self._client.mtu_size)

    async def disconnect(self) -> None:
        if self._client and self._client.is_connected:
            await self._client.disconnect()
            log.info("disconnected")
        self._client = None

    def _on_notify(self, _, data: bytearray) -> None:
        self._rx.extend(data)
        for frame in protocol.parse_frames(self._rx):
            log.debug("rx cmd=%02x payload=%s", frame.cmd, frame.payload.hex(" "))
            if frame.cmd == protocol.CMD_FLOW:
                if frame.payload[:1] == bytes([protocol.FLOW_PAUSE]):
                    self._resume.clear()
                else:
                    self._resume.set()
                continue
            waiters = self._waiters.get(frame.cmd)
            while waiters:
                future = waiters.pop(0)
                if not future.done():
                    future.set_result(frame)
                    break

    async def send(self, data: bytes) -> None:
        if not self._client or not self._client.is_connected:
            raise PrinterError("not connected")
        for i in range(0, len(data), CHUNK_SIZE):
            await self._resume.wait()
            await self._client.write_gatt_char(WRITE_CHAR, data[i : i + CHUNK_SIZE], response=False)
            await asyncio.sleep(CHUNK_DELAY)

    async def _query(self, request: bytes, cmd: int, timeout: float) -> Frame:
        future = asyncio.get_running_loop().create_future()
        self._waiters.setdefault(cmd, []).append(future)
        try:
            await self.send(request)
            return await asyncio.wait_for(future, timeout)
        except TimeoutError:
            raise PrinterError(f"no reply to command {cmd:#04x}") from None
        finally:
            if future in self._waiters.get(cmd, []):
                self._waiters[cmd].remove(future)

    async def status(self, timeout: float = REPLY_TIMEOUT) -> Status:
        frame = await self._query(protocol.get_state(), protocol.CMD_STATE, timeout)
        return Status.from_payload(frame.payload)

    async def firmware(self) -> str:
        frame = await self._query(protocol.get_info(), protocol.CMD_INFO, REPLY_TIMEOUT)
        return protocol.parse_firmware(frame.payload)

    async def wait_done(self, timeout: float = DONE_TIMEOUT) -> Status:
        """The printer answers A3 only after it prints all data before it."""
        return await self.status(timeout)

    async def feed(self, lines: int) -> None:
        log.info("feeding %d lines", lines)
        await self.send(protocol.set_speed(protocol.FEED_SPEED) + protocol.feed(lines))
        await self.wait_done()

    async def print_lines(self, lines: list[bytes], check: bool = True) -> None:
        """Print packed 48-byte lines (see render.pack_image)."""
        if check:
            status = await self.status()
            if not status.ok:
                raise PrinterError(f"printer not ready, status flags {status.flags:#04x}")
            log.info("printer ready")
            if status.low_power or status.battery_label in ("low", "critical"):
                log.warning(
                    "battery is %s (%s V, about %s%%)",
                    "low" if status.low_power else status.battery_label,
                    status.battery_voltage,
                    status.battery_percent,
                )
        cfg = self.config
        frames = protocol.print_job_frames(lines, cfg.energy, cfg.speed, cfg.feed_after, cfg.rle)
        count = sum(1 for f in frames if f[2] in protocol.LINE_CMDS)
        log.info(
            "printing %d lines (%.0f mm), energy %d, speed %d",
            count, count / DOTS_PER_MM, cfg.energy, cfg.speed,
        )
        start = time.monotonic()
        await self.send_paced(frames)
        await self.wait_done()
        log.info("done in %.1f s", time.monotonic() - start)

    async def send_paced(self, frames: list[bytes]) -> None:
        """Send frames without overflowing the printer buffer.

        The X5h sends no pause message when its buffer is full. It drops data instead.
        So send segments that each end with an A3 query, and keep at most
        SEGMENTS_IN_FLIGHT segments unanswered. The printer answers A3 only after it
        prints the data before it.
        """
        total = sum(1 for f in frames if f[2] in protocol.LINE_CMDS)
        pending: list[tuple[asyncio.Future[Frame], int]] = []
        segment = bytearray()
        sent_lines = segment_lines = 0
        for i, frame in enumerate(frames):
            segment += frame
            is_line = frame[2] in protocol.LINE_CMDS
            sent_lines += is_line
            segment_lines += is_line
            full = len(segment) >= SEGMENT_BYTES or segment_lines >= SEGMENT_LINES
            if not full and i < len(frames) - 1:
                continue
            segment_lines = 0
            if len(pending) >= SEGMENTS_IN_FLIGHT:
                await self._wait_segment(*pending.pop(0), total)
            future = asyncio.get_running_loop().create_future()
            self._waiters.setdefault(protocol.CMD_STATE, []).append(future)
            pending.append((future, sent_lines))
            await self.send(bytes(segment) + protocol.get_state())
            segment.clear()
        for future, printed in pending:
            await self._wait_segment(future, printed, total)

    async def _wait_segment(self, future: "asyncio.Future[Frame]", printed: int, total: int) -> None:
        await self._wait_reply(future)
        if total:
            log.info("printed %d/%d lines (%d%%)", printed, total, 100 * printed // total)

    async def _wait_reply(self, future: "asyncio.Future[Frame]") -> Frame:
        try:
            return await asyncio.wait_for(future, DONE_TIMEOUT)
        except TimeoutError:
            raise PrinterError("printer stopped answering during the print") from None

    async def print_text(
        self,
        text: str,
        size: int | None = None,
        align: str = "left",
        bold: bool | None = None,
        mono: bool | None = None,
    ) -> None:
        """Print text. `size`, `bold` and `mono` override the config for this call."""
        cfg = self.config
        log.info("rendering text")
        lines = render_text(
            text,
            cfg.font_path,
            size or cfg.font_size,
            align,
            cfg.bold if bold is None else bold,
            cfg.mono if mono is None else mono,
        )
        await self.print_lines(lines)

    async def print_markdown(self, text: str, size: int | None = None, align: str = "left") -> None:
        """Print Markdown with the bundled fonts. `align` is the start value."""
        log.info("rendering markdown")
        await self.print_lines(render_blocks(markdown_blocks(text, size or self.config.font_size, align)))

    async def print_image(
        self,
        image: Image.Image | str | Path,
        rotate: bool = True,
        gamma: float = DEFAULT_GAMMA,
        sharpen: float = DEFAULT_SHARPEN,
        method: str = DEFAULT_METHOD,
    ) -> None:
        """Print a photo or picture. `method` is a name from `dither.METHODS`."""
        img = image if isinstance(image, Image.Image) else Image.open(image)
        log.info("dithering image %dx%d with %s", img.width, img.height, method)
        await self.print_lines(pack_image(dither_image(img, rotate, gamma, sharpen, method)))
