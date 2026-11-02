# Cat-Printer specification

All paths are relative to `repos/Cat-Printer`.
Line numbers refer to the cloned commit.

## 1. Source

- Name: Cat-Printer by NaitLee.
- URL: https://github.com/NaitLee/Cat-Printer
- Language: Python 3 (core, `bleak` for BLE), plus JavaScript web UI and AssemblyScript (`wasm/image.ts`).
- License: GPL-3.0-or-later for the app (`printer.py:6`, `LICENSE`). `printer_lib/commander.py` and `printer_lib/models.py` are CC0-1.0 (`commander.py:4-5`, `models.py:4-5`).
- Version: 0.6.3.0 (`version`).
- Last commit date: Sat Jul 25 11:13:19 2026 +0800 (from `git log -1`).
- Purpose: drive cheap Bluetooth thermal "cat" printers from desktop, web UI, CLI, or Android (`README.md:7`).
- The README says the author no longer actively maintains it (`README.md:5`).
- Core files: `printer.py` (driver), `printer_lib/commander.py` (binary commands), `printer_lib/models.py` (models), `server.py` and `www/` (web UI).

## 2. Supported printers

- Model list in code: `_ZZ00 GB01 GB02 GB03 GT01 MX05 MX06 MX08 MX09 MX10 MX11 PD01 YT01 SC03h MXTP` (`printer_lib/models.py:48`).
- `_ZZ00` is the default fallback model (`printer.py:349`).
- README list: `GB01, GB02, GB03, GT01, YT01, MX05, MX06, MX08, MX10, MXTP` (`README.md:13`).
- Names are BLE advertised name prefixes. `isValidModel` uses `name.startswith(model)` (`models.py:19-20`).
- `ModelRegistry.get` tries an exact key, then the longest prefix key, then the default (`models.py:22-44`). Example in the comment: `MXTP-01` maps to `MXTP`.
- Paper width: every model uses the default `paper_width = 384` dots (`models.py:15`). No per-model override exists.
- Print head width: 384 dots = 48 bytes per line.
- DPI: not stated as a number. The code sends a "set dpi as 200" command (`commander.py:113-115`, payload 50). 384 dots at 200 DPI would be about 48 mm. This is an inference.
- Web UI canvas is 384 px wide (`www/index.html:137-138`).
- Model flags (`models.py:8-17`, `51-58`):
  - `is_new_kind = True` only for `GB03` (`models.py:52-53`). It means a new start command and compressed data support.
  - `problem_feeding = True` for `MX05 MX06 MX08 MX09 MX10` (`models.py:57-58`).
- Not covered by this source: X5h, X5h-14DB. Paper width in mm per model is not given.

## 3. Connection

- Transport: BLE GATT, through the `bleak` library (`printer.py:75-76`). Not classic RFCOMM.
- Discovery: `BleakScanner.discover(scan_time)`, then filter by `isValidModel(device.name)` (`printer.py:389-391`).
- Scan time: default 4.0 s (`printer.py:276`). Server default config is 2.0 s on posix/Android (`server.py:184-185`).
- `scan(everything=True)` returns all BLE devices without the name filter (`printer.py:371-373`). The CLI flag is `-u/--unknown` (`printer.py:681-682`, `746`).
- Identifier format is `Model[,MAC]`. On macOS use the UUID instead of a MAC (`printer.py:361-367`).
- Connect timeout: 5.0 s (`printer.py:278`, `357`).
- Service UUID: not used. The code never references a service UUID. Characteristics are addressed by UUID only.
- Write characteristic (TX): `0000ae01-0000-1000-8000-00805f9b34fb` (`printer.py:295`).
- Notify characteristic (RX): `0000ae02-0000-1000-8000-00805f9b34fb` (`printer.py:296`).
- After connect, the driver calls `start_notify(rx_characteristic, notify)` (`printer.py:356-359`).
- Write type: `write_gatt_char(tx, chunk)` with no `response` argument (`printer.py:426-429`). The code does not choose with or without response. The bleak default depends on the bleak version.
- MTU / chunk size: `mtu = 200` bytes (`printer.py:293`). Data is sent in chunks of 200 bytes (`printer.py:423`). This is a fixed constant. The real ATT MTU is not negotiated or read.
- Delay: `asyncio.sleep(0.02)` after each chunk (`printer.py:428`).
- Model chosen on connect: `Models.get(name, Models['_ZZ00'])` (`printer.py:349`). Unknown names fall back to a 384 dot model with no flags.
- Disconnect: `stop_notify` then `disconnect` (`printer.py:575-578`).

