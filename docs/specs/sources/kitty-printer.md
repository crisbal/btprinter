# Spec: kitty-printer

Paths are relative to `repos/kitty-printer/`.

## 1. Source

- Name: Kitty Printer (NaitLee/kitty-printer). README.md:4-12.
- URL: https://github.com/NaitLee/kitty-printer
- Language: TypeScript (Deno Fresh, Preact) with one plain JS worker (`static/image_worker.js`).
- License: AGPL-3.0-or-later for the project (README.md:16, LICENSE). `common/cat-protocol.ts` is CC0 ("No rights reserved", cat-protocol.ts:2; README.md:18).
- Last commit: 2025-11-30 (Sun Nov 30 17:23:10 2025 +0800).
- Purpose: a web app that prints text and pictures to cheap Bluetooth "cat" printers with Web Bluetooth. It is a sister project of NaitLee/Cat-Printer (README.md:12).
- Protocol code is small: `common/cat-protocol.ts` (252 lines). Print flow: `components/Preview.tsx:60-130`.

## 2. Supported printers

- No model list exists in the code. Discovery filters by service UUID only (Preview.tsx:65-68), not by name.
- Only two model facts exist. Model = `device.name` (Preview.tsx:77).
  - "New model": name equals `GB03` or starts with `MX` (cat-protocol.ts:133-135).
  - `compressOk()` returns the same value (cat-protocol.ts:137-139), but compression is not implemented (TODO at cat-protocol.ts:173). So no model gets compression.
- Print width: 384 dots (`DEF_CANVAS_WIDTH = 384`, constants.ts:2). Width is fixed for all models.
- Paper width: 4.8 cm of print area is assumed. `DEF_DPI = 384 / (4.8 / 2.54)` = about 203 dpi (constants.ts:11).
- The code sends a DPI command with the fixed value 50 (cat-protocol.ts:197-199). The `_dpi` argument is ignored.
- Advertised names: only `GB03` and `MX*` are mentioned. "X5h-14DB" is not mentioned.

## 3. Connection

- Transport: BLE GATT through Web Bluetooth (Preview.tsx:65-74).
- Discovery: `navigator.bluetooth.requestDevice({ filters: [{ services: [0xaf30] }], optionalServices: [0xae30] })` (Preview.tsx:65-68). The user picks the device in a browser dialog.
- Advertised service: `0xaf30` (`CAT_ADV_SRV`, constants.ts:5).
- Print service: `0xae30` (`CAT_PRINT_SRV`, constants.ts:6).
- TX characteristic (write): `0xae01` (constants.ts:7).
- RX characteristic (notify): `0xae02` (constants.ts:8).
- Full 128-bit forms are not written in the code. Web Bluetooth expands 16-bit values with the base UUID, so they are `0000ae30-0000-1000-8000-00805f9b34fb` and so on. This is an inference.
- Write type: without response (`tx.writeValueWithoutResponse`, Preview.tsx:78).
- Notifications: `rx.startNotifications()` and the `characteristicvaluechanged` event (Preview.tsx:91-92). A failure to subscribe is only logged (Preview.tsx:93).
- MTU: not negotiated. The code uses `mtu = 200` as its own buffer size (cat-protocol.ts:102-103).
- Chunk size: frames are packed into a buffer of up to 200 bytes. One BLE write carries up to 200 bytes (cat-protocol.ts:154-170). A 384-dot line frame is 56 bytes, so up to 3 lines per write (168 bytes).

## 4. Packet format

Built by `make()` (cat-protocol.ts:141-147).

| Offset | Size | Value |
|---|---|---|
| 0 | 1 | `0x51` |
| 1 | 1 | `0x78` |
| 2 | 1 | command id |
| 3 | 1 | type: `0x00` Transfer (to printer), `0x01` Response (cat-protocol.ts:75-78) |
| 4 | 1 | payload length, low byte |
| 5 | 1 | payload length, high byte (little endian) |
| 6 | n | payload |
| 6+n | 1 | CRC-8 of the payload only |
| 7+n | 1 | `0xff` |

