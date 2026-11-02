# btprinter

Python library and CLI for X5h-class Bluetooth thermal printers (BLE name `X5h-*`, 384 dots per line). The protocol description is in `docs/specs/README.md`.

## Command line

```sh
uv run btprinter scan
uv run btprinter status   # also shows battery voltage, estimated percent and label
uv run btprinter monitor  # show each status change (paper, lid, battery); Ctrl-C stops
uv run btprinter feed 64
uv run btprinter text "Hello" --size 32 --align center
echo "from stdin" | uv run btprinter text - --energy 16000
uv run btprinter md "# Title\n\nSome **bold** text"
uv run btprinter md --file notes.md --preview notes.png
uv run btprinter image photo.jpg --energy 16000
uv run btprinter image photo.jpg --gamma 1.6 --preview photo.png
uv run btprinter image photo.jpg --dither all --preview grid.png
uv run btprinter image photo.jpg --mode gray
uv run btprinter calibrate                       # energy strips 6000 to 16000
uv run btprinter calibrate --mode gray           # gray ramps at several energies
uv run btprinter calibrate --levels 8000,10000 --speed 32
```

Options for `text` and `md`:

| Option | Default | Description |
|---|---|---|
| `--energy` | 10000 | Heat energy. 8000 to 12000 tested good. Higher prints darker. |
| `--speed` | 32 | Print speed value. |
| `--size` | 24 | Font size in dots. |
| `--preview` | off | Save the rendered output to a PNG file. Nothing prints. |
| `--font` | bundled DejaVu Sans | `text` only. Path to a TrueType font. Overrides `--bold` and `--mono`. |
| `--bold` | off | `text` only. Use DejaVu Sans Bold (or DejaVu Sans Mono Bold with `--mono`). |
| `--mono` | off | `text` only. Use DejaVu Sans Mono. All characters have the same width, so columns line up. |
| `--align` | `left` | `left`, `center`, or `right`. |
| `--feed` | 80 | Lines to feed after the print. |

Options for `image` (also `--energy`, `--speed`, `--feed` and `--preview`):

| Option | Default | Description |
|---|---|---|
| `--gamma` | 1.3 | Midtone brightness. Above 1 prints lighter. Thermal dots spread on the paper, so prints come out darker than the preview. |
| `--sharpen` | 100 | Unsharp mask strength in percent. 0 turns it off. |
| `--no-rotate` | off | Do not turn landscape images. |
| `--mode` | `1bit` | `1bit`: black and white dots (see `--dither`). `gray`: 13 gray levels with a light dither. `gray-flat`: 13 gray levels, no dither. Gray uses energy 4715 unless `--energy` is set. |
| `--dither` | `stucki` | Dither method: `threshold`, `floyd-steinberg`, `floyd-steinberg-noise`, `pillow-floyd-steinberg`, `atkinson`, `jarvis`, `stucki`, `burkes`, `sierra`, `sierra-lite`, `bayer`, `blue-noise`, `halftone`, or `halftone6`. With `--preview`, `all` saves one image with the original and all methods in a grid. |

`--preview` shows the dots as they print, but turned back upright. `--gamma` and `--sharpen` apply to all methods.

Use `--address` to select one printer if more than one is near. Each command logs its progress (scan, connect, lines printed). Use `-v` to also log the replies from the printer, or `-q` to log errors only.

## Markdown

`btprinter md` and `Printer.print_markdown()` support this syntax:

| Syntax | Result |
|---|---|
| `# H1`, `## H2`, `### H3` | Bold headings at 2.0x, 1.6x, and 1.3x the base size. `####` and lower are bold at the base size. |
| `**bold**`, `*italic*`, `***both***` | Bold, italic (oblique), and bold italic. |
| `~~strike~~` | Strikethrough. |
| `` `code` `` | DejaVu Sans Mono. |
| `- item`, `1. item` | Bullet and numbered lists. Nested lists indent further. |
| ```` ``` ```` code blocks | Monospace at 0.9x size. Spaces and line breaks stay as written. |
| `> quote` | Indent with a bar on the left. |
| `---` | Full-width line. |
| `<!-- align: center -->` | Alignment (`left`, `center`, `right`) for all blocks after the comment. `--align` sets the start value. |
| `[text](url)` | Prints the link text only. |

Images, tables, and HTML do not print. Markdown always uses the bundled fonts, because it needs matching regular, bold, and italic files.

## Library

```python
import asyncio
from btprinter import Config, Printer

async def main():
    async with Printer(config=Config(energy=16000)) as printer:
        print(await printer.status())
        await printer.print_text("Hello", size=32)
        await printer.print_markdown("# Title\n\nSome **bold** text")

asyncio.run(main())
```

Sync helper:

```python
import btprinter
btprinter.print_text("Hello", config=btprinter.Config(energy=16000))
btprinter.print_image("photo.jpg", gamma=1.5)
```

## Images

`btprinter image` and `Printer.print_image()` print photos and pictures:

1. The image turns upright from its EXIF orientation.
2. If the image is wider than it is tall, it turns 90 degrees clockwise. The long side then runs along the paper, and the print uses the full width.
3. The image becomes grayscale, scales to 384 dots wide, and gets autocontrast, sharpening, and the gamma curve. Transparent areas become white.
4. Stucki error diffusion with serpentine scanning turns the gray levels into black and white dots. `--dither` selects a different method.

With `--mode gray`, step 4 is different. The printer prints real shades: each dot gets one of 13 levels (white, and the levels 4 to 15 of the printer's 16). A light Floyd-Steinberg dither spreads the rounding error between the levels. The data goes as LZO-compressed `CF` blocks of 10 lines (see `docs/specs/device-print-tests-x5h.md`, tests 7 and 8).

To compare all methods on public-domain test images in one HTML page, run:

```sh
uv run python scripts/dither_compare.py   # writes build/dither/index.html
```

## Errors during a print

The library checks the printer after each segment of a job:

- If the paper runs out or the lid opens, the job stops with "paper out or lid open". The printer drops the Bluetooth link when the lid opens, so the error can also be "connection lost".
- If the printer stops answering, a Bluetooth packet was probably lost. The library sends zero bytes to resync the printer, then stops the job with "lost data". The next job works without a printer restart.

## Scripts

- `scripts/dither_compare.py` writes an HTML page that compares all dither methods.
- `scripts/graycompare.py IMAGE` prints one image as 1-bit Stucki, gray flat, and gray with dither. `--preview PNG` saves the three side by side.

## Known limits

- Only one device can connect to the printer. Close the vendor app on your phone, or the connection drops.
- The printer sends no "job done" message. The library sends a status query after the job, and the printer answers it after it prints all data.

## Fonts

The package contains DejaVu Sans (Regular, Bold, Oblique, Bold Oblique) and DejaVu Sans Mono (Regular, Bold), version 2.37. The license is in `src/btprinter/fonts/LICENSE-DejaVu.txt`.

## Tests

```sh
uv run pytest
```
