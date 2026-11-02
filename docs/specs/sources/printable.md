# printable (printa-ble) specification

All paths are relative to `repos/printable`. Line numbers are from the cloned commit.
"PROTOCOL.md" means `docs/PROTOCOL.md`.
The repo does not mention "X5h" anywhere (grep found no match). The X6/X6h cat-printer protocol (section 11 of PROTOCOL.md) is the closest family.

## 1. Source

- Name: printable / printa-ble (binary `printable`). Repo `cicloid/printable`.
- URL: https://github.com/cicloid/printable
- Language: Rust (workspace: `printa-ble-core` sans-IO, `printa-ble` CLI/server, `printa-ble-web` WASM). Also `web/app.js`.
- License: MIT, Copyright (c) 2026 Gustavo Barron (`LICENSE:1-3`).
- Last commit date: Mon Oct 19 23:02:50 2026 -0600 (`git log -1`).
- Purpose: print text, markdown, QR, barcodes and images to two BLE thermal printer families.
  - LX-D02 / LX-D2 (`5A`/`55` protocol, with auth).
  - X6 / X6h "cat printer" family (`51 78` protocol, no auth).
- The protocol was reverse-engineered. Nothing is vendor documentation (`docs/PROTOCOL.md:12-14`).
- The maintainer validated the X6 path on a real X6h and on an `SC05-025B` unit (`docs/PROTOCOL.md:931-936`).
- Secondhand sources for X6: parzivail's notes, nazarovmi/tinyprint-x6h, NaitLee/kitty-printer (`docs/PROTOCOL.md:940-948`). Not vendored in the repo.

## 2. Supported printers

| Model | Advertised name rule | Width | DPI | Source |
| --- | --- | --- | --- | --- |
| LX-D02, LX-D2 | name starts with `LX` | 384 dots, 58 mm paper, ~48 mm printable | 203 (reported) | `crates/printa-ble-core/src/model.rs:32-33`, `docs/PROTOCOL.md:46-55` |
| X6, X6h | name starts with `X6h-` or `x6h-` | 384 dots | not stated | `model.rs:34`, `docs/PROTOCOL.md:952-958` |
| SC05 (cat-face unit, seen as `SC05-025B`) | name starts with `SC05-` (exact case) | 384 dots | not stated | `model.rs:34`, `model.rs:111-113` |
| Any other cat-family unit | any name, but advertisement carries service `0xAF30` or `0xAE30` | 384 dots | not stated | `crates/printa-ble/src/ble.rs:566-573`, `docs/PROTOCOL.md:965-973` |

- `X6H-` (capital H) is deliberately not matched. parzivail says it is a different model (`model.rs:25-30`, `model.rs:115-116`).
- `GB01` returns no model by name (`model.rs:114`). It would only work through the `0xAF30` advertisement fallback.
- A local name is always required. A nameless `0xAF30` advertiser never matches (`ble.rs:550-551`).
- Print width is fixed: `WIDTH = 384`, `BYTES_PER_ROW = 48` (`crates/printa-ble-core/src/raster/bitmap.rs:3-4`).
- 1 bit per pixel, black on thermal paper.

## 3. Connection

Transport: BLE GATT. No classic RFCOMM.

| Family | Service | Write char | Notify char |
| --- | --- | --- | --- |
| LX-D02 | `0xFFE6` = `0000ffe6-0000-1000-8000-00805f9b34fb` | `0xFFE1` = `0000ffe1-0000-1000-8000-00805f9b34fb` | `0xFFE2` = `0000ffe2-0000-1000-8000-00805f9b34fb` |
| X6 / cat | `0xAE30` = `0000ae30-0000-1000-8000-00805f9b34fb` | `0xAE01` = `0000ae01-0000-1000-8000-00805f9b34fb` | `0xAE02` = `0000ae02-0000-1000-8000-00805f9b34fb` |