## 4. Packet format

Built by `make_command` (`commander.py:78-86`):

```
51 78 | CMD | 00 | LEN | 00 | PAYLOAD (LEN bytes) | CRC8(PAYLOAD) | FF
```

- Bytes 0-1: header `0x51 0x78`.
- Byte 2: command id.
- Byte 3: `0x00`. Direction or type. The code always sends 0x00.
- Bytes 4-5: payload length, 2 bytes, little endian. The code writes `[payload_size, 0x00]`. The size limit is 255 (`commander.py:82-83`).
- Payload: `LEN` bytes.
- Checksum: CRC-8 over the payload only (not the header, id or length). Polynomial 0x07, init 0, no reflection, no final xor (`commander.py:35-40`). This matches the table below.
- Footer: `0xff`.
- Multi-byte integers in payloads are little endian. `int_to_bytes` defaults to `big_endian=False` (`commander.py:48-64`).
- `int_to_bytes` clamps values above the maximum to the maximum (`commander.py:54-55`).
- The `prefix` and `suffix` arguments of `make_command` are unused by callers.

CRC-8 table (`commander.py:10-33`), 256 entries, index 0 first:

```
0x00, 0x07, 0x0e, 0x09, 0x1c, 0x1b, 0x12, 0x15, 0x38, 0x3f, 0x36, 0x31,
0x24, 0x23, 0x2a, 0x2d, 0x70, 0x77, 0x7e, 0x79, 0x6c, 0x6b, 0x62, 0x65,
0x48, 0x4f, 0x46, 0x41, 0x54, 0x53, 0x5a, 0x5d, 0xe0, 0xe7, 0xee, 0xe9,
0xfc, 0xfb, 0xf2, 0xf5, 0xd8, 0xdf, 0xd6, 0xd1, 0xc4, 0xc3, 0xca, 0xcd,
0x90, 0x97, 0x9e, 0x99, 0x8c, 0x8b, 0x82, 0x85, 0xa8, 0xaf, 0xa6, 0xa1,
0xb4, 0xb3, 0xba, 0xbd, 0xc7, 0xc0, 0xc9, 0xce, 0xdb, 0xdc, 0xd5, 0xd2,
0xff, 0xf8, 0xf1, 0xf6, 0xe3, 0xe4, 0xed, 0xea, 0xb7, 0xb0, 0xb9, 0xbe,
0xab, 0xac, 0xa5, 0xa2, 0x8f, 0x88, 0x81, 0x86, 0x93, 0x94, 0x9d, 0x9a,
0x27, 0x20, 0x29, 0x2e, 0x3b, 0x3c, 0x35, 0x32, 0x1f, 0x18, 0x11, 0x16,
0x03, 0x04, 0x0d, 0x0a, 0x57, 0x50, 0x59, 0x5e, 0x4b, 0x4c, 0x45, 0x42,
0x6f, 0x68, 0x61, 0x66, 0x73, 0x74, 0x7d, 0x7a, 0x89, 0x8e, 0x87, 0x80,
0x95, 0x92, 0x9b, 0x9c, 0xb1, 0xb6, 0xbf, 0xb8, 0xad, 0xaa, 0xa3, 0xa4,
0xf9, 0xfe, 0xf7, 0xf0, 0xe5, 0xe2, 0xeb, 0xec, 0xc1, 0xc6, 0xcf, 0xc8,
0xdd, 0xda, 0xd3, 0xd4, 0x69, 0x6e, 0x67, 0x60, 0x75, 0x72, 0x7b, 0x7c,
0x51, 0x56, 0x5f, 0x58, 0x4d, 0x4a, 0x43, 0x44, 0x19, 0x1e, 0x17, 0x10,
0x05, 0x02, 0x0b, 0x0c, 0x21, 0x26, 0x2f, 0x28, 0x3d, 0x3a, 0x33, 0x34,
0x4e, 0x49, 0x40, 0x47, 0x52, 0x55, 0x5c, 0x5b, 0x76, 0x71, 0x78, 0x7f,
0x6a, 0x6d, 0x64, 0x63, 0x3e, 0x39, 0x30, 0x37, 0x22, 0x25, 0x2c, 0x2b,
0x06, 0x01, 0x08, 0x0f, 0x1a, 0x1d, 0x14, 0x13, 0xae, 0xa9, 0xa0, 0xa7,
0xb2, 0xb5, 0xbc, 0xbb, 0x96, 0x91, 0x98, 0x9f, 0x8a, 0x8d, 0x84, 0x83,
0xde, 0xd9, 0xd0, 0xd7, 0xc2, 0xc5, 0xcc, 0xcb, 0xe6, 0xe1, 0xe8, 0xef,
0xfa, 0xfd, 0xf4, 0xf3
```