- Checksum: CRC-8, polynomial 0x07, init 0, no final xor, over the payload bytes only. Not over header or length. Code at cat-protocol.ts:30-35: `crc = table[(crc ^ byte) & 0xff]`.
- Multi-byte payload values are little endian. `bytes(i, length)` writes the low byte first (cat-protocol.ts:43-55); big endian is never used.
- Lookup table (cat-protocol.ts:4-27), 256 entries, in order:

```
0x00,0x07,0x0e,0x09,0x1c,0x1b,0x12,0x15,0x38,0x3f,0x36,0x31,
0x24,0x23,0x2a,0x2d,0x70,0x77,0x7e,0x79,0x6c,0x6b,0x62,0x65,
0x48,0x4f,0x46,0x41,0x54,0x53,0x5a,0x5d,0xe0,0xe7,0xee,0xe9,
0xfc,0xfb,0xf2,0xf5,0xd8,0xdf,0xd6,0xd1,0xc4,0xc3,0xca,0xcd,
0x90,0x97,0x9e,0x99,0x8c,0x8b,0x82,0x85,0xa8,0xaf,0xa6,0xa1,
0xb4,0xb3,0xba,0xbd,0xc7,0xc0,0xc9,0xce,0xdb,0xdc,0xd5,0xd2,
0xff,0xf8,0xf1,0xf6,0xe3,0xe4,0xed,0xea,0xb7,0xb0,0xb9,0xbe,
0xab,0xac,0xa5,0xa2,0x8f,0x88,0x81,0x86,0x93,0x94,0x9d,0x9a,
0x27,0x20,0x29,0x2e,0x3b,0x3c,0x35,0x32,0x1f,0x18,0x11,0x16,
0x03,0x04,0x0d,0x0a,0x57,0x50,0x59,0x5e,0x4b,0x4c,0x45,0x42,
0x6f,0x68,0x61,0x66,0x73,0x74,0x7d,0x7a,0x89,0x8e,0x87,0x80,
0x95,0x92,0x9b,0x9c,0xb1,0xb6,0xbf,0xb8,0xad,0xaa,0xa3,0xa4,
0xf9,0xfe,0xf7,0xf0,0xe5,0xe2,0xeb,0xec,0xc1,0xc6,0xcf,0xc8,
0xdd,0xda,0xd3,0xd4,0x69,0x6e,0x67,0x60,0x75,0x72,0x7b,0x7c,
0x51,0x56,0x5f,0x58,0x4d,0x4a,0x43,0x44,0x19,0x1e,0x17,0x10,
0x05,0x02,0x0b,0x0c,0x21,0x26,0x2f,0x28,0x3d,0x3a,0x33,0x34,
0x4e,0x49,0x40,0x47,0x52,0x55,0x5c,0x5b,0x76,0x71,0x78,0x7f,
0x6a,0x6d,0x64,0x63,0x3e,0x39,0x30,0x37,0x22,0x25,0x2c,0x2b,
0x06,0x01,0x08,0x0f,0x1a,0x1d,0x14,0x13,0xae,0xa9,0xa0,0xa7,
0xb2,0xb5,0xbc,0xbb,0x96,0x91,0x98,0x9f,0x8a,0x8d,0x84,0x83,
0xde,0xd9,0xd0,0xd7,0xc2,0xc5,0xcc,0xcb,0xe6,0xe1,0xe8,0xef,
0xfa,0xfd,0xf4,0xf3
```
(Lines 5-26 hold 12 values per row; the last row holds 4.)

## 5. Command reference

Command ids: cat-protocol.ts:61-73. All sent with type 0 unless noted.