- Source: `model.rs:42-61`. The 128-bit form is the Bluetooth base UUID `0000XXXX-0000-1000-8000-00805f9b34fb` (`docs/PROTOCOL.md:89`, `983`).
- Advertisement-only service for the cat family: `0xAF30` (`model.rs:23`). Some firmwares advertise `0xAE30` instead (`ble.rs:566-573`).
- Write type: write WITHOUT response, for both families (`ble.rs:1070`, `1229`, `1317`; `docs/PROTOCOL.md:92-96`). Web uses `writeValueWithoutResponse()` with a fallback to `writeValue()` (`docs/PROTOCOL.md:93-95`).
- Subscribe: enable notifications on the notify characteristic (CCCD).
- Discovery (native, `ble.rs`):
  - Scan without a service filter. Match by name first, then by the cat advertisement service.
  - After connect, run service discovery, then find the write and notify characteristics by UUID (`ble.rs:940-950`).
  - Scan timeout is 10 s (`crates/printa-ble/src/print_service.rs:20`).
- Discovery (browser, `web/app.js`): filters `namePrefix` `LX`, `X6h-`, `x6h-`, `SC05-`, and services `0xAF30`, `0xAE30`. Optional services `0xFFE6`, `0xAE30` (`docs/PROTOCOL.md:108-111`).
- MTU: the code never requests one. The OS negotiates it (`docs/PROTOCOL.md:117-125`).
  - Inference only: LX raster frame is 100 bytes, so MTU >= 103 is needed.
  - Inference only: X6 scanline frame is 56 bytes, so MTU >= 59 is needed (`docs/PROTOCOL.md:984-985`).
- Chunk size: there is no chunking. Each frame is one write.
- Timeouts in `ble.rs`: connect 15 s (`:65`), hello 4 s (`:71`, LX only), notification 10 s (`:40`), stall 60 s (`:53`), disconnect 3 s (`:78`).
- macOS caches GATT. A switched-off printer can look connected. LX uses the hello reply as proof of life (4 s). X6 has no such check (`docs/PROTOCOL.md:223-239`, `1184-1196`).

## 4. Packet format

### LX-D02 (no length, no checksum on the wire)

- Control frame: `5A <cmd> [payload]`. Both directions. Length depends on the command (`docs/PROTOCOL.md:154-161`).
- Raster frame: `55 <index u16 big-endian> <96 bytes> 00`. Always 100 bytes. Host to printer only (`crates/printa-ble-core/src/protocol/packets.rs:42-48`).
- The trailing `00` is constant. Its meaning is unknown.
- All integers are big-endian.
- The only CRC is inside the auth payload (CRC16-XMODEM, see below).

CRC16-XMODEM (`crates/printa-ble-core/src/protocol/crc.rs`, `docs/PROTOCOL.md:527-554`):
- Poly `0x1021`, init `0x0000`, no reflection, xorout `0x0000`. Check `"123456789"` = `0x31C3`.
- Code: `crc ^= b << 8; repeat 8: crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 : crc << 1` (16-bit wrap).

Auth response (`crates/printa-ble-core/src/protocol/auth.rs`, `docs/PROTOCOL.md:499-525`):
- For each challenge byte `c[i]`, i = 0..9: CRC16-XMODEM over `[c[i], mac0..mac5]` (7 bytes). `resp[i]` = high byte of the CRC.
- MAC comes from the hello reply bytes 4..10, in the order received.

### X6 / cat family (`protocol_x6/packets.rs:1-30`)

```
51 78 | cmd | dir | len u16 LE | payload | crc8(payload) | FF
```

| Offset | Size | Field |
| --- | --- | --- |
| 0..2 | 2 | `51 78` magic |
| 2 | 1 | command id |
| 3 | 1 | direction: `00` host to printer, `01` printer to host |
| 4..6 | 2 | payload length, little-endian |
| 6..6+len | len | payload |
| 6+len | 1 | CRC8 over payload only |
| 7+len | 1 | `FF` trailer |