Code:

```python
def crc8(data):
    crc = 0
    for byte in data:
        crc = crc8_table[(crc ^ byte) & 0xff]
    return crc & 0xff
```

Bit reversal helper (`commander.py:42-46`): reverses the bits inside one byte.

## 5. Command reference

All frames use the format of section 4 unless noted. Source: `commander.py`.

| Name | Cmd id | Payload | Description | Response |
|---|---|---|---|---|
| start_printing | 0xa3 | `00` | Frame `51 78 a3 00 01 00 00 00 ff` (`commander.py:88-90`). Sent in the print prepare step. | None read by the code |
| start_printing_new | 0xa3 | `00` | Same frame with an extra leading byte `0x12`: `12 51 78 a3 00 01 00 00 00 ff` (`commander.py:92-94`). Used when `is_new_kind` (GB03). | None read |
| get_device_state | 0xa3 | `00` | Same bytes as start_printing, built with `make_command` (`commander.py:101-103`). Docstring says "unknown, seems it could refresh device state and apply config". | Not parsed |
| get_device_info | 0xa8 | `00` | Defined, never called (`commander.py:105-107`). Unknown. | Not parsed |
| update_device | 0xa9 | `00` | Unknown. Sent after apply_energy (`commander.py:109-111`, `printer.py:460`). | Not parsed |
| set_dpi_as_200 | 0xa4 | `32` (50) | Unknown. Name says 200 DPI (`commander.py:113-115`). | None |
| start_lattice | 0xa6 | `aa 55 17 38 44 5f 5f 5f 44 38 2c` | Marks start of printing (`commander.py:117-121`). | None |
| end_lattice | 0xa6 | `aa 55 17 00 00 00 00 00 00 00 17` | Marks end of printing (`commander.py:123-127`). | None |
| retract_paper | 0xa0 | uint16 LE pixels | Retract paper (`commander.py:129-131`). Never called. | None |
| feed_paper | 0xa1 | uint16 LE pixels | Feed paper (`commander.py:133-135`). Called with 128 at the end. | None |
| set_speed | 0xbd | uint8 | Paper speed. Lower is faster. Values below 4 broke feeding on the author's printer (`commander.py:137-143`). | None |
| set_energy | 0xaf | uint16 LE | Thermal energy, max 0xffff. Default seems about 0x3000 (`commander.py:145-149`). | None |
| apply_energy | 0xbe | `01` | Applies the energy value (`commander.py:96-99`). | None |
| draw_bitmap | 0xa2 | one raster line, bit-reversed per byte | One line per command (48 bytes at 384 dots) (`commander.py:151-154`). | None |
| draw_compressed_bitmap | 0xa2 | same as draw_bitmap | Stub. Not implemented. It calls draw_bitmap (`commander.py:156-158`). | None |
| data_flow_pause (from printer) | 0xae | `10` | Notification `51 78 ae 01 01 00 10 70 ff` (`commander.py:75`). | n/a |
| data_flow_resume (from printer) | 0xae | `00` | Notification `51 78 ae 01 01 00 00 00 ff` (`commander.py:76`). | n/a |