| Name | Id | Payload | Description | Response |
|---|---|---|---|---|
| ApplyEnergy | `0xbe` | `01` (cat-protocol.ts:181-183) | Apply the energy set before. | none handled |
| GetDeviceState | `0xa3` | `00` (185-187) | Ask for state. | Notification; byte 6 is the state flags (see 8) |
| GetDeviceInfo | `0xa8` | `00` (189-191) | Defined, never used in the app. | not handled |
| UpdateDevice | `0xa9` | `00` (193-195) | Sent in prepare, purpose unknown. | not handled |
| SetDpi | `0xa4` | `32` (= 50 decimal, fixed) (197-199) | Set resolution. Argument ignored. | not handled |
| Lattice | `0xa6` | start or end pattern, 11 bytes (201-207) | Begin or end a print "lattice". Purpose not documented. | not handled |
| Retract | `0xa0` | 2 bytes LE, dots (209-211) | Move paper backward. | not handled |
| Feed | `0xa1` | 2 bytes LE, dots (213-215) | Move paper forward. | not handled |
| Speed | `0xbd` | 1 byte (217-219) | Set speed value. | not handled |
| Energy | `0xaf` | 2 bytes LE (221-223) | Set heat energy. | not handled |
| Bitmap | `0xa2` | one raster line, 48 bytes for 384 dots (172-175) | Print one line. | not handled |
| (camera prep) | `0xbc` | raw frame, see below (225-228) | "Try to make a camera model work". | not handled |

- Lattice start payload: `aa 55 17 38 44 5f 5f 5f 44 38 2c` (cat-protocol.ts:202).
- Lattice end payload: `aa 55 17 00 00 00 00 00 00 00 17` (cat-protocol.ts:206).
- Camera frame is a literal, not built by `make()`: `51 78 bc 00 01 02 01 2d ff` (cat-protocol.ts:227). Read as the normal layout, the length field would be `01 02` = 0x0201, which does not fit. Probably payload is `02 01`-like with a different layout. See open questions.
- Unused literal frames in the class (cat-protocol.ts:100-101):
  - `pause`  = `51 78 a3 01 01 00 10 70 ff`
  - `resume` = `51 78 a3 01 01 00 00 00 ff`
  These look like state notifications (type 01, command a3, payload `10` = pause flag, CRC 0x70). They are never sent to the printer or compared in this source. The code pauses by reading state from notifications instead.
- `StateFlag`/`PrinterState` definitions: cat-protocol.ts:80-96.

## 6. Image pipeline

Preview widgets render each item (text, picture, etc.) to a canvas, then a worker dithers it.

- Width: every item is laid out at 384 px (`DEF_CANVAS_WIDTH`; Preview.tsx:56). Pictures are scaled so width = 384 and height keeps the ratio (StuffPreview.tsx:123-131). Width must be a multiple of 8 because bytes per line = `width / 8 | 0` (Preview.tsx:107).
- Grayscale (static/image_worker.js:2-22): alpha is composited on white; `gray = 0.2125 R + 0.7154 G + 0.0721 B`; then brightness curve `m += (brightness - 128) * (1 - m/255) * (m/255) * 2`. Brightness default 128 (KittyPrinter.tsx:22, 38).
- Dithering (image_worker.js:210-231). Default for pictures is `steinberg`, for text is `text` (KittyPrinter.tsx:18, 34):
  - `steinberg`: Floyd-Steinberg, threshold > 0x80 (41-57).
  - `bayer`: 8x8 Bayer matrix, factor 0.6, threshold > 128 (86-116).
  - `atkinson`: error / 8 (119-148).
  - `pattern`: 4x4 halftone (59-82).
  - `text`: hard threshold > 0x80 (34-39).
- Then flip (180-208), then rotate by 0/90/180/270 (150-178). Output is RGBA with value 0xff for white and 0x00 for black (24-32).
- Packing (Preview.tsx:27-37, `rgbaToBits`): for every 8 pixels, pixel number d goes to bit d (LSB first, leftmost pixel = bit 0): `result |= data[i] & 0xff & (1 << d)`. Then the byte is inverted (`^= 0xff`). So white = 0, black = 1. A set bit means burn (black).
- Bytes per line: 48 for 384 dots.
- Helper `drawPbm` bit-reverses every byte (cat-protocol.ts:177-179, 37-41). It is for MSB-first PBM data. It is not used by the app.
- Compression: none. Only a TODO (cat-protocol.ts:173).
- Blank lines: a line whose bytes are all 0 is not sent. It is counted and sent later as a `Feed` of that many dots (Preview.tsx:110-121).