CRC8 (`protocol_x6/crc.rs:1-18`):
- Poly `0x07`, init `0x00`, MSB-first, no reflection, no final XOR.
- Code: `crc ^= b; repeat 8: crc = (crc & 0x80) ? (crc << 1) ^ 0x07 : crc << 1` (8-bit wrap).
- There is no lookup table in this repo. The doc comment says the algorithm matches the table in tinyprint-x6h `encoding.py` (not vendored).
- Captured check vectors (`crc.rs:24-46`): `crc8([35]) = 8B`, `crc8([10]) = 70`, `crc8([00]) = 00`, `crc8([40 01]) = 5C`, `crc8([]) = 00`.
- Extra vectors from unit tests (`packets.rs:105-148`): `crc8([E0 2E]) = 89`, `crc8([80 BB]) = 9E`, `crc8([20]) = E0`, `crc8([08]) = 38`, `crc8([01]) = 07`.
- Layout example (`packets.rs:89-94`): cmd `A4`, payload `35` gives `51 78 A4 00 01 00 35 8B FF`.

## 5. Command reference

### X6 / cat family (host to printer, write char `0xAE01`)

| Name | Command id | Payload | Description | Response |
| --- | --- | --- | --- | --- |
| Set feed speed | `BD` | u8 divisor (smaller = faster) | `packets.rs:50-62`. Sent once, first in the job. | none |
| Set energy | `AF` | u16 LE | Printhead energy. `packets.rs:38-48`. | none |
| Apply energy | `BE` | u8, always `01` | Latch the energy. `packets.rs:64-70`. | none |
| Raw scanline | `A2` | 48 bytes, 1bpp, leftmost pixel = LSB, 1 = black | One print line. `packets.rs:72-80`. | none per line |
| Feed paper | `A1` | u16 LE pixel rows | Blank feed. `packets.rs:33-36`. | none |
| Device status | `AE` | printer to host, 1 byte (`10` buffer full, `00` ready) | Flow control. `protocol_x6/notifications.rs:8-37`. | n/a |

- Commands that exist in the family but are NOT implemented here: quality (`A4`, only used as a frame example), dpi, device info, battery, LZO-compressed scanline, 4bpp grayscale (`docs/PROTOCOL.md:1024-1030`, `1198-1205`). The repo gives no byte-level data for them.
- Frame bytes (computed with the CRC8 above, matching the unit tests):

| Command | Full frame |
| --- | --- |
| speed 16 | `51 78 BD 00 01 00 10 70 FF` |
| speed 32 | `51 78 BD 00 01 00 20 E0 FF` |
| speed 8 | `51 78 BD 00 01 00 08 38 FF` |
| energy 12000 | `51 78 AF 00 02 00 E0 2E 89 FF` |
| energy 24000 | `51 78 AF 00 02 00 C0 5D 79 FF` (CRC computed by me, not pinned in repo tests) |
| energy 48000 | `51 78 AF 00 02 00 80 BB 9E FF` |
| apply energy | `51 78 BE 00 01 00 01 07 FF` |
| feed 320 px | `51 78 A1 00 02 00 40 01 5C FF` |
| scanline | `51 78 A2 00 30 00 <48 bytes> <crc8> FF` (56 bytes total) |

### LX-D02 (host to printer, write char `0xFFE1`)

| Name | Command id | Payload | Description | Response |
| --- | --- | --- | --- | --- |
| Hello | `5A 01` | 10 zero bytes (12 bytes total) | `packets.rs:5-10` | `5A 01` with MAC |
| Auth challenge | `5A 0A` | 10 random bytes | `packets.rs:26-32` | `5A 0A` (payload is junk, never check it) |
| Auth response | `5A 0B` | 10 CRC high bytes | `packets.rs:34-40` | `5A 0B 01` = ok |
| Set density | `5A 0C` | u8, 1..7 | `packets.rs:12-14` | none |
| Print start | `5A 04` | u16 BE packet count, `00 00` | `packets.rs:16-19` | none |
| Raster | `55` | u16 BE index + 96 bytes + `00` | two 48-byte lines | `5A 05`, `5A 07`, `5A 08` as flow control |
| Print end | `5A 04` | u16 BE packet count, `01 00` | `packets.rs:21-24` | none |

