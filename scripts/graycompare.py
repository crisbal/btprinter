"""Print one image three ways: 1-bit Stucki, 4-bit gray, and 4-bit gray with dithering.

Usage:
  graycompare.py IMAGE [--max-lines N] [--gray-energy E] [--preview PNG]

All three use the same preparation (`dither.prepare` with the default gamma and
sharpening). Only the last step differs. Gray levels 1 to 3 print white on the X5h
(see docs/specs/device-print-tests-x5h.md, test 7), so gray uses 0 and 4 to 15.
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).parent))

import graytest  # noqa: E402
from graytest import gray_job, pack_gray  # noqa: E402

from btprinter import Printer  # noqa: E402
from btprinter import printer as printer_module  # noqa: E402
from btprinter.dither import DEFAULT_GAMMA, DEFAULT_SHARPEN, METHODS, prepare, to_image  # noqa: E402
from btprinter.protocol import WIDTH  # noqa: E402
from btprinter.render import pack_image  # noqa: E402

LEVELS = np.array([0, *range(4, 16)])  # usable gray levels, white to black


def prepared(path: str, max_lines: int) -> np.ndarray:
    """Gray values 0 (black) .. 1 (white), 384 wide, at most `max_lines` tall."""
    img = ImageOps.exif_transpose(Image.open(path))
    width = min(WIDTH, int(WIDTH * max_lines / round(img.height * WIDTH / img.width)))
    v = prepare(img, width=width, gamma=DEFAULT_GAMMA, sharpen=DEFAULT_SHARPEN)
    out = np.ones((v.shape[0], WIDTH))
    left = (WIDTH - width) // 2
    out[:, left : left + width] = v
    return out


def gray_direct(v: np.ndarray) -> np.ndarray:
    index = np.rint((1.0 - v) * (len(LEVELS) - 1)).astype(int)
    return LEVELS[index]


def gray_dithered(v: np.ndarray) -> np.ndarray:
    """Floyd-Steinberg error diffusion between the usable levels."""
    h, w = v.shape
    dark = (1.0 - v).tolist()
    steps = len(LEVELS) - 1
    out = np.zeros((h, w), dtype=int)
    for y in range(h):
        row, below = dark[y], dark[y + 1] if y + 1 < h else None
        for x in range(w):
            index = min(steps, max(0, round(row[x] * steps)))
            out[y, x] = LEVELS[index]
            err = row[x] - index / steps
            if x + 1 < w:
                row[x + 1] += err * 7 / 16
            if below is not None:
                if x > 0:
                    below[x - 1] += err * 3 / 16
                below[x] += err * 5 / 16
                if x + 1 < w:
                    below[x + 1] += err * 1 / 16
    return out


def as_gray_image(levels: np.ndarray) -> Image.Image:
    return Image.fromarray(levels.astype(np.uint8), "L")


def preview(v: np.ndarray, direct: np.ndarray, dithered: np.ndarray, path: str) -> None:
    """Rough screen preview: level 4 shows light gray, 15 black."""
    def shade(levels):
        return np.where(levels == 0, 255, 255 - (levels - 3) * 21).clip(0, 255).astype(np.uint8)

    stucki = np.where(METHODS["stucki"](v), 0, 255).astype(np.uint8)
    gap = np.full((8, WIDTH), 255, dtype=np.uint8)
    Image.fromarray(np.vstack([stucki, gap, shade(direct), gap, shade(dithered)]), "L").save(path)


async def main(args: argparse.Namespace) -> None:
    v = prepared(args.image, args.max_lines)
    direct, dithered = gray_direct(v), gray_dithered(v)
    if args.preview:
        preview(v, direct, dithered, args.preview)
        return
    original_send = Printer.send

    async def timed_send(self, data: bytes) -> None:
        start = asyncio.get_running_loop().time()
        await original_send(self, data)
        if len(data) > 1000:
            took = asyncio.get_running_loop().time() - start
            logging.info("sent %d bytes in %.3f s (%.1f KB/s)", len(data), took, len(data) / took / 1000)

    Printer.send = timed_send
    graytest.BLOCK_LINES = args.block_lines
    graytest.COMPRESS = args.lzo
    printer_module.CHUNK_DELAY = args.chunk_delay
    printer_module.SEGMENT_BYTES = args.segment_bytes
    printer_module.SEGMENTS_IN_FLIGHT = args.in_flight
    logging.info("chunk delay %.3f s, segment %d bytes, %d in flight",
                 args.chunk_delay, args.segment_bytes, args.in_flight)
    async with Printer() as p:
        if args.only == "direct":
            await p.send_paced(gray_job(pack_gray(as_gray_image(direct), low_first=True), args.gray_energy))
            logging.info("gray job sent and printed")
            await p.feed(40)
            return
        p.config.feed_after = 0
        await p.print_text("1-bit Stucki (current)", size=20)
        await p.print_lines(pack_image(to_image(METHODS["stucki"](v))))
        await p.print_text(f"Gray direct, 13 levels, energy {args.gray_energy}", size=20)
        await p.send_paced(gray_job(pack_gray(as_gray_image(direct), low_first=True), args.gray_energy))
        await p.print_text(f"Gray + dither, energy {args.gray_energy}", size=20)
        await p.send_paced(gray_job(pack_gray(as_gray_image(dithered), low_first=True), args.gray_energy))
        p.config.feed_after = 80
        await p.feed(80)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("--max-lines", type=int, default=320)
    parser.add_argument("--gray-energy", type=int, default=4715)
    parser.add_argument("--preview")
    parser.add_argument("--only", choices=["direct"], help="print only the direct gray image")
    parser.add_argument("--chunk-delay", type=float, default=0.02)
    parser.add_argument("--segment-bytes", type=int, default=6000)
    parser.add_argument("--in-flight", type=int, default=2)
    parser.add_argument("--block-lines", type=int, default=20, help="lines per CF block")
    parser.add_argument("--lzo", action="store_true", help="compress CF blocks with lzallright")
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s.%(msecs)03d %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("btprinter").setLevel(logging.DEBUG)
    logging.getLogger().setLevel(logging.INFO)
    logging.getLogger("bleak").setLevel(logging.WARNING)
    asyncio.run(main(parser.parse_args()))
