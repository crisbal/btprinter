# X5h printer specification: combined view

This file combines the per-source specifications in this folder into one working specification for the X5h printer. Each per-source file follows `FORMAT.md`. When sources disagree, this file says so. Facts marked "measured" come from `device-scan-x5h.md`. All other facts come from source code or documents and need a print test.

## Source files

| File | Source | Value for X5h |
|---|---|---|
| `device-scan-x5h.md` | BLE scan of the real printer | High. Real advertisement and GATT layout. |
| `device-probe-x5h.md` | Query probe of the real printer | High. Real replies to `A3`, `A8`, `BB`. |
| `device-print-tests-x5h.md` | Print tests on the real printer | High. Confirmed image format and energy values. |
| `sources/parzivail-ble-thermal-printer.md` | parzivail article, gist with the Tiny Print model table | High. Only source with an `X5h-` model row. |
| `sources/cat-printer.md` | NaitLee/Cat-Printer (Python, bleak) | High. Full command set and print sequence. |
| `sources/kitty-printer.md` | NaitLee/kitty-printer (TypeScript, Web Bluetooth) | High. Status bits and scan on `af30`. |
| `sources/printable.md` | cicloid/printable (Rust) | Medium. Timing data for X6h. Also documents an unrelated LX-D02 protocol. |
| `sources/tinyprint-x6h.md` | nazarovmi/tinyprint-x6h (Python) | Medium. Only source with LZO compressed lines (`CF`). |
| `sources/tinyprints.md` | StefanAvra/tinyprints and tinyprints-printer | None. Web app and a wired ESC/POS printer. |
| `sources/tinyprint-app-protocol.md` | Vendor app Tiny Print 1.3.87, decompiled | High. All commands, job order, `BF` run-length lines, transport. |
| `sources/tinyprint-app-models.md` | Vendor app Tiny Print 1.3.87, decompiled | High. The `X5h` model row and the darkness-to-energy formula. |
| `sources/tinyprint-app-status.md` | Vendor app Tiny Print 1.3.87, decompiled | High. Meaning of the `A3`, `A8`, and `BB` replies. |

## Device identity (measured)

- The BLE name is `X5h-0000`. The value `14DB` comes from the manufacturer company id `0xDB14`.
- The advertisement contains service UUID `af30`.
- The GATT service is `ae30`. Write commands to `ae01` (write without response). Notifications arrive on `ae02`.
- The MTU on macOS is 185, so one write can carry 182 bytes.
- Match the printer on the name prefix `X5h-` or on service `af30`. Do not match on `X5h-14DB`.

The model table in the parzivail gist gives these values for `X5h-`: 384 dots per line, 200 dpi, `imgMTU` 180, `newCompress` true, gray print supported, energy about 5000. The X5h row is identical to the X6h row. The paper is 58 mm wide on this class of printer, but no source states the width for X5h.

## Frame format

All sources agree on this frame:

```
51 78 | cmd | dir | len (uint16 LE) | payload | crc8 | FF
```

- `dir` is `00` for host to printer and `01` for printer to host.
- `crc8` uses polynomial `0x07` and initial value `0`. It covers the payload only. The full table is in `cat-printer.md` and `kitty-printer.md`. Test value: CRC of `35` is `8B`.
- Some models (GB03) send `12` before `51 78`. No source says that X5h needs it.

## Commands

| Cmd | Name | Payload | Note |
|---|---|---|---|
| `A1` | Feed paper | uint16 LE, lines | |
| `A0` | Retract paper | uint16 LE, lines | kitty-printer only |
| `A2` | Bitmap line | 48 bytes, 1 bit per dot | Uncompressed |
| `A3` | Get state | `00` | Reply format is not documented |
| `A4` | Quality or DPI | `31`..`35`, sources use `32` or `33` | |
| `A6` | Lattice start and end | 11 fixed bytes each | Patterns are in `cat-printer.md` |
| `A8` | Device info | `00` | |
| `A9` | Update device | `00` | |
| `AE` | Flow control (from printer) | `10` pause, `00` resume | The X5h never sends it. Use `A3` for flow control. |
| `AF` | Energy | uint16 LE | See "Energy" |
| `BD` | Speed | uint8 | 32 for images, 8 for feeds |
| `BE` | Apply energy | `01` | |
| `CF` | Compressed line block | raw len LE16, comp len LE16, LZO1X-1 data | tinyprint-x6h only, 4-bit gray |