Printer to host (notify `0xFFE2`), parsed in `protocol/notifications.rs:27-61`:

| Opcode | Min length | Meaning |
| --- | --- | --- |
| `5A 01` | 10 | hello reply, MAC at bytes 4..10 |
| `5A 02` | 5 | status, unsolicited |
| `5A 05` | 4 | lost packet, index u16 BE at bytes 2..4 |
| `5A 06` | 4 | print finished, count u16 BE |
| `5A 07` | 2 | cooldown |
| `5A 08` | 2 | hold |
| `5A 0A` | 2 | challenge reply (ignore payload) |
| `5A 0B` | 3 | auth result, byte 2 `01` = ok, else rejected |

- No NAK or error frame exists. Bad commands give silence (`docs/PROTOCOL.md:863-865`).
- No feed command on LX. Feed is blank raster lines.
- The repo has no density-only or "get status" command. Status is unsolicited.

## 6. Image pipeline

Shared by both families (`crates/printa-ble-core/src/raster/dither.rs`):
1. Convert to 8-bit gray and resize to exactly 384 px wide with Lanczos3. Height = `384 * h / w`, clamped to 1..4096 rows (`dither.rs:62-79`).
2. Reduce to 1 bit with a dither. Black if value < 128 (`dither.rs:48`, `94`).
   - `FloydSteinberg`: taps (1,0) 7/16, (-1,1) 3/16, (0,1) 5/16, (1,1) 1/16 (`dither.rs:18-23`).
   - `Atkinson`: six taps of 1/8: (1,0) (2,0) (-1,1) (0,1) (1,1) (0,2) (`dither.rs:27-34`).
   - `Threshold`: plain compare at 128.
   - CLI default is Floyd (`cli.rs`, `--dither` default `DitherArg::Floyd`).
3. Store in a `Bitmap`: MSB-first, 1 = black, 48 bytes per row. Pixel x is byte `x/8`, mask `0x80 >> (x%8)` (`bitmap.rs:1-39`).
4. Text rendering: greedy word-wrap at 384 px, line height 1.3 x font size (`raster/text.rs:6-13`). Other renderers (markdown, QR, barcode, URF) all end in the same `Bitmap`.

LX wire format (`bitmap.rs:47-60`):
- Bit order MSB first, 1 = black, 48 bytes per line, no compression.
- Two lines per raster packet: bytes 0..48 = row 2k, bytes 48..96 = row 2k+1.
- Odd height: last packet's second line is zero-padded (a blank line).
- Packet count = `ceil(rows / 2)`, max 65535 (`docs/PROTOCOL.md:837-849`).
- Feed = append blank rows (`Bitmap::extend_blank`, `bitmap.rs:41-45`). Default 40 rows (`cli.rs` `--feed`, default 40; `print_service.rs:214-215`).

X6 wire format (`protocol_x6/packets.rs:72-80`):
- One `A2` frame per row, 48 bytes. No packet index, no compression.
- Every byte is bit-reversed (`u8::reverse_bits`) so the leftmost pixel is the LSB. Bit sense is unchanged (1 = black).
- A blank lead row (48 zero bytes) is prepended to every job. The printer misprints if row 0 has ink (`protocol_x6/job.rs:87-89`).
- Feed is one `A1` command, not blank rows. A feed of 0 sends nothing. Larger than 65535 saturates to 65535 (`print_service.rs:270-311`).

## 7. Print sequence

### X6 / cat family (`protocol_x6/job.rs:105-151`, `docs/PROTOCOL.md:1140-1155`)

1. Connect, discover service `0xAE30`, subscribe to `0xAE02`. No hello, no auth.
2. `BD` set speed (from density).
3. `AF` set energy (from density).
4. `BE` apply energy (payload `01`).
5. `A2` blank lead row.
6. `A2` once per bitmap row, 15 ms apart (`INTER_PACKET_DELAY_MS = 15`, `print_service.rs:23`). No delay after the last row. The three setup frames go back to back with no delay.
7. `A1` feed (skipped if feed is 0). No delay before it.
8. Wait 5000 ms (`SETTLE_MS`, `job.rs:23`), then disconnect.

