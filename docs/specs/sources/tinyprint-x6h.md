# Spec: tinyprint-x6h

All paths are relative to `repos/tinyprint-x6h`.
The repo is tiny (about 285 lines). It was read in full. No code was run.

## 1. Source

- Name: tinyprint-x6h, by Maksim Nazarov (`pyproject.toml:9`, `LICENSE:3`).
- URL: https://github.com/nazarovmi/tinyprint-x6h (`pyproject.toml:17`).
- Language: Python >= 3.8 (`pyproject.toml:6`). Note: `printer.py:32` uses `str | None`, which needs Python 3.10+.
- Dependencies: `bleak ~= 0.22.0`, `python-lzo ~= 1.15` (`pyproject.toml:11-14`).
- License: MIT (`LICENSE:1`, `pyproject.toml:7`).
- Last commit: 2025-04-22 (one author date, `git log -1`). Version 0.1.0 (`__init__.py:5`).
- Purpose: Python BLE API for the X6h thermal printer, "compatible with the TinyPrint app" (`README.md:3`, `pyproject.toml:4`).
- Files: `tinyprint_x6h/printer.py` (BLE), `protocol.py` (frames, image), `encoding.py` (CRC-8), `examples/print_pattern.py`.

## 2. Supported printers

- Only the X6h is named (`README.md:3`).
- Name filter: advertised name starts with `x6h-` or `X6h-` (`printer.py:10`, `printer.py:25`). The check is case-sensitive, only these two spellings.
- Paper width: not stated. Print width is 384 dots per line (`protocol.py:6`, `README.md:27`).
- DPI: not stated. (A 384-dot head is normally 203 DPI on 48 mm of print width, but this is not in the source.)
- No model list, no other models, no X5h mention anywhere in the repo.

## 3. Connection

- Transport: BLE GATT via `bleak` (`printer.py:2`).
- Discovery: `BleakScanner.discover(timeout=5.0)`, first device whose name matches the prefix (`printer.py:19-27`). A fixed address can be passed instead (`README.md:18`, `printer.py:33-34`).
- Service UUID: not used. The library never looks at services.
- Write characteristic: `0000ae01-0000-1000-8000-00805f9b34fb` (`printer.py:11`).
- Notify characteristic: none used. The library never subscribes (no `start_notify` call in repo). In other known firmware of this family the notify characteristic is `0000ae02-...`, but this source does not say so (see section 13).
- Write type: without response, `response=False` (`printer.py:69`).
- MTU: not negotiated, not read.
- Chunk size: 20 bytes (`PACKET_SIZE = 20`, `printer.py:14`). The whole command stream is cut into 20-byte slices, with no regard to frame boundaries (`printer.py:66-67`).
- Inter-chunk delay: 4 ms (`PACKET_DELAY = 4 / 1000`, `printer.py:15`, `printer.py:70`).
- Connect retries: 3 attempts, 1.0 s apart (`printer.py:12-13`, `printer.py:37-47`). Note: a failed `BleakClient` is not disconnected before retry.

## 4. Packet format

Built in `protocol.py:10-18`.

| Offset | Size | Field | Value |
|---|---|---|---|
| 0 | 2 | Header | `51 78` |
| 2 | 1 | Command id | see section 5 |
| 3 | 1 | Direction/type | `00` always (host to printer) |
| 4 | 2 | Payload length | uint16 little-endian (`struct.pack('<H')`, `protocol.py:13`) |
| 6 | N | Payload | command specific |
| 6+N | 1 | Checksum | CRC-8 over the payload only |
| 7+N | 1 | Footer | `FF` |

- The checksum covers payload bytes only: `crc8(command, 6, len(payload))` (`protocol.py:15`). Header, id, type and length are not covered.
- Algorithm (`encoding.py:20-24`): `crc = 0; for each byte: crc = TABLE[(crc ^ byte) & 0xFF]`. Initial value 0, no final XOR. The table is the standard CRC-8 table for polynomial 0x07 (entry 1 = 0x07).
- Table (`encoding.py:1-18`), 16 values per row, row k = indices 16k..16k+15:

```
00 07 0e 09 1c 1b 12 15 38 3f 36 31 24 23 2a 2d
70 77 7e 79 6c 6b 62 65 48 4f 46 41 54 53 5a 5d
e0 e7 ee e9 fc fb f2 f5 d8 df d6 d1 c4 c3 ca cd
90 97 9e 99 8c 8b 82 85 a8 af a6 a1 b4 b3 ba bd
c7 c0 c9 ce db dc d5 d2 ff f8 f1 f6 e3 e4 ed ea
b7 b0 b9 be ab ac a5 a2 8f 88 81 86 93 94 9d 9a
27 20 29 2e 3b 3c 35 32 1f 18 11 16 03 04 0d 0a
57 50 59 5e 4b 4c 45 42 6f 68 61 66 73 74 7d 7a
89 8e 87 80 95 92 9b 9c b1 b6 bf b8 ad aa a3 a4
f9 fe f7 f0 e5 e2 eb ec c1 c6 cf c8 dd da d3 d4
69 6e 67 60 75 72 7b 7c 51 56 5f 58 4d 4a 43 44
19 1e 17 10 05 02 0b 0c 21 26 2f 28 3d 3a 33 34
4e 49 40 47 52 55 5c 5b 76 71 78 7f 6a 6d 64 63
3e 39 30 37 22 25 2c 2b 06 01 08 0f 1a 1d 14 13
ae a9 a0 a7 b2 b5 bc bb 96 91 98 9f 8a 8d 84 83
de d9 d0 d7 c2 c5 cc cb e6 e1 e8 ef fa fd f4 f3
```

## 5. Command reference

Only two commands are known to this source.

| Name | Id | Payload | Description | Response |
|---|---|---|---|---|
| Feed paper | `A1` | uint16 LE: number of lines (`protocol.py:20-24`) | Advances paper. Sent once after the image with 64 lines (`GAP_LINES`, `protocol.py:8`, `protocol.py:65`). | None read |
| Print lines | `CF` | uint16 LE raw length, uint16 LE compressed length, then LZO data (`protocol.py:26-32`) | Prints one block of 4-bit pixel data (20 lines). | None read |

Not covered by this source: energy/heat, speed, status query, battery, device info, quality, lattice, paper type, and any other command ids. The library never sends a start, end or setup command.

## 6. Image pipeline

Input is not an image file. The caller gives raw bytes: one byte per pixel, 384 pixels per row (`README.md:27`, `protocol.py:38-39`). The length must be a multiple of 384 or `ValueError` is raised. Resizing, grayscale conversion and dithering are the caller's job. The example builds a checkered gradient (`examples/print_pattern.py:9-21`).

Steps in `create_print_lines_commands` (`protocol.py:34-58`):
1. Polarity: 0x00 is white, 0xF0/0xFF is black (`README.md:27`). So higher value = darker.
2. Depth: only the upper 4 bits are used, `byte >> 4`, giving 16 gray levels (`protocol.py:54`). Grayscale is native, so no dithering is needed in the printer path.
3. Packing: two pixels per byte. First pixel in the high nibble, second in the low nibble: `(p0 >> 4) << 4 | (p1 >> 4)` (`protocol.py:54`). Odd tail is padded with 0 (`protocol.py:53`).
4. Bytes per line: 384 / 2 = 192.
5. Padding: one blank line (384 zero bytes) is put in front of the data "to prevent print artifacts like dark lines at the start" (`protocol.py:41-42`).
6. Blocks: 20 lines per block (`BLOCK_LINES = 20`, `protocol.py:7`), so 384 * 20 = 7680 pixels = 3840 packed bytes per block.
7. Compression: `lzo.compress(data, 1, False)` (`protocol.py:28`). This is LZO1X-1 (level 1) with no header (`False` = no header). Payload = `<HH` raw length, compressed length, then the data (`protocol.py:30`). This is not run-length encoding.
8. Each block becomes one `CF` frame. A final `A1` feed frame follows (`protocol.py:60-67`).

Bug in padding logic (found by reading, not by running): the loop iterates `range(0, total_len, block_len)` over `prepared`, which is one line longer than `data`. Block slices are taken from `prepared`, so the whole image is shifted down one line. When the line count is an exact multiple of 20, the last real line is cut off. When it is not a multiple, the shorter last block takes all remaining bytes and nothing is lost. (`protocol.py:42`, `protocol.py:45-47`.)

## 7. Print sequence