Notes:
- The code never reads responses to 0xa3, 0xa8 or 0xa9. Their reply layout is unknown.
- The notify frames have byte 3 = 0x01 (the printer-to-host direction), unlike host frames where it is 0x00. This is visible in the constants. The code does not parse the field.
- The code does not use any command for battery, temperature, paper out or lid.

## 6. Image pipeline

Backend (Python), `printer.py`:
- The driver takes a PBM (P4, binary) stream with width exactly equal to `paper_width` (384) (`printer.py:205-238`). Other widths raise `unsuitable-image-width-expected-0-got-1` (`printer.py:221-226`). Multiple concatenated PBM files are allowed.
- PBM format: 1 bit per pixel, MSB first, 1 = black.
- Optional flips (`flip`, `printer.py:102-131`): horizontal flip reverses bits of each byte and reverses byte order in the line. Vertical flip reverses line order.
- Each line is `paper_width // 8` = 48 bytes (`printer.py:480`).
- Each line is sent through `draw_bitmap`, which applies `reverse_bits` to every byte (`commander.py:153`). So the printer gets LSB first: the leftmost pixel is bit 0.
- Polarity on the wire: PBM black = 1, and the bytes are only bit-reversed. So 1 = black (burn) on the wire. This is an inference from the code, not stated in a comment.
- Compression: none. `draw_compressed_bitmap` is a TODO stub (`commander.py:156-158`). `TODO` file lists "Data compression for GB03 alike".
- Dry run: lines are replaced with zeros (`printer.py:481-482`).

CLI conversion with ImageMagick (`printer.py:609-618`):
- Command: `magick - -fill white -opaque transparent -resize <width>x -dither <dither> -monochrome pbm:-`.
- Dither: `FloydSteinberg` for `-c image`, `None` for `-c text` (`printer.py:787-791`).

Text (CLI, `printer.py:597-607`): ImageMagick `caption:@-` to PBM at `<width>x`. Alternative PF2 font renderer: `printer_lib/text_print.py` and `printer_lib/pf2.py` (`printer.py:511-567`). Not studied in detail.

Web UI pipeline (`wasm/image.ts`, `www/main.js`):
- Canvas is 384 px wide. Image is scaled to width 384, height by aspect ratio (`www/main.js:517-518`). Optional rotate by 90 degrees (`www/main.js:501-512`, `wasm/image.ts:102-117`).
- Grayscale `monoGrayscale` (`wasm/image.ts:4-23`): luma = `r*0.2125 + g*0.7154 + b*0.0721`. Alpha is composited on white if "transparent as white". Brightness adjust: `m += (brightness - 0x80) * (1 - m/255) * (m/255) * 2`.
- Threshold slider: 0..256, default 86 (`www/index.html:46`). It is passed as `brightness`.
- Algorithms (`www/main.js:475-486`): `algo-steinberg` (default, `wasm/image.ts:42-62`), `algo-halftone` (`wasm/image.ts:64-87`, 4x4 spot), `algo-direct` (threshold at 0x80, `wasm/image.ts:35-40`).
- `monoToPbm` (`wasm/image.ts:89-99`): packs 8 pixels per byte MSB first, then xor 0xff, so black (0x00) becomes bit 1.
- The result is posted as PBM to `/print`, and the server calls `printer.print(io.BytesIO(body))` (`server.py:213-217`).
- A TODO says WASM was "not as efficient as pure JavaScript" (`TODO`).

## 7. Print sequence

For one job (`printer.py:448-487`):

1. Scan and connect (`connect`, `printer.py:330-359`): `BleakClient(address).connect(timeout=5)`, then `start_notify` on `ae02`.
2. `_prepare` (`printer.py:448-462`):
   1. `get_device_state` (cmd 0xa3, payload 00).
   2. `start_printing_new` if `is_new_kind`, else `start_printing`.
   3. `set_dpi_as_200` (cmd 0xa4, payload 0x32).
   4. `set_speed(speed)` (cmd 0xbd) if speed is not zero.
   5. `set_energy(energy)` (cmd 0xaf) if energy is not None.
   6. `apply_energy` (cmd 0xbe, payload 01).
   7. `update_device` (cmd 0xa9, payload 00).
   8. `flush`.
   9. `start_lattice` (cmd 0xa6).