Flow control:
- Notify `51 78 AE 01 01 00 10 70 FF` = buffer full. Stop sending scanlines (state Paused).
- Notify `51 78 AE 01 01 00 00 00 FF` = ready. Resume.
- BufferFull during setup frames is ignored on purpose. A repeated BufferFull does not restart the pause (`job.rs:153-170`).
- Parser: needs length >= 9, magic `51 78`, dir `01`, cmd `AE`, len 1. The received CRC is not checked (`notifications.rs:21-38`).

Job completion: the printer sends no completion event. The code only waits 5 s (`job.rs:16-23`).
- 500 ms lost final rows or the feed on an X6h over BlueZ. 5 s worked. It is a workaround, not a measured minimum (`docs/PROTOCOL.md:1157-1176`).

### LX-D02 (`protocol/job.rs`, `docs/PROTOCOL.md:638-753`)

1. Connect, discover `0xFFE6`, subscribe to `0xFFE2`. Status `5A 02` frames arrive unsolicited.
2. Send hello. Wait for `5A 01` and take the MAC from bytes 4..10.
3. Send `5A 0A` with 10 random bytes. Wait for `5A 0A` (ignore its payload).
4. Send `5A 0B` with the 10 response bytes. Wait for `5A 0B 01`. Anything else is fatal.
5. Send `5A 0C <density>`.
6. Send `5A 04 <count> 00 00`.
7. Stream `55` packets, index from 0, 15 ms apart (not after the last one).
8. On `5A 06`, send `5A 04 <count> 01 00`. Then unsubscribe and disconnect.

Flow control:
- `5A 05 <n>`: next index = `max(n - 1, 0)`. Cancel pending wait. Resume streaming (`job.rs:233-241`).
- `5A 08` hold: send nothing until `5A 05` or `5A 06`. There is no timer exit.
- `5A 07` cooldown: wait 100 ms (`COOLDOWN_MS`, `job.rs:14`), keep the same index. Not honored while holding (`job.rs:243-257`).
- `5A 06` is accepted in streaming, holding, or awaiting-finish states, even if packets remain.
- Multiple copies: a full fresh job (hello, new auth, density, start, ...) over the same connection (`print_service.rs`).

## 8. Printer status and notifications

### LX-D02 `5A 02` status (`notifications.rs:37-46`)

| Offset | Size | Field |
| --- | --- | --- |
| 0..2 | 2 | `5A 02` |
| 2 | 1 | battery percent 0..100 |
| 3 | 1 | paper: non-zero = OUT of paper |
| 4 | 1 | charge: 1 = charging, 2 = fully charged |
| 5 | 1 | overheat, non-zero = hot (optional) |
| 6 | 1 | low battery, non-zero = low (optional) |
| 7 | 1 | current density (optional) |
| 8..10 | 2 | voltage in mV, big-endian (optional) |

- Minimum 5 bytes. Optional fields are absent in short frames.
- Example: `5A 02 50 01 01 00 00 03 0F A0` = 80%, out of paper, charging, density 3, 4000 mV (`notifications.rs:81`).
- There is no "request status" command. Subscribe and wait 3-5 s (`docs/PROTOCOL.md:353-356`).
- Lid open: not covered.
- The transport aborts a job when a status frame reports no paper (`check_paper` in `ble.rs`; `docs/PROTOCOL.md:714`).

### X6

- Only `AE` buffer-full / ready is parsed. There is no battery, paper, temperature, lid, or completion report in the parsed subset (`docs/PROTOCOL.md:1136-1138`).
- `printable status` fails on X6 for this reason.
- Other frames (battery, device info, frames prefixed with `0x12` on some models) are ignored (`notifications.rs:1-6`).

## 9. Settings

