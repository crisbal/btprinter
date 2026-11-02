"""Compare dithering methods on public-domain test images.

uv run python scripts/dither_compare.py            # writes build/dither/index.html
uv run python scripts/dither_compare.py --print einstein atkinson-sharp
"""

import argparse
import asyncio
import html
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

from btprinter import Config, Printer
from btprinter import dither as d
from btprinter.render import pack_image

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "build" / "dither" / "src"
OUT = ROOT / "build" / "dither"

# Wikimedia Commons, public domain or free licenses. 800 px wide thumbnails.
COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/{}?width=800"
IMAGES = {
    "einstein": "Albert_Einstein_Head.jpg",
    "cat": "Cat03.jpg",
    "bridge": "Golden_Gate_Bridge_as_seen_from_Battery_East.jpg",
    "aldrin": "Buzz_salutes_the_U.S._Flag.jpg",
    "mona-lisa": "Mona_Lisa,_by_Leonardo_da_Vinci,_from_C2RMF_retouched.jpg",
    "tux": "Tux.svg",
}

# name: (description, prepare() options, dither function)
METHODS = {
    "threshold": ("Threshold at 50%. Baseline, no dither.", {}, d.threshold),
    "pillow-fs": ("Pillow built-in Floyd-Steinberg.", {}, d.pillow_floyd_steinberg),
    "fs": ("Floyd-Steinberg, serpentine.", {}, lambda v: d.error_diffusion(v, "floyd-steinberg")),
    "fs-noise": (
        "Floyd-Steinberg, serpentine, blue noise on the threshold (0.3).",
        {},
        lambda v: d.error_diffusion(v, "floyd-steinberg", noise=0.3),
    ),
    "fs-linear": (
        "Floyd-Steinberg in linear light. Correct on screen, darker on paper.",
        {"linear": True},
        lambda v: d.error_diffusion(v, "floyd-steinberg"),
    ),
    "atkinson": ("Atkinson (classic Mac). Spreads 6/8 of the error.", {}, lambda v: d.error_diffusion(v, "atkinson")),
    "atkinson-sharp": (
        "Atkinson, unsharp mask 100%, gamma 1.2.",
        {"sharpen": 100, "gamma": 1.2},
        lambda v: d.error_diffusion(v, "atkinson"),
    ),
    "jarvis": ("Jarvis-Judice-Ninke, serpentine.", {}, lambda v: d.error_diffusion(v, "jarvis")),
    "stucki": ("Stucki, serpentine.", {}, lambda v: d.error_diffusion(v, "stucki")),
    "stucki-sharp": (
        "Stucki, serpentine, unsharp mask 100%, gamma 1.3.",
        {"sharpen": 100, "gamma": 1.3},
        lambda v: d.error_diffusion(v, "stucki"),
    ),
    "sierra": ("Sierra (3-row), serpentine.", {}, lambda v: d.error_diffusion(v, "sierra")),
    "bayer8": ("Ordered dither, Bayer 8x8.", {}, d.bayer),
    "blue-noise": ("Ordered dither, 64x64 blue noise (void-and-cluster).", {}, d.blue_noise_dither),
    "halftone6": ("Clustered-dot halftone, 6x6 cell (34 lpi).", {}, lambda v: d.halftone(v, 6)),
    "halftone8": ("Clustered-dot halftone, 8x8 cell (25 lpi).", {}, lambda v: d.halftone(v, 8)),
}


def fetch(name: str) -> Image.Image:
    path = CACHE / f"{name}.img"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(
            COMMONS.format(IMAGES[name]), headers={"User-Agent": "btprinter-dither-test/0.1"}
        )
        path.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    return Image.open(path)


def ramp() -> Image.Image:
    """Gray ramp, black to white, with a 16-step scale below it."""
    smooth = np.tile(np.linspace(0, 255, 384), (60, 1))
    steps = np.tile(np.repeat(np.linspace(0, 255, 16), 24), (60, 1))
    return Image.fromarray(np.vstack([smooth, steps]).astype(np.uint8), "L")


def load(name: str) -> Image.Image:
    return ramp() if name == "ramp" else fetch(name)


def run(name: str, method: str) -> Image.Image:
    _, options, fn = METHODS[method]
    # The ramp must keep its exact gray levels.
    if name == "ramp":
        options = {**options, "autocontrast": 0, "sharpen": 0}
    return d.to_image(fn(d.prepare(load(name), **options)))


def build() -> None:
    names = ["ramp", *IMAGES]
    sections = []
    timings: dict[str, float] = {m: 0.0 for m in METHODS}
    for name in names:
        folder = OUT / name
        folder.mkdir(parents=True, exist_ok=True)
        gray = d.prepare(load(name), autocontrast=0 if name == "ramp" else 1.0)
        Image.fromarray((gray * 255).astype(np.uint8), "L").save(folder / "original.png")
        cells = ['<figure><img src="{}/original.png"><figcaption><b>original</b> (gray, 384 wide)</figcaption></figure>'.format(name)]
        for method, (desc, _, _) in METHODS.items():
            start = time.perf_counter()
            run(name, method).save(folder / f"{method}.png")
            timings[method] += time.perf_counter() - start
            cells.append(
                f'<figure><img src="{name}/{method}.png">'
                f"<figcaption><b>{method}</b> {html.escape(desc)}</figcaption></figure>"
            )
        sections.append(f"<h2>{name}</h2><div class=grid>{''.join(cells)}</div>")
        print(f"done {name}")
    rows = "".join(f"<tr><td>{m}</td><td>{t / len(names):.2f} s</td></tr>" for m, t in timings.items())
    page = f"""<!doctype html><meta charset=utf-8><title>btprinter dither comparison</title>
<style>
body {{ font: 14px sans-serif; margin: 1em; background: #ddd; }}
.grid {{ display: flex; flex-wrap: wrap; gap: 12px; }}
figure {{ margin: 0; width: calc(384px * var(--zoom)); }}
img {{ width: 100%; image-rendering: pixelated; background: #fff; display: block; }}
figcaption {{ font-size: 12px; padding: 2px 0 6px; }}
</style>
<p>Each image is 384 dots wide, as on the printer (48 mm at 203 dpi).
Zoom: <select onchange="document.body.style.setProperty('--zoom', this.value)">
<option value=0.5>0.5x (close to paper size on a Retina screen)</option>
<option value=1 selected>1x (one dot = one CSS pixel)</option><option value=2>2x</option></select>
Pixel views exaggerate patterns. Look from a distance, or print the top choices.</p>
<style>body {{ --zoom: 1 }}</style>
{''.join(sections)}
<h2>Average time per image</h2><table>{rows}</table>
"""
    (OUT / "index.html").write_text(page)
    print(f"open {OUT / 'index.html'}")


async def print_one(name: str, method: str, energy: int) -> None:
    lines = pack_image(run(name, method))
    async with Printer(config=Config(energy=energy)) as printer:
        await printer.print_lines(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--print", nargs=2, metavar=("IMAGE", "METHOD"), help="print one result")
    parser.add_argument("--energy", type=int, default=12000)
    args = parser.parse_args()
    if args.print:
        asyncio.run(print_one(*args.print, args.energy))
    else:
        build()


if __name__ == "__main__":
    main()
