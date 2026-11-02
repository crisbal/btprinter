# X5h printer specification

This file is the reference for the X5h thermal printer protocol, as the `btprinter` library uses it. It combines measurements on the real printer with the source code of other projects and of the vendor app.

Each fact has a mark:

- (measured): tested on the user printer. See the `device-*.md` files.
- (app): from the decompiled vendor app Tiny Print 1.3.87. See `sources/tinyprint-app-*.md`.
- (sources): from other open-source projects. See `sources/*.md`.

## Files

| File | Content |
|---|---|
| `device-scan-x5h.md` | BLE advertisement and GATT layout of the printer (measured) |
| `device-probe-x5h.md` | Replies to `A3`, `A8`, `BB`, `BA`, link stability, and the meaning of the `A3` bytes (measured) |
| `device-print-tests-x5h.md` | Tests 1 to 11: image format, energy, flow control, command order, `BF`, gray mode, resync, speed (measured) |
| `sources/tinyprint-app-protocol.md` | Vendor app: commands, job order, line encoding, transport |
| `sources/tinyprint-app-models.md` | Vendor app: the `X5h` model row and the darkness formula |
| `sources/tinyprint-app-status.md` | Vendor app: meaning of the `A3`, `A8`, and `BB` replies |
| `sources/cat-printer.md`, `kitty-printer.md`, `printable.md`, `tinyprint-x6h.md`, `parzivail-ble-thermal-printer.md` | Other projects for this printer family |
| `sources/tinyprints.md` | Not relevant: a web app and a wired ESC/POS printer |
| `FORMAT.md` | Common section layout of the `sources/` files |

## Device

| Item | Value |
|---|---|
| BLE name | `X5h-0000` (measured). The vendor app and the classic Bluetooth name show `X5h-14DB`. `14DB` matches the manufacturer id `0xDB14` in the advertisement. |
| Advertised service | `af30` (measured) |
| GATT service | `ae30` (measured) |
| Write characteristic | `ae01`, write without response (measured) |
| Notify characteristic | `ae02` (measured). `ae04`, `ae05`, and `ae3c` sent nothing. |
| Firmware | `3.0.49`, from the `A8` reply (measured) |
| Print head | 384 dots per line, 200 dpi, about 8 dots per mm (measured, app) |

Match the printer on the name prefix `X5h-` or on the service `af30`. The vendor app uses classic Bluetooth (RFCOMM) for this model (app). The library uses BLE, which works for all features.

## Frame format

```
51 78 | cmd | dir | len (uint16 LE) | payload | crc8 | FF
```

- `dir` is `00` from host to printer and `01` from printer to host (measured).
- `crc8`: polynomial `0x07`, initial value `0`, over the payload only (measured). Test value: CRC of `35` is `8B`.
- Replies use the same frame (measured).
- The X5h does not need the `12` prefix that some other models use (measured, app).

## Commands

| Cmd | Name | Payload | Use on the X5h |
|---|---|---|---|
| `A1` | Feed | uint16 LE, lines | Used (measured) |
| `A2` | Raw 1-bit line | 48 bytes | Used when `BF` would be longer (measured) |
| `A3` | Get state | `00` | Used. Reply: 3 bytes, see "Status" (measured) |
| `A4` | Quality | `31` to `35`. The app sends `33`. | Used, `33` (measured) |
| `A8` | Device info | `00` | Reply: `78 00 03` + firmware string + `00` (measured) |
| `AE` | Flow control, from the printer | `10` pause, `00` resume | Never sent over BLE (measured) |
| `AF` | Energy | uint16 LE | Used (measured) |
| `BB` | Device id | `00` | Reply: 6 zero bytes, "not activated" (measured, app) |
| `BD` | Speed | uint8 | Used: 32 for 1-bit, 40 for gray, 8 for feeds (measured) |
| `BE` | Print mode | `00` image, `01` text, `00 01` gray | Used: `00` for 1-bit, `00 01` for gray (measured) |
| `BF` | Run-length 1-bit line | 1 to 48 bytes | Used (measured) |
| `CF` | Gray block | raw length LE16, LZO length LE16, LZO1X data | Used for gray (measured) |
| `A0` | Retract | uint16 LE | Not used |
| `A6` | Lattice | 11 bytes | Not used. The app never sends it (app). |
| `A9` | Update device | `00` | Not used |
| `BA` | Battery | `00` | No reply (measured). The app never sends it (app). |
| `CE` | LZO block of 1-bit lines | like `CF` | Not used. LZO for 1-bit is off for the X5h (app). |

## Status (`A3` reply)

The payload has 3 bytes (measured):

| Byte | Meaning |
|---|---|
| 0 | Flags. See the table below. |
| 1 | Raw paper sensor value (likely). About 12 to 14 with paper, 26 to 27 without. The app ignores it on this model. |
| 2 | Battery voltage in 0.1 V units. For example `27` is 3.9 V. It rises at once when the charger is plugged in. |

Flags in byte 0:

| Bit | Meaning (app) | Seen on the X5h |
|---|---|---|
| `0x01` | No paper | Yes. Also set when the lid is open. |
| `0x02` | Lid open | Never |
| `0x04` | Overheat | Not tested |
| `0x08` | Low battery | Not tested |
| `0x10` | Charging | Never, also not with the USB cable in |
| `0x80` | Printing | Never |

