"""Print one image three ways: 1-bit Stucki, gray flat, and gray with dither.

Usage:
  graycompare.py IMAGE [--max-lines N] [--gray-energy E] [--preview PNG]

All three use the same preparation (`dither.prepare` with the default gamma and
sharpening). Only the last step differs.
"""

import argparse
import asyncio
import logging

import numpy as np
from PIL import Image, ImageOps

from btprinter import Printer, gray
from btprinter.dither import DEFAULT_GAMMA, DEFAULT_SHARPEN, METHODS, prepare, to_image
from btprinter.protocol import DEFAULT_GRAY_ENERGY, WIDTH
from btprinter.render import pack_image


def prepared(path: str, max_lines: int) -> np.ndarray:
    """Gray values 0 (black) .. 1 (white), 384 wide, at most `max_lines` tall."""
    img = ImageOps.exif_transpose(Image.open(path))
    width = min(WIDTH, int(WIDTH * max_lines / round(img.height * WIDTH / img.width)))
    v = prepare(img, width=width, gamma=DEFAULT_GAMMA, sharpen=DEFAULT_SHARPEN)
    out = np.ones((v.shape[0], WIDTH))
    left = (WIDTH - width) // 2
    out[:, left : left + width] = v
    return out


def preview(v: np.ndarray, path: str) -> None:
    """The three versions side by side, at 2x size."""
    panels = [
        np.where(METHODS["stucki"](v), 0, 255).astype(np.uint8),
        np.asarray(gray.preview(gray.quantize(v, dither=False))),
        np.asarray(gray.preview(gray.quantize(v, dither=True))),
    ]
    gap = np.full((v.shape[0], 16), 255, dtype=np.uint8)
    sheet = Image.fromarray(np.hstack([panels[0], gap, panels[1], gap, panels[2]]))
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.Resampling.NEAREST).save(path)


async def main(args: argparse.Namespace) -> None:
    v = prepared(args.image, args.max_lines)
    if args.preview:
        preview(v, args.preview)
        return
    async with Printer() as p:
        p.config.feed_after = 0
        p.config.gray_energy = args.gray_energy
        await p.print_text("1-bit Stucki", size=20)
        await p.print_lines(pack_image(to_image(METHODS["stucki"](v))))
        await p.print_text(f"Gray flat, energy {args.gray_energy}", size=20)
        await p.print_gray_lines(gray.pack(gray.quantize(v, dither=False)))
        await p.print_text(f"Gray + dither, energy {args.gray_energy}", size=20)
        p.config.feed_after = 80
        await p.print_gray_lines(gray.pack(gray.quantize(v, dither=True)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("--max-lines", type=int, default=320)
    parser.add_argument("--gray-energy", type=int, default=DEFAULT_GRAY_ENERGY)
    parser.add_argument("--preview")
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("btprinter").setLevel(logging.INFO)
    asyncio.run(main(parser.parse_args()))