## 7. Print sequence

Preview.tsx:60-130 and cat-protocol.ts:230-250.

1. Read settings: speed, energy, finish feed (Preview.tsx:61-63).
2. `requestDevice`, `gatt.connect()`, get service `0xae30`, get chars `0xae01` and `0xae02` (65-75).
3. Subscribe to notifications on `0xae02` (91-93).
4. `prepare(speed, energy)` (cat-protocol.ts:230-241), in this order:
   1. `flush()` (waits while pause flag is set).
   2. `GetDeviceState` (`a3`, payload 00).
   3. camera literal (`bc`).
   4. `SetDpi` (`a4`, 0x32).
   5. `Speed` (`bd`, speed).
   6. `Energy` (`af`, 2 bytes LE).
   7. `ApplyEnergy` (`be`, 01).
   8. `UpdateDevice` (`a9`, 00).
   9. `Lattice` start (`a6`).
   10. `flush()`.
5. For each item (Preview.tsx:96-122):
   - If `offset` is not 0: `Speed 8`, then `Feed(offset)` or `Retract(-offset)`, then `Speed speed`.
   - For each line: blank lines are counted. A non-blank line first flushes the blank count as `Speed 8`, `Feed(blank)`, `Speed speed`, then sends `Bitmap` with the line.
6. `finish(blank + finish_feed)` (cat-protocol.ts:243-250): `flush`, `Lattice` end (`a6`), `Speed 8`, `Feed(extra)`, `GetDeviceState`, `flush`.
7. Unsubscribe (Preview.tsx:125). In `finally`: wait 500 ms, `server.disconnect()` (126-129).

Flow control and timing:
- Frames are collected in a 200-byte buffer. When the next frame would overflow, the buffer is written (cat-protocol.ts:165-170). After each write there is a 20 ms delay (161).
- Before each write, the code loops with 100 ms sleeps while `state.pause` is set (155-156). The pause flag comes from byte 6 of any notification (121-131).
- Done detection: none. There is no wait for a "done" notification. The job is assumed finished after the last write; the app waits 500 ms and disconnects. The last `GetDeviceState` reply is not read.
- Because the app disconnects 500 ms after the last write, long feeds may be cut short. Not stated in source; marked as a risk.

## 8. Printer status and notifications

- Handler: `notify(message)` reads only `message[6]` (cat-protocol.ts:121-131). It does not check the command id, type, length or CRC. So byte 6 is the first payload byte of a normal response frame.
- Bit flags (cat-protocol.ts:89-96):

| Bit | Mask | Meaning |
|---|---|---|
| 0 | `0x01` | out of paper |
| 1 | `0x02` | cover open |
| 2 | `0x04` | overheat |
| 3 | `0x08` | low power |
| 4 | `0x10` | pause (flow control) |
| 7 | `0x80` | busy |

- Only `pause` changes behavior. A TODO says other states are not handled (Preview.tsx:90).
- Battery, temperature value, firmware version: Not covered by this source. `GetDeviceInfo` (`a8`) is defined but its reply is never parsed.

## 9. Settings

From constants.ts:12-25 and components/Settings.tsx.

| Setting | Default | Presets | UI range |
|---|---|---|---|
| Speed (cmd `bd`, 1 byte) | 32 | quick 8, fast 16, normal 32 | number input min 4, max 255 (Settings.tsx:33). Lower value = faster. |
| Energy (cmd `af`, 2 bytes LE) | 24000 | low 12000, medium 24000, high 48000 | 0 to 0xFFFF (Settings.tsx:44) |
| Finish feed (dots) | 100 | 0, 50, 100 | slider 0 to `DEF_DPI * 2` (about 406) in steps of `DEF_DPI / 2.54 / 2` (about 40) (Settings.tsx:21-22) |