## Image data

Two formats exist:

1. 1 bit per dot, command `A2`. Each line is 48 bytes (384 dots). The leftmost dot is the low bit of each byte. A 1 bit prints black. Cat-Printer, kitty-printer, printable, and parzivail use this format.
2. 4 bits per dot, command `CF`. Each byte holds two dots. On the X5h, the left dot is in the low nibble (measured). tinyprint-x6h puts it in the high nibble. `F` is black. Blocks of 20 lines are LZO compressed. tinyprint-x6h uses this format on X6h. The `newCompress` and gray print flags for X5h suggest that the X5h also accepts it.

Format 1 works on the user printer (measured). The library uses format 1. Format 2 also works (measured, `device-print-tests-x5h.md` test 7): the left dot is in the low nibble, and levels 1 to 3 print white at energy 4715. LZO blocks can hold the raw bytes as one literal run, so no LZO library is needed. Send one blank line first (parzivail, printable).

## Print sequence (library, from the vendor app)

1. Connect and subscribe to notifications on `ae02`.
2. Send `A3` and check byte 0 of the reply (paper).
3. Send `A4 33` (quality), `AF` (energy), `BE 00` (mode), `BD` (speed).
4. Send one blank line, then one line frame per line: `BF` (run-length) if it is 48 bytes or less, else `A2`.
5. Send `BD 08` and `A1` (feed).
6. Send `A3` and wait for the reply. The reply arrives when the printer finished.

Use this order. With the older order below, the X5h applied the energy one job late (measured, `device-print-tests-x5h.md` test 5).

## Print sequence (Cat-Printer and kitty-printer)

1. Connect and subscribe to notifications on `ae02`.
2. Send `A3` (get state).
3. Send `A4` with `32` (quality).
4. Send `BD` with `32` (speed).
5. Send `AF` with the energy value.
6. Send `BE` with `01` (apply energy).
7. Send `A9` (update device).
8. Send `A6` with the lattice start pattern.
9. Send one `A2` per image line. Use `A1` for runs of blank lines.
10. Send `A6` with the lattice end pattern.
11. Send `BD` with `8`, then `A1` with the feed length.
12. Send `A3`, wait, then disconnect.

## Flow control and timing

- Write in chunks of at most 182 bytes on this printer. The library uses 180 bytes with a 20 ms delay.
- The sources say that the printer sends `51 78 AE 01 01 00 10 70 FF` (pause) and `51 78 AE 01 01 00 00 00 FF` (resume). The X5h never sent these messages (measured). When its buffer is full, it drops print lines, and the print looks squashed.
- The X5h answers `A3` only after it prints all data before it (measured). The library uses this for flow control: it sends the job in segments of about 6000 bytes, ends each segment with `A3`, and keeps at most two segments unanswered. See `device-print-tests-x5h.md`, test 4.
- The printer prints about 36 lines per second at speed 32.
- The final `A3` reply also tells the host that the job is done.

## Status

kitty-printer reads byte 6 of notifications on `ae02`:

| Bit | Meaning |
|---|---|
| `0x01` | Paper out |
| `0x02` | Cover open |
| `0x04` | Overheat |
| `0x08` | Low power |
| `0x10` | Pause |
| `0x80` | Busy |

No source documents battery level or the reply format of `A3` and `A8`.

Measured on the X5h (`device-probe-x5h.md`), the `A3` reply payload has 3 bytes:

| Byte | Meaning |
|---|---|
| 0 | Flags. `0x01` = no paper detected, also set when the lid is open. Other bits never appeared. |
| 1 | Raw paper sensor value (likely). About 12-14 with paper, 26-27 without. |
| 2 | Battery voltage in 0.1 V units (very likely). For example `28` = 4.0 V. It rises at once when the charger is plugged in. |

The library turns the voltage into an estimated percentage with a piecewise linear lithium curve (3.0 V = 0 %, 3.5 V = 10 %, 3.7 V = 40 %, 4.0 V = 80 %, 4.2 V = 100 %). The label is "full" from 90 %, "good" from 40 %, "low" from 15 %, else "critical". The value is only an estimate and reads high while charging. `print_lines` logs a warning when the label is low or critical.

