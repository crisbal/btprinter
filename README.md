# btprinter

Python library and CLI for X5h-class Bluetooth thermal printers (BLE name `X5h-*`, 384 dots per line). The protocol description is in `docs/specs/README.md`.

## Command line

```sh
uv run btprinter scan
uv run btprinter status
uv run btprinter feed 64
uv run btprinter text "Hello" --size 32 --align center
echo "from stdin" | uv run btprinter text - --energy 16000
```

Options for `text`:

| Option | Default | Description |
|---|---|---|
| `--energy` | 12000 | Heat energy. 16000 to 24000 prints darker. |
| `--speed` | 32 | Print speed value. |
| `--size` | 24 | Font size in dots. |
| `--font` | Helvetica, Arial, or DejaVu Sans (first found) | Path to a TrueType font. |
| `--align` | `left` | `left`, `center`, or `right`. |
| `--feed` | 80 | Lines to feed after the print. |

Use `--address` to select one printer if more than one is near. Use `-v` to log the replies from the printer.

## Library

```python
import asyncio
from btprinter import Config, Printer

async def main():
    async with Printer(config=Config(energy=16000)) as printer:
        print(await printer.status())
        await printer.print_text("Hello", size=32)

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

## Tests

```sh
uv run pytest
```