User knob: `--density 1..7`, default 3 (`cli.rs:72`, `cli.rs:70-72`). CLI/server/WASM enforce the range; the protocol layer does not.

| Setting | LX-D02 | X6 / cat |
| --- | --- | --- |
| Density | `5A 0C <level>`, level 1..7, default 3. Behavior for 0 or >7 untested. | Clamped to 1..7 and mapped to speed and energy (below). |
| Speed | not a setting | `BD` divisor `= 8 + 4 * (density - 1)`: density 1 = 8, 3 = 16, 7 = 32 (`job.rs:45-47`). Speed is the dominant darkness control on the validated X6h. |
| Energy | not a setting | `AF` u16 LE `= 12000 + 6000 * (density - 1)`: 12000 / 24000 (default) / 48000 (`job.rs:32-34`). Secondary effect (banding). |
| Feed | blank raster lines, default 40 | `A1` pixel rows u16, default 40 from the same `--feed` flag |
| Quality / lattice / dpi | not covered | not implemented in repo |

- kitty-printer presets (secondhand): speed 8 quick, 16 fast, 32 normal (its default); energy 12000 low, 24000 medium (default), 48000 high (`docs/PROTOCOL.md:944`).
- Copies 1..20 is a project limit, not a protocol limit.
- Server limits: `feed` <= 2000 (`CLAUDE.md`).

## 10. Model differences and quirks

| Topic | LX-D02 | X6 / cat |
| --- | --- | --- |
| Frame magic | `5A` control, `55` raster | `51 78` ... `FF` |
| Integers | big-endian | little-endian |
| Checksum | none (auth CRC16 only) | CRC8 of payload |
| Auth | yes (hello, challenge, response) | none |
| Bit order | MSB first (leftmost = bit 7) | leftmost pixel = LSB (bit-reverse) |
| Compression | none | none (LZO exists but unused) |
| Lines per frame | 2 per 100-byte frame | 1 per 56-byte frame |
| Feed | blank lines | `A1` command |
| Done signal | `5A 06` notification | none, 5 s wait |
| Lead row | none | blank row prepended |
| Retransmit | `5A 05` rewind to n-1 | none |

Quirks:
- The auth is weak. Each response byte depends on one challenge byte only. An all-zero challenge with ten copies of one CRC high byte works in theory, but is not hardware-confirmed here (`docs/PROTOCOL.md:591-615`).
- Wrong MAC byte order is the likely cause of auth failure. Use the hello reply bytes as-is.
- Inter-packet delay: this repo uses 15 ms. rusq 7 ms and ValdikSS 20 ms are secondhand (`docs/PROTOCOL.md:755-769`). Too fast on LX gives holds and resends.
- Wrong bit order on X6 gives mirrored 8-pixel groups that look like noise (`docs/PROTOCOL.md:1096-1099`).
- X6 4bpp grayscale: parzivail and tinyprint-x6h disagree on nibble order. Not implemented (`docs/PROTOCOL.md:1198-1205`).
- `CLAUDE.md` warns that the protocol layer is hardware-sensitive. Tests encode observed behavior only.

## 11. Example byte sequences

X6 job, density 3 (speed 16, energy 24000), feed 64 px. Frames built from the repo's framing and CRC rules. The `AF` CRC `79` and the scanline CRC `08` were computed by me, not by repo tests.

```
51 78 BD 00 01 00 10 70 FF            set speed 16
51 78 AF 00 02 00 C0 5D 79 FF         set energy 24000
51 78 BE 00 01 00 01 07 FF            apply energy
51 78 A2 00 30 00 <48 x 00> 00 FF     blank lead row (CRC of zeros = 00)
51 78 A2 00 30 00 01 <47 x 00> 08 FF  row with only leftmost pixel black (LSB bit 0 of byte 0)
51 78 A1 00 02 00 40 00 5B FF         feed 64 px
(wait 5 s, disconnect)
```

Pinned in the repo tests: `51 78 A1 00 02 00 40 01 5C FF` (`packets.rs:99-102`), `51 78 AF 00 02 00 E0 2E 89 FF` (`:112`), `51 78 BD 00 01 00 20 E0 FF` (`:129`), `51 78 BE 00 01 00 01 07 FF` (`:146`).