3. For each 48-byte line: `draw_bitmap` (cmd 0xa2).
4. `_finish` (`printer.py:464-473`):
   1. `end_lattice` (cmd 0xa6).
   2. `set_speed(8)`.
   3. If `problem_feeding`: send 128 blank lines of `paper_width // 8` zero bytes with `draw_bitmap`. Else `feed_paper(128)` (cmd 0xa1).
   4. `get_device_state` (cmd 0xa3).
   5. `flush`.
5. `unload`: `stop_notify`, `disconnect` (`printer.py:569-583`).

Buffering and flow control:
- `send` appends to a buffer and flushes when the buffer is above `mtu * 16` = 3200 bytes and not paused (`printer.py:445-446`).
- `flush` splits into 200 byte chunks. Before each chunk it waits while `_paused`, polling every 0.2 s (`printer.py:424-425`). After each chunk it sleeps 0.02 s (`printer.py:428`).
- Pause and resume come from the notify callback. The callback compares the whole notification to the two constants (`printer.py:351-355`).
- Text mode flushes after each text line (`printer.py:561`).

Job done: the code has no completion signal. It flushes, then disconnects. It does not wait for the printer to finish.

## 8. Printer status and notifications

- Only two notifications are handled: data flow pause and resume (`printer.py:351-355`, `commander.py:75-76`).
  - Pause: `51 78 ae 01 01 00 10 70 ff`.
  - Resume: `51 78 ae 01 01 00 00 00 ff`.
  - Layout: header `51 78`, cmd `ae`, `01` (direction), length `01 00`, payload `10` or `00`, CRC8 (`70` = table[0x10], `00`), footer `ff`.
- Battery, temperature, paper out, lid open, and error states: Not covered by this source. Other notifications are ignored.
- Replies to 0xa3 (state), 0xa8 (info) and 0xa9 are never parsed.

## 9. Settings

- Energy (`printer.energy`, uint16, 0x0000 to 0xffff) (`printer.py:289-290`).
  - CLI `-e 0.0-1.0`: `int(value * 0xffff)` (`printer.py:675-676`, `703-704`).
  - CLI default: 0x4000 for images, 0x6000 for text (`printer.py:705-708`).
  - Web UI slider: 0..256, step 32, default 64 (`www/index.html:51`). The server multiplies by 0x100 (`server.py:204-205`). Default 64 gives 0x4000. Value 256 gives 0x10000, which `int_to_bytes` clamps to 0xffff.
  - The class default is `None`, so no set_energy is sent unless set. apply_energy is always sent.
- Speed / "quality" (`printer.speed`, uint8, default 32) (`printer.py:291`).
  - Lower is faster. Slower gives more stable heating (`printer.py:455`, `www/index.html:53`).
  - CLI `-q 1-4`, default 3: `speed = 4 * (quality + 5)`, so 24, 28, 32, 36 (`printer.py:677-678`, `709-710`).
  - Web UI slider: 28..40, step 4, default 36 (`www/index.html:56`, `server.py:83`).
  - Speed at the end is fixed at 8 for the feed (`printer.py:466`).
  - Speed below 4 may break feeding (`commander.py:139-140`).
- Feed: fixed 128 pixels at the end (`printer.py:471`). `feed_paper` and `retract_paper` take uint16 LE.
- DPI command: fixed payload 50 (`commander.py:115`).
- Lattice: fixed start and end payloads (section 5). Not configurable.
- Quality setting names: "quality" is only the speed value.
- Other options: flip_h, flip_v, wrap, rtl, font_scale, dry_run, fake, dump (`printer.py:283-305`). `dump` writes `traffic.dump` (all bytes sent) and `dump.pbm` (`printer.py:438-441`, `484-486`).

## 10. Model differences and quirks