Per job (`printer.py:56-72`):
1. `connect()`: scan (or use address), `BleakClient(address).connect()`, up to 3 tries (`printer.py:32-50`).
2. Check `client.is_connected` (`printer.py:57`).
3. Build the whole byte stream: all `CF` frames in order, then one `A1` frame with 64 lines (`protocol.py:60-67`).
4. Write the stream in 20-byte chunks to `ae01`, without response, sleeping 4 ms after each (`printer.py:66-70`).
5. Log "Print job completed" right after the last write (`printer.py:72`). There is no wait for the printer.
6. `disconnect()` (`printer.py:52-54`).

- No setup command, no start/end command, no energy or speed command.
- No flow control: no pause/resume notifications are read. Only the 4 ms delay paces the data.
- Job done: the library does not know. It assumes done after the last write. Disconnecting immediately may cut the job if the printer still has buffered data (an inference, not tested in the source).

## 8. Printer status and notifications

Not covered by this source. No notify subscription, no status parsing.

## 9. Settings

Not covered by this source. Fixed values only:
- Block height 20 lines (`protocol.py:7`).
- Trailing feed 64 lines (`protocol.py:8`).
- Width 384 (`protocol.py:6`).
- Printer defaults for heat and speed are used because none are sent.

## 10. Model differences and quirks

- Only X6h. No per-model handling.
- Name prefix check is case-sensitive and requires the dash (`printer.py:10`). A name like "X5h-14DB" would not match this prefix list.
- `python-lzo` is a C extension. It must compile or have a wheel (`pyproject.toml:13`). Raw LZO1X-1 compression is needed. A pure Python replacement would need a compressor or another encoder the printer accepts (the printer needs a valid LZO1X stream; an uncompressed-literal LZO stream may be an option, but this is untested here).
- Compressed length and raw length fields are 16-bit (`protocol.py:30`). A 3840-byte block fits.
- The line shift / last-line bug is described in section 6.
- 20-byte chunks and 4 ms delay are the only timing rules (`printer.py:14-15`).

## 11. Example byte sequences

Computed by hand from the code (not captured from a printer).

Feed 64 lines (`create_feed_paper_command(64)`): payload `40 00`. CRC: T[0x40] = 0xC7, then T[0xC7 ^ 0x00] = T[0xC7] = 0x5B.

```
51 78 a1 00 02 00 40 00 5b ff
```

Print frame layout for one block:

```
51 78 cf 00 <len_lo> <len_hi> <raw_len LE 2B> <comp_len LE 2B> <LZO data> <crc8 of payload> ff
```

Here raw_len for a full block is 3840 = `00 0f` in little-endian. The LZO bytes are not reproduced here because they need the library.

## 12. Relevance to X5h

- The "X5h-14DB" name does not match `x6h-`/`X6h-`. Use a custom name filter (for example prefix `X5h-`) or connect by address.
- Likely same GATT layout: write to `0000ae01-0000-1000-8000-00805f9b34fb` without response. Confirm on the X5h with a GATT dump (the source did not test X5h).
- 384 dots per row is the known width here. A plausible X5h value, but unconfirmed.
- Frame format `51 78 | id | 00 | len LE | payload | CRC-8 (poly 0x07, payload only) | FF` can be reused as is. It matches the common family frame, but the source covers only two commands.
- Image path to reuse: 4-bit gray (0xF = black), two pixels per byte high nibble first, 20 lines per block, LZO1X-1 raw, `CF` command, then `A1` feed. This may differ on the X5h (some models use 1-bit data); check.
- Send in 20-byte chunks with a 4 ms delay as a safe default. Larger chunks (up to MTU - 3) may work but are untested here.
- No status, battery or paper-out handling is available from this source. For these features a second source is needed.

## 13. Open questions

- Notify characteristic and status frame layout are not covered. Is it `ae02`? Is there a service UUID (`ae30`)? The source does not say.
- Does the X6h need any start/energy/speed command? The library sends none, so default heat is used.
- Why `lzo.compress(data, 1, False)`? Is a raw/uncompressed stream accepted by the printer? Unknown.
- Does the printer reply to `CF` or `A1`? Unknown (never read).
- Is the X5h the same as the X6h for width, gray depth, and compression? Unknown.
- Paper width, DPI and print head size are not stated.
- Whether the one-line pad is a real hardware need or the author's workaround is unclear. The last-line loss for exact multiples of 20 lines looks unintended.