- Speed is forced to 8 during feeds and retracts (Preview.tsx:98-103, 114-116; cat-protocol.ts:246).
- Quality and lattice settings are not user-adjustable. DPI is fixed at 50. Lattice patterns are fixed.
- Settings are stored in browser localStorage keys `speed`, `energy`, `finishFeed` (Preview.tsx:61-63).

## 10. Model differences and quirks

- Only the `isNewModel()` flag exists (GB03 and MX*), and it has no effect now (cat-protocol.ts:133-139, 173).
- Camera model workaround: the `bc` literal frame is sent for every model (cat-protocol.ts:225-228, 233).
- `bytes()` only loops while the value is not 0 and drops high bytes beyond `length`; values above 255 with length 1 would be cut (cat-protocol.ts:43-55).
- `retract()` and `feed()` take dots and use 2 bytes, so max 65535.
- `dry_run` constructor argument exists but is never used (cat-protocol.ts:110).
- Sending all data with write-without-response relies on the 20 ms delay and pause flag. No other throttle exists.
- The README does not list models; it points to the Cat-Printer project (README.md:12).

## 11. Example byte sequences

Computed by hand from the code and table. They are not captured from a device. Verify with a CRC-8 function before use.

- GetDeviceState: `51 78 a3 00 01 00 00 00 ff`
- ApplyEnergy: `51 78 be 00 01 00 01 07 ff`
- SetDpi: `51 78 a4 00 01 00 32 9e ff`
- Speed 32: `51 78 bd 00 01 00 20 e0 ff`
- Speed 8: `51 78 bd 00 01 00 08 38 ff`
- Energy 24000 (0x5dc0): `51 78 af 00 02 00 c0 5d 79 ff`
- Lattice start: `51 78 a6 00 0b 00 aa 55 17 38 44 5f 5f 5f 44 38 2c <crc> ff` (CRC computed over the 11 payload bytes)
- Lattice end: `51 78 a6 00 0b 00 aa 55 17 00 00 00 00 00 00 00 17 <crc> ff`
- Bitmap line: `51 78 a2 00 30 00 <48 bytes> <crc> ff` (length 0x0030 = 48).
- Camera literal: `51 78 bc 00 01 02 01 2d ff`
- Full job order: see section 7.

## 12. Relevance to X5h

- "X5h-14DB" is not named anywhere in this source. Treat it as an unknown model that probably speaks the same "cat printer" protocol (0xAE30 service). This is an assumption.
- Likely applicable: service `0xae30` with chars `0xae01` (write) and `0xae02` (notify); frame `51 78 ... crc8 ff`; 384 dots = 48 bytes per line; LSB-first, 1 = black; speed 32 and energy 24000 as defaults.
- Advertised service filter `0xaf30` may not be in the advertisement of the X5h. A Python library should scan by name prefix and also try connecting without that filter.
- The name does not start with `MX` or equal `GB03`, so it would be an "old model" here. That only means no compression, which is the same as for every model.
- Do not rely on the status-notification bits as proof for X5h. Check them with a real device.

## 13. Open questions

- What exactly are `UpdateDevice` (`a9`), `Lattice` (`a6`) and `SetDpi` (`a4` = 50) for? The source gives no explanation.
- What is the structure of the camera literal `51 78 bc 00 01 02 01 2d ff`? The length field would read 0x0201.
- Real notification layout (command ids, battery, temperature, paper state) is not parsed beyond byte 6.
- How does a printer signal that a job is done? Source does not wait for it.
- Meaning of the unused `pause` and `resume` literal frames (cat-protocol.ts:100-101) is inferred.
- Which names/models need compression or different energy ranges? Source has only GB03 and MX* as "new".
- Chunk size 200 bytes vs real negotiated MTU is not explained. Smaller chunks may be needed on some hosts (for example 20 bytes or MTU minus 3).
- Hand-computed CRCs in section 11 were not machine-checked.