- `GB03` only: uses `start_printing_new` with a leading `0x12` byte. It can receive compressed data, but the compression is not implemented (`models.py:11`, `51-53`).
- `MX05 MX06 MX08 MX09 MX10`: feed command misbehaves. The workaround is to print 128 blank lines instead of `feed_paper` (`models.py:13`, `55-58`, `printer.py:467-469`). The TODO says to fix the feed command for MX05/MX06 (`TODO`).
- `get_device_state` and `start_printing` share the same bytes (`51 78 a3 00 01 00 00 00 ff`), only built in different ways.
- `printer.py:79-80`: the bleak import error handler does `raise error` before the `fatal` call, so the friendly message is dead code.
- `int_to_bytes` ignores the `big_endian` request in a subtle way: it uses `reversed(b)` which returns an iterator, then `bytes(...)` is applied. That works, but no caller uses it.
- Chunk size 200 and 0.02 s delay are fixed. There are no per-model timing changes.
- The first `flush` happens in `_prepare` before the lattice start, so setup commands are sent before the image data.
- Windows or macOS: on macOS the device address is a UUID, not a MAC (`printer.py:366-367`).
- Unknown devices can be tried with `-u` (CLI) or "Test Unknown Device" (Web UI) (`README.md:15`).

## 11. Example byte sequences

These frames are computed by hand from the code and the CRC table. They are not captured from a real printer.

```
set_dpi_as_200   51 78 a4 00 01 00 32 9e ff
apply_energy     51 78 be 00 01 00 01 07 ff
get_device_state 51 78 a3 00 01 00 00 00 ff
update_device    51 78 a9 00 01 00 00 00 ff
set_energy 0x4000 51 78 af 00 02 00 00 40 c7 ff
set_speed 32     51 78 bd 00 01 00 20 e0 ff
set_speed 8      51 78 bd 00 01 00 08 38 ff
feed_paper 128   51 78 a1 00 02 00 80 00 b6 ff
start_lattice    51 78 a6 00 0b 00 aa 55 17 38 44 5f 5f 5f 44 38 2c <crc> ff
end_lattice      51 78 a6 00 0b 00 aa 55 17 00 00 00 00 00 00 00 17 <crc> ff
draw_bitmap      51 78 a2 00 30 00 <48 bytes, bit-reversed> <crc> ff
```

- `<crc>` for the lattice frames is `crc8(payload)`. I did not compute it by hand.
- Check of CRC for set_speed 8: table[0x08] = 0x38. OK.
- Order of a job: get_device_state, start_printing, set_dpi, set_speed, set_energy, apply_energy, update_device, start_lattice, N x draw_bitmap, end_lattice, set_speed 8, feed_paper 128, get_device_state.

## 12. Relevance to X5h

- "X5h-14DB" does not match any model prefix, so `scan()` without `-u` will not list it (`models.py:48`, `printer.py:389-391`). The name filter blocks it. Use `everything=True` / `-u` or pass the address.
- Once connected by address, the driver uses the default `_ZZ00` model: 384 dots, old-style start (`printer.py:349`, `models.py:15`).
- Likely protocol: the same frame format (`51 78 ... ff`, CRC-8), characteristics `ae01` (write) and `ae02` (notify). These are common to this family. Whether X5h uses them is unverified here.
- Likely width: 384 dots = 48 bytes per line, LSB first, 1 = black.
- Start with defaults: speed 32, energy 0x4000, 200 byte chunks, 0.02 s delay, obey pause (`10`) and resume (`00`) notifications on `ae02`.
- It is unknown if X5h needs the `0x12` prefix (GB03 style) or the blank-line feed workaround. Try the old style first, then the new one.
- Verify the characteristics by listing the GATT table of the real device. The service UUID is not in this source.

## 13. Open questions

- Service UUID: not in the source.
- Write with or without response: not set in the code.
- Real MTU: fixed at 200 by constant. No negotiation.
- Meaning and reply layout of cmd 0xa3 (state), 0xa8 (info), 0xa9 (update), and 0xa4 (dpi) are unknown to the author.
- Battery, temperature, paper-out, lid status: none in this source.
- Compression format for GB03-class: not implemented.
- DPI value: only implied by the name `set_dpi_as_200`.
- Whether bit 1 means black on the wire: inferred, not stated.
- Whether `<crc>` of lattice frames is correct as computed by the table: not hand-verified.
- Model list disagreement: README omits MX09, MX11, PD01, SC03h that are in code (`README.md:13` vs `models.py:48`).
- X5h support: not present at all.