The library treats bits `0x01` to `0x08` as errors. It shows the battery as volts, an estimated percentage, and a label (full, good, low, critical). The app shows 6 bars for 3.5 V to 4.0 V (app).

The printer drops the Bluetooth link for about 10 s when the lid opens or closes (measured).

## 1-bit print job

Order (measured, the same as the app apart from speed, energy, and the end feed):

1. `A3`. Check the flags.
2. `A4 33`, `AF <energy>`, `BE 00`, `BD 20` (speed 32).
3. One blank line, then one frame per line: `BF` if the run-length coded line has 48 bytes or less, else `A2`.
4. `BD 08`, `A1 <feed lines>`.
5. `A3`. The reply arrives when the printer has printed everything.

Use this order. With the Cat-Printer order (`A4 32`, `BD`, `AF`, `BE 01`, `A9`, lattice), the X5h applied the energy one job late (measured, test 5).

Line encoding:

- `A2`: 48 bytes. The leftmost dot is the low bit of the first byte. A 1 bit prints black (measured).
- `BF`: each byte is `black << 7 | run`, with a run of 1 to 127 dots, from left to right. An all-white line is `7F 7F 7F 03` (measured, app). Text jobs shrink to about 42 % of the `A2` size (measured).

Settings (measured):

| Setting | Value |
|---|---|
| Energy | 8000 to 12000 is good. Default 10000. Higher energy prints darker and slower. |
| Speed | 32 is the fastest and best. 10, 48, and 64 were slower or worse. |
| Mode | `BE 00`. `BE 01` prints fine detail lighter. |

The printer keeps the last energy, also across connections (measured). Send `AF` in every job.

The app uses speed 10 and energy 5000 (image) or 8000 (text), times a darkness factor from 0.55 to 1.45 (app).

## Gray print job

Order (measured, the same as the app apart from the block size and the end feed):

1. `A3`. Check the flags.
2. `A4 33`, `AF <energy>`, `BE 00 01`, `BD 28` (speed 40).
3. 16 blank lines, then the image, in `CF` blocks of 10 lines. Each `CF` block is followed by `BD 28`.
4. `BD 08`, `A1 <feed lines>`.
5. `A3`.

Gray data:

- 4 bits per dot, two dots per byte, 192 bytes per line. The left dot is in the low nibble. `0` is white, `F` is black (measured).
- At energy 4715, levels 1 to 3 print white. The library uses 13 levels: 0 and 4 to 15 (measured). The app uses 0 and 3 to 15 (app).
- `CF` data is LZO1X. A real compressor (`lzallright`) halves the data. A literal-only LZO stream also works (measured).
- Default gray energy: 4715 (app, measured).

## Flow control

The X5h sends no pause message over BLE, and it drops data when its buffer is full (measured, tests 4 and 8). The printed result then looks squashed or misses lines.

The X5h answers `A3` only after it prints all data before it (measured). The library uses this for flow control:

1. Split the job into segments. Each segment ends with `A3`.
2. Keep a limited number of segments unanswered.
3. Send the next segment when the reply to the oldest one arrives.

| Job | Segment | In flight | Write delay |
|---|---|---|---|
| 1-bit | 100 lines or 6000 bytes | 2 | 20 ms |
| Gray | 1 `CF` block (10 lines) | 6 (60 lines) | 20 ms |

Writes are at most 180 bytes, and at most the size that the write characteristic allows. The X5h buffer holds about 12 KB of raw gray data, but less than 15.5 KB (measured, test 8).

Print rates (measured): about 45 1-bit lines per second at speed 32, and about 28 gray lines per second at speed 40.

Lost packets: if one BLE packet is lost, the printer reads all later data as part of the broken frame and stops answering. 4000 zero bytes fill up that frame, and the printer answers again (measured, test 9). 8 ms between writes lost a packet once. 20 ms did not.

## Open questions

1. Can the X5h tell an open lid from missing paper? Byte 1 was `1a` with the lid open and `1b` without paper, but only one reading each exists.
2. Do higher gray energies make levels 1 to 3 visible? The calibration strip `btprinter calibrate --mode gray` can show this.
3. Do the overheat (`0x04`) and low battery (`0x08`) flags appear on the X5h?
4. What do the extra characteristics `ae03`, `ae04`, `ae05`, `ae10`, and the `ae3a` service do?
5. What do bytes 1 and 2 of the `A8` reply mean? The app reads byte 1 as a WiFi link state (app).

## History: source claims that the tests changed

| Claim | Source | Result on the X5h |
|---|---|---|
| The printer sends `AE` pause messages | Cat-Printer, kitty-printer, app | Never over BLE. Flow control uses `A3`. |
| Job order with `A9` and lattice frames | Cat-Printer, kitty-printer | Energy applies one job late. Use the app order. |
| Energy 16384 or 24000 | Cat-Printer, kitty-printer | Too dark. 8000 to 12000 at speed 32. |
| Gray: left dot in the high nibble | tinyprint-x6h | Blurry. The left dot is in the low nibble. |
| Gray: 20-line blocks | app | Stops over BLE. 10-line blocks work. |
| Bit `0x02` means lid open | kitty-printer, app | The X5h sets `0x01` for an open lid. |
