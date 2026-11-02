"""Print tests for an X5h printer.

Usage:
  printtest.py feed [LINES]        feed paper only (A1)
  printtest.py pattern [ENERGY]    print a 1-bit test pattern with A2 lines
  printtest.py energy [E1,E2,...] [SPEED]  print one labeled black bar per energy level
"""

import asyncio
import os
import sys
import time

from bleak import BleakClient, BleakScanner

NAME_PREFIX = "X5h-"
WIDTH = 384
CHUNK = 180
DEFAULT_ENERGY = 10000  # 8000-12000 tested good (with ORDER=app). See device-print-tests-x5h.md.
CHUNK_DELAY = 0.02
PAUSE = bytes.fromhex("5178ae0101001070ff")
RESUME = bytes.fromhex("5178ae0101000000ff")


def uuid16(short: str) -> str:
    return f"0000{short}-0000-1000-8000-00805f9b34fb"


def crc8(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def frame(cmd: int, payload: bytes) -> bytes:
    return (
        bytes([0x51, 0x78, cmd, 0x00])
        + len(payload).to_bytes(2, "little")
        + payload
        + bytes([crc8(payload), 0xFF])
    )


def u16(v: int) -> bytes:
    return v.to_bytes(2, "little")


def pack_line(dots: list[bool]) -> bytes:
    """Pack 384 dots into 48 bytes. Leftmost dot is the low bit. 1 = black."""
    out = bytearray(WIDTH // 8)
    for x, black in enumerate(dots):
        if black:
            out[x // 8] |= 1 << (x % 8)
    return bytes(out)


def test_pattern() -> list[bytes]:
    lines = []

    def add(fn, count):
        for y in range(count):
            lines.append(pack_line([fn(x, y) for x in range(WIDTH)]))

    add(lambda x, y: False, 1)  # blank first line
    add(lambda x, y: x < 96, 24)  # left-quarter block: shows left/right orientation
    add(lambda x, y: False, 8)
    add(lambda x, y: x // 8 == y, 48)  # staircase of 8-dot steps: shows bit order
    add(lambda x, y: False, 8)
    add(lambda x, y: (x // 4 + y // 4) % 2 == 0, 24)  # 4-dot checkerboard
    add(lambda x, y: False, 8)
    add(lambda x, y: x % 2 == 0, 16)  # 1-dot vertical lines
    add(lambda x, y: False, 8)
    add(lambda x, y: x == 0 or x == WIDTH - 1 or y in (0, 23), 24)  # full-width frame
    add(lambda x, y: False, 8)
    add(lambda x, y: True, 16)  # full black bar: shows darkness
    return lines


def energy_rows(energy: int, label: str | None = None) -> list[bytes]:
    """Label on the left, black bar in the middle, 1-dot checkerboard on the right."""
    from PIL import Image, ImageDraw, ImageFont

    height = 32
    img = Image.new("1", (WIDTH, height), 1)
    draw = ImageDraw.Draw(img)
    draw.text((4, 6), label or str(energy), fill=0, font=ImageFont.load_default(size=18))
    draw.rectangle((128, 0, 255, height - 1), fill=0)
    for y in range(height):
        for x in range(264, WIDTH):
            if (x + y) % 2 == 0:
                img.putpixel((x, y), 0)
    return [pack_line([img.getpixel((x, y)) == 0 for x in range(WIDTH)]) for y in range(height)]


def job_frames(energy: int, rows: list[bytes], speed: int = 32) -> list[bytes]:
    if os.environ.get("ORDER") == "app":
        # Order of the vendor app (Tiny Print 1.3.87): no A9, no lattice frames.
        return [
            frame(0xA4, b"\x33"),
            frame(0xAF, u16(energy)),
            frame(0xBE, b"\x00"),
            frame(0xBD, bytes([speed])),
        ] + [frame(0xA2, row) for row in rows]
    return (
        [
            frame(0xA4, b"\x32"),
            frame(0xBD, bytes([speed])),
            frame(0xAF, u16(energy)),
            frame(0xBE, b"\x01"),
            frame(0xA9, b"\x00"),
            frame(0xA6, bytes.fromhex("aa551738445f5f5f44382c")),
        ]
        + [frame(0xA2, row) for row in rows]
        + [frame(0xA6, bytes.fromhex("aa55170000000000000017"))]
    )


t0 = time.monotonic()


def log(msg: str) -> None:
    print(f"[{time.monotonic() - t0:7.3f}] {msg}", flush=True)


class Printer:
    def __init__(self, client: BleakClient):
        self.client = client
        self.paused = asyncio.Event()

    def on_notify(self, _, data: bytearray) -> None:
        data = bytes(data)
        if data == PAUSE:
            self.paused.set()
            log("PAUSE")
        elif data == RESUME:
            self.paused.clear()
            log("RESUME")
        else:
            log(f"NOTIFY {data.hex(' ')}")

    async def send(self, data: bytes) -> None:
        for i in range(0, len(data), CHUNK):
            while self.paused.is_set():
                await asyncio.sleep(0.05)
            await self.client.write_gatt_char(uuid16("ae01"), data[i : i + CHUNK], response=False)
            await asyncio.sleep(CHUNK_DELAY)


async def run(mode: str, arg: str | None) -> None:
    device = await BleakScanner.find_device_by_filter(
        lambda d, adv: (adv.local_name or d.name or "").startswith(NAME_PREFIX),
        timeout=15,
    )
    if device is None:
        sys.exit("printer not found")
    log(f"found {device.address} {device.name}")
    async with BleakClient(device, timeout=30) as client:
        log(f"connected, mtu {client.mtu_size}")
        p = Printer(client)
        await client.start_notify(uuid16("ae02"), p.on_notify)
        await p.send(frame(0xA3, b"\x00"))
        await asyncio.sleep(0.5)

        if mode == "feed":
            lines = int(arg or 64)
            log(f"feed {lines}")
            await p.send(frame(0xBD, bytes([8])) + frame(0xA1, u16(lines)))
        elif mode == "pattern":
            energy = int(arg or DEFAULT_ENERGY)
            rows = test_pattern()
            log(f"pattern: {len(rows)} lines, energy {energy}")
            job = b"".join(
                job_frames(energy, rows) + [frame(0xBD, bytes([8])), frame(0xA1, u16(80))]
            )
            log(f"sending {len(job)} bytes")
            await p.send(job)
        elif mode == "energy":
            levels = [int(v) for v in (arg or "3000,5000,8000,12000,16000,24000,32000").split(",")]
            speed = int(sys.argv[3]) if len(sys.argv) > 3 else 32
            blank = [bytes(WIDTH // 8)] * 8
            for energy in levels:
                rows = [bytes(WIDTH // 8)] + energy_rows(energy, f"{energy}/{speed}") + blank
                job = b"".join(job_frames(energy, rows, speed))
                log(f"energy {energy}, speed {speed}: sending {len(job)} bytes")
                await p.send(job)
            await p.send(frame(0xBD, bytes([8])) + frame(0xA1, u16(80)))
        else:
            sys.exit(f"unknown mode {mode}")

        log("sent, waiting for the printer to finish")
        await asyncio.sleep(1)
        await p.send(frame(0xA3, b"\x00"))
        await asyncio.sleep(5)
    log("disconnected")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "feed"
    arg = sys.argv[2] if len(sys.argv) > 2 else None
    asyncio.run(run(mode, arg))
