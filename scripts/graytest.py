"""Test the 4-bit gray mode (CF blocks) on an X5h printer.

Usage:
  graytest.py [ENERGY] [--preview PNG]

Prints a ramp of 16 gray levels, and two text lines: line A packs the left dot in the
low nibble (vendor app), line B in the high nibble (tinyprint-x6h). The correct order
gives sharp text.
"""

import asyncio
import sys

from PIL import Image, ImageDraw

from btprinter import Printer
from btprinter.protocol import WIDTH, feed, frame, set_energy, set_quality, set_speed
from btprinter.render import load_font

CMD_GRAY_BLOCK = 0xCF
GRAY_SPEED = 40
BLOCK_LINES = 20
COMPRESS = False  # True: real LZO1X compression with lzallright, else literal-only blocks
LEVELS = 16


def lzo_literal(data: bytes) -> bytes:
    """A valid LZO1X stream that holds `data` as one literal run (no compression)."""
    n = len(data)
    if n == 0:
        return b"\x11\x00\x00"
    if n <= 238:
        head = bytes([17 + n])
    elif n - 3 <= 15:
        head = bytes([n - 3])
    else:
        k = n - 3 - 15
        zeros = (k - 1) // 255
        head = b"\x00" + b"\x00" * zeros + bytes([k - 255 * zeros])
    return head + data + b"\x11\x00\x00"  # 11 00 00 = end of stream


def lzo_compress(data: bytes) -> bytes:
    from lzallright import LZOCompressor

    return LZOCompressor().compress(data)


def pack_gray(img: Image.Image, low_first: bool) -> list[bytes]:
    """`img` holds levels 0 (white) .. 15 (black). Two dots per byte."""
    lines = []
    for y in range(img.height):
        out = bytearray(WIDTH // 2)
        for x in range(0, WIDTH, 2):
            a, b = img.getpixel((x, y)), img.getpixel((x + 1, y))
            out[x // 2] = (a | b << 4) if low_first else (a << 4 | b)
        lines.append(bytes(out))
    return lines


def test_image() -> tuple[Image.Image, int]:
    """Gray ramp, then a gap, then room for two text lines. Returns image and text top."""
    bar = WIDTH // LEVELS
    img = Image.new("L", (WIDTH, 48 + 24), 0)
    draw = ImageDraw.Draw(img)
    for level in range(LEVELS):
        draw.rectangle((level * bar, 0, (level + 1) * bar - 1, 47), fill=level)
    font = load_font(size=14)
    for level in range(LEVELS):
        draw.text((level * bar + 3, 50), f"{level:X}", fill=15, font=font)
    return img, 48 + 16


def text_lines(label: str) -> Image.Image:
    img = Image.new("L", (WIDTH, 40), 0)
    draw = ImageDraw.Draw(img)
    draw.text((4, 4), f"{label}: Sharp text? 0O Il1 #", fill=15, font=load_font(size=26))
    return img


def build_lines() -> list[bytes]:
    ramp, _ = test_image()
    lines = pack_gray(ramp, low_first=True)
    lines += pack_gray(text_lines("A low"), low_first=True)
    lines += pack_gray(text_lines("B high"), low_first=False)
    return lines


def gray_job(lines: list[bytes], energy: int) -> list[bytes]:
    blank = [bytes(WIDTH // 2)] * 16  # the app puts 16 blank lines first
    lines = blank + lines
    frames = [
        set_quality(0x33),
        set_energy(energy),
        frame(0xBE, b"\x00\x01"),  # gray mode, 16 levels
        set_speed(GRAY_SPEED),
    ]
    for i in range(0, len(lines), BLOCK_LINES):
        raw = b"".join(lines[i : i + BLOCK_LINES])
        packed = lzo_compress(raw) if COMPRESS else lzo_literal(raw)
        payload = len(raw).to_bytes(2, "little") + len(packed).to_bytes(2, "little") + packed
        frames += [frame(CMD_GRAY_BLOCK, payload), set_speed(GRAY_SPEED)]
    frames += [set_speed(15), feed(48), feed(48)]
    return frames


def preview(path: str) -> None:
    ramp, _ = test_image()
    sheet = Image.new("L", (WIDTH, ramp.height + 80))
    sheet.paste(ramp, (0, 0))
    sheet.paste(text_lines("A low"), (0, ramp.height))
    sheet.paste(text_lines("B high"), (0, ramp.height + 40))
    sheet.point(lambda v: 255 - v * 17).save(path)


async def main(energy: int) -> None:
    lines = build_lines()
    async with Printer() as p:
        status = await p.status()
        print(f"status {status.raw.hex(' ')}, printing {len(lines)} gray lines at energy {energy}")
        await p.send_paced(gray_job(lines, energy))
        print("done:", (await p.wait_done()).raw.hex(" "))


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--preview" in args:
        preview(args[args.index("--preview") + 1])
    else:
        asyncio.run(main(int(args[0]) if args else 4715))
