# btprinter

Python library and CLI for X5h-class Bluetooth thermal printers (BLE name `X5h-*`, 384 dots per line). The protocol description is in `docs/specs/README.md`.

## Command line

```sh
uv run btprinter scan
uv run btprinter status
uv run btprinter feed 64
uv run btprinter text "Hello" --size 32 --align center
echo "from stdin" | uv run btprinter text - --energy 16000
uv run btprinter md "# Title\n\nSome **bold** text"
uv run btprinter md --file notes.md --preview notes.png
```

Options for `text` and `md`:

| Option | Default | Description |
|---|---|---|
| `--energy` | 12000 | Heat energy. 16000 to 24000 prints darker. |
| `--speed` | 32 | Print speed value. |
| `--size` | 24 | Font size in dots. |
| `--preview` | off | Save the rendered output to a PNG file. Nothing prints. |
| `--font` | bundled DejaVu Sans | `text` only. Path to a TrueType font. Overrides `--bold` and `--mono`. |
| `--bold` | off | `text` only. Use DejaVu Sans Bold (or DejaVu Sans Mono Bold with `--mono`). |
| `--mono` | off | `text` only. Use DejaVu Sans Mono. All characters have the same width, so columns line up. |
| `--align` | `left` | `left`, `center`, or `right`. |
| `--feed` | 80 | Lines to feed after the print. |

Use `--address` to select one printer if more than one is near. Use `-v` to log the replies from the printer.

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
```

`Printer.print_image` is not implemented yet.

## Known limits

- Only one device can connect to the printer. Close the vendor app on your phone, or the connection drops.
- The printer sends no "job done" message. The library sends a status query after the job, and the printer answers it after it prints all data.

## Fonts

The package contains DejaVu Sans (Regular, Bold, Oblique, Bold Oblique) and DejaVu Sans Mono (Regular, Bold), version 2.37. The license is in `src/btprinter/fonts/LICENSE-DejaVu.txt`.

## Tests

```sh
uv run pytest
```