The printer drops the link for about 10 s when the lid opens or closes.

## Energy

The sources disagree:

- Cat-Printer uses `0x4000` (16384).
- kitty-printer and printable use 24000.
- The Tiny Print table gives about 5000 for X5h and X6h.

Measured on the user printer with the vendor app order (`device-print-tests-x5h.md`, test 5): 8000 to 12000 is good at speed 10 and at speed 32. The library default is 10000 at speed 32. The earlier ratings (12000 to 24000) were wrong, because the energy then applied one job late. The energy must be a configuration value. High energy can overheat the print head.

## Vendor app findings (Tiny Print 1.3.87)

The decompiled vendor app confirms the frame, the CRC-8, and most commands. Details are in `sources/tinyprint-app-*.md`. The facts below are new or differ from the other sources.

Transport:

- The app's `X5h` row has `useSPP=true`. The app talks to the X5h over classic Bluetooth (RFCOMM serial link), not BLE. The same frames go over both links.
- This likely explains the two names. Classic Bluetooth shows the printer as `X5h-14DB`, and BLE shows it as `X5h-0000` (guess).
- The app handles `AE` pause and resume, but the X5h never sent them over BLE (measured). The printer possibly sends them only over the classic link (guess).
- The app never waits for an `A3` reply. It treats a job as done when the last byte is written.

Model row for `X5h` (identical to `X6h`):

| Field | Value |
|---|---|
| Image / text speed (`BD`) | 10 |
| Gray image speed (`BD`) | 40 |
| Image / text / gray energy (`AF`) | 5000 / 8000 / 4715 |
| Chunk size, interval | 180 bytes, 4 ms |
| Width, dpi | 384 dots, 200 |
| Quality (`A4`) | always `33` |

Darkness: the app has a slider from 1 to 7, default 4. The energy is `base × (1 + (level − 4) × 0.15)`, so the highest value is 11600 for text. Our measured best values (16000 to 24000 at speed 32) are higher. The speed values differ too (10 against 32), so the two sets of numbers are not directly comparable.

Commands and lines:

- `BE` selects the mode: `00` image, `01` text, `00 01` gray. On the X5h, `BE 01` prints fine detail lighter than `BE 00` at the same energy (measured, test 11). The library uses `00`.
- `BF` is a run-length coded 1-bit line. Each byte is `pixel << 7 | run`, with a run of 1 to 127 dots, from left to right. The app uses `BF` when the result is 48 bytes or less, and `A2` otherwise.
- `CF` is a 4-bit gray block of 20 lines, LZO compressed. The left dot is in the low nibble, and `F` is black. The gray job uses `BE 00 01` and speed 40.
- The lattice frames (`A6`) are never sent.
- 1-bit job order: `A4 33`, `AF`, `BE`, `BD 0A`, lines, `BD 19`, `A1 30 00` twice, `A3`.

Status (`A3` reply, byte 0 flags as the app reads them):

| Bit | App meaning | Seen on the X5h |
|---|---|---|
| `0x01` | No paper | Yes, also when the lid is open |
| `0x02` | Lid open | No |
| `0x04` | Overheat | Not tested |
| `0x08` | Low battery | Not tested |
| `0x10` | Charging | No, also not with the USB cable in |
| `0x80` | Printing | Not seen |

- Byte 2 is the battery level. The app shows 6 bars for raw values `0x23` to `0x28`, which matches our 0.1 V reading (3.5 V to 4.0 V).
- Byte 1 is ignored on label-capable models such as the X5h.
- `A8` reply: byte 0 (`0x78`) is a device type id, and byte 1 is a WiFi link state. The rest is the firmware version. The app waits for this reply after a connect before it prints.
- `BB` reply: an activation code. All zeros means "not activated".
- `BA`: the app never sends it.

## Open questions for the library

1. Answered: the X5h accepts uncompressed `A2` lines.
2. Answered: energy 8000 to 12000. The default is 10000.
3. What do the unknown bytes in the `A3` and `A8` replies mean (see `device-probe-x5h.md`)? Where is the battery level?
4. What do the extra characteristics `ae03`, `ae04`, `ae05`, `ae10`, and the `ae3a` service do?
5. Does the X5h need the `12` prefix or the lattice commands?