X6 notifications (`notifications.rs:47-48`):
```
51 78 AE 01 01 00 10 70 FF   buffer full
51 78 AE 01 01 00 00 00 FF   ready
```

LX job, 322 packets (`docs/PROTOCOL.md:290-296`, `581-585`, `packets.rs` tests):
```
5A 01 00 00 00 00 00 00 00 00 00 00      hello
5A 01 00 00 AA BB CC 11 22 33 00 00      reply, MAC AA:BB:CC:11:22:33
5A 0A 5E 2A 00 FF 91 0C 7D 42 B3 08      challenge (MAC 11:22:33:44:55:66)
5A 0B 40 05 98 3D BC CA F6 25 B2 0B      response
5A 0B 01                                 auth ok
5A 0C 03                                 density 3
5A 04 01 42 00 00                        start, 0x0142 = 322 packets
55 00 00 <96 bytes> 00                   raster index 0
55 00 01 <96 bytes> 00                   raster index 1
...
5A 06 01 42                              finished
5A 04 01 42 01 00                        end
```
The auth vector `MAC 11 22 33 44 55 66` / challenge `5E 2A 00 FF 91 0C 7D 42 B3 08` gives the response above. The doc says it was computed with the repo's code (`docs/PROTOCOL.md:556-589`).

## 12. Relevance to X5h

- The repo has no "X5h" entry. No name rule would claim `X5h-14DB`. `from_device_name("X5h-14DB")` returns `None` (`model.rs:31-39`).
- `X5h-14DB` looks like the cat/X6h style (`X6h-XXXX`). So the X6 protocol is the best guess. This is an inference, not stated in the repo.
- Likely facts if X5h is cat-family:
  - Service `0xAE30`, write `0xAE01`, notify `0xAE02`, write without response.
  - Frame `51 78 cmd 00 len_le payload crc8 FF`, CRC8 poly `0x07`.
  - 384 dots, 48 bytes per row, bit-reversed rows (leftmost = LSB), 1 = black.
  - Sequence: `BD`, `AF`, `BE`, blank lead row, `A2` rows with 15 ms gap, `A1` feed, then wait.
  - Pause on `AE` buffer-full `10`, resume on `00`.
- Discovery: the printer might also advertise `0xAF30` or `0xAE30`. In a Python library, match name prefix `X5h-` and also check these services.
- Not validated: the repo never ran against an X5h. If X5h uses `0xFFE6/FFE1/FFE2`, it would be LX-like instead. Check the GATT table after connect.
- Settle time: the repo uses 5 s after the last frame because there is no completion signal. A Python library should do the same, or poll if a battery/status frame is found.

## 13. Open questions

- Whether X5h is X6-compatible. Not in the repo. Confirm with a GATT dump and a test print.
- Real DPI of X6 is not stated. 384 dots is assumed.
- No X6 status, battery, paper or temperature frames are decoded. The family has more commands (quality `A4`, dpi, device info, LZO scanline) with no bytes given here. See parzivail's notes (not vendored).
- Is `BD` speed range above 32 safe? 32 is the highest value the repo uses (`job.rs:43-44`).
- Is `BE` (apply energy) needed? The repo sends it "since the energy may not latch without it" (`docs/PROTOCOL.md:1074`).
- Is the 5 s settle needed on other platforms? Tested on one unit only (`docs/PROTOCOL.md:1160-1166`).
- Receive CRC on X6 frames is not verified by the repo.
- Sources disagree on X6 4bpp nibble order (`docs/PROTOCOL.md:1198-1205`).
- LX: the meaning of the trailing `00` in raster frames, and byte 5 of print start/end, is unknown.
- LX: 15 ms vs 7 ms vs 20 ms inter-packet delay, none principled.
- Statements about rusq, ValdikSS, paradon, parzivail, kitty-printer, tinyprint-x6h are secondhand.
