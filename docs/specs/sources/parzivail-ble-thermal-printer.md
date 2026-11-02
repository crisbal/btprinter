# parzivail: Documenting the X6h Mini BLE Thermal Printer

Notes: The article text is the main source. The Cat-Printer code (linked from the article) fills gaps in the print sequence. Items marked "(Cat-Printer)" come from that code, not from the article. Items marked "(inferred)" are my own conclusions.

## 1. Source

- Name: "Documenting the X6h Mini BLE Thermal Printer", by parzivail. Posted 2025-11-11.
- URL: https://parzivail.github.io/ble-thermal-printer/
- Post source: https://github.com/parzivail/parzivail.github.io/blob/main/_posts/2025-11-11-ble-thermal-printer.md
- Language: prose article. The author tested with a C# command-line app (not published on the page).
- License: none declared on the repo (GitHub API returns null).
- Last commit date: repo last pushed 2025-12-17 (GitHub API).
- Purpose: reverse-engineer the BLE protocol of the "cat" style printer X6h, from the Tiny Print and iPrint Android apps plus a BLE sniffer. The article covers the packet format, a few commands, scanline compression, and flow control.
- Linked sources used here:
  - Printer parameter table (CSV, Tiny Print 1.3.62): https://gist.github.com/parzivail/6590b233e1f3eec4f7a889919d5189b8 (raw: https://gist.githubusercontent.com/parzivail/6590b233e1f3eec4f7a889919d5189b8/raw)
  - Cat-Printer (Python, GPL-3.0 repo, commander file is CC0): https://github.com/NaitLee/Cat-Printer
    - https://github.com/NaitLee/Cat-Printer/blob/main/printer.py
    - https://github.com/NaitLee/Cat-Printer/blob/main/printer_lib/commander.py
    - https://github.com/NaitLee/Cat-Printer/blob/main/printer_lib/models.py
  - Other links on the page: kitty-printer web app https://print.unseen-site.fun/, JADX, Tiny Print https://play.google.com/store/apps/details?id=com.frogtosea.tinyPrint, iPrint https://play.google.com/store/apps/details?id=com.frogtosea.iprint.
- Decompiled app classes named by the article: `com.lib.blueUtils.BluetoothOrder` (hardcoded messages), `com.lib.blueUtils.BluetoothUtils` (WiFi, battery), `com.lib.blueUtils.PrintDataUtils` (1-bit and 4-bit conversion, compression), `com.Utils.PrinterModel` (per-model options), `com.Utils.PrintModelUtils` (per-printer configs).

## 2. Supported printers

- The author's printer: X6h (distinct from X6H). Print head clone of Seiko LTP02-245-13. MCU Zhuhai Jieli AC6956C. Stepper driver Sytatek SA8833. 384 dots per line (48 bytes at 1bpp).
- The gist lists about 160 models, keyed by `modelNo` and a BLE name prefix `headName` (for example `X5h-`). The gist is the Tiny Print 1.3.62 list.
- All X5/X6/X7-class rows have `devdpi` = 200, `printSize` = 384, `size` = 384 (dots). Paper width is not stated in the article.
- Rows for the X family (columns trimmed; full header is in section 10):

| modelNo | headName | imgMTU | imgPrintSpeed | interval | deepenEnergy | grayDeepenEnergy | grayScale | grayPrint | newCompress | hasId | useSPP | textEnergy | textPrintSpeed | thinEnergy | tattooEnergy |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| X5 (row 1) | X5- | 123 | 10 | 6 | 7500 | 0 | 1 | False | True | True | False | see s.10 | 10 | 7500 | 7500 |
| X5 (row 2) | X5- | 123 | 30 | 6 | 7500 | 0 | 1 | False | True | True | False | see s.10 | 10 | 7500 | 7500 |
| X5H | X5H- | 180 | 10 | 4 | 9500 | 5800 | 0.9 | True | True | True | True | 9500 | 10 | 9500 | 9500 |
| X5HP | X5HP- | 180 | 10 | 4 | 9500 | 7500 | 0.9 | True | True | True | True | 9500 | 10 | 9500 | 9500 |
| X5h | X5h- | 180 | 10 | 4 | 5000 | 4715 | 0.9 | True | True | True | True | 5000 | 10 | 5000 | 5000 |
| X6h | X6h- | 180 | 10 | 4 | 5000 | 4715 | 0.9 | True | True | True | True | 5000 | 10 | 5000 | 5000 |
| X2h | X2h- | 180 | 10 | 4 | 5000 | 4100 | 0.9 | True | True | True | True | 5000 | 10 | 5000 | 5000 |
| X7h | X7h- | 180 | 10 | 4 | 5000 | 4100 | 0.9 | True | True | True | True | 5000 | 10 | 5000 | 5000 |
| X6H | X6H- | 180 | 10 | 4 | 9500 | 5800 | 0.9 | False | True | True | True | 9500 | 10 | 9500 | 9500 |

  The last columns of this table are shifted. Section 10 has the correct mapping from the raw rows. Trust section 10.
- Other X-family models in the gist: X1 (576 dots), X2H, X6, X6HP, X7, X7H, X7HP (20000 energies), X5HP, and others (X8, X9, X100 and so on, per the WebFetch summary; I did not verify these rows).
- Other families in the gist: GB01, GB02, GB03, CMT-0510, GV-MA211, SC03, FL01, KF-5, M01, XW001/2/3 (PR20-, PR30- with 576 dots, 300 dpi), JX001, JXM800 (1600 dots), and more.
- Cat-Printer model list (paper_width default 384): `_ZZ00 GB01 GB02 GB03 GT01 MX05 MX06 MX08 MX09 MX10 MX11 PD01 YT01 SC03h MXTP` (https://github.com/NaitLee/Cat-Printer/blob/main/printer_lib/models.py). It does not list X5h.

## 3. Connection

- Transport: BLE GATT.
- Discovery: not described in the article. Cat-Printer scans and picks devices by name prefix (Cat-Printer; `scan_time` 4.0 s, `connection_timeout` 5.0 s).
- Print service: `0000ae30-0000-1000-8000-00805f9b34fb`
- Write characteristic: `0000ae01-0000-1000-8000-00805f9b34fb`
- Notify (read) characteristic: `0000ae02-0000-1000-8000-00805f9b34fb`
- Write type: the article does not say. Cat-Printer uses bleak `write_gatt_char(char, chunk)` with the default (with response) and sleeps 0.02 s after each write (Cat-Printer printer.py `flush`). The local scan file says `ae01` is write-without-response, so use without response (inferred).
- MTU and chunk size: not in the article. Cat-Printer uses `mtu = 200` bytes per write (default). The gist has `imgMTU` = 180 for the X5h/X6h class and 123 for X5/X6/X7 (non-H), with `canChangeMTU` = True. So 180-byte chunks are the app value for X5h.
- Cat-Printer starts notifications on `ae02` right after connect, and uses them for flow control.

## 4. Packet format

Source: article section "Packet Format".

```
| 51 78 | CMD | DIR | LEN_lo LEN_hi | PAYLOAD... | CRC8 | FF |
```

| Field | Size | Value |
|---|---|---|
| Magic | 2 | `51 78` (LE U16 0x7851) |
| Command id | 1 | see section 5 |
| Direction | 1 | 0x00 host to printer, 0x01 printer to host (the author marks this with a question mark) |
| Payload length | 2 | little-endian U16 |
| Payload | LEN | command specific |
| CRC8 | 1 | over the payload only |
| Terminator | 1 | always `FF` |

- Example from the article: `51 78 A4 00 01 00 35 8B FF` (Quality command, payload `35`, CRC `8B`).
- Some models prefix the whole message with `0x12` (article). Cat-Printer sends the start command with this prefix on "new kind" printers: `12 51 78 A3 00 01 00 00 00 FF`.
- Some packets use a hardcoded invalid CRC (the Print command, see section 5).
- Cat-Printer `make_command` limits the payload to 255 bytes and writes the length high byte as 0.

CRC8: polynomial 0x07, init 0x00, no reflection, no final xor. I verified this against the table below and the article example (CRC of `35` is `8B`).

```python
def crc8(data):
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc
```

Lookup table (index = byte value; from Cat-Printer commander.py, identical to my computed table). Use `crc = table[crc ^ byte]`.

```
00 07 0E 09 1C 1B 12 15 38 3F 36 31 24 23 2A 2D
70 77 7E 79 6C 6B 62 65 48 4F 46 41 54 53 5A 5D
E0 E7 EE E9 FC FB F2 F5 D8 DF D6 D1 C4 C3 CA CD
90 97 9E 99 8C 8B 82 85 A8 AF A6 A1 B4 B3 BA BD
C7 C0 C9 CE DB DC D5 D2 FF F8 F1 F6 E3 E4 ED EA
B7 B0 B9 BE AB AC A5 A2 8F 88 81 86 93 94 9D 9A
27 20 29 2E 3B 3C 35 32 1F 18 11 16 03 04 0D 0A
57 50 59 5E 4B 4C 45 42 6F 68 61 66 73 74 7D 7A
89 8E 87 80 95 92 9B 9C B1 B6 BF B8 AD AA A3 A4
F9 FE F7 F0 E5 E2 EB EC C1 C6 CF C8 DD DA D3 D4
69 6E 67 60 75 72 7B 7C 51 56 5F 58 4D 4A 43 44
19 1E 17 10 05 02 0B 0C 21 26 2F 28 3D 3A 33 34
4E 49 40 47 52 55 5C 5B 76 71 78 7F 6A 6D 64 63
3E 39 30 37 22 25 2C 2B 06 01 08 0F 1A 1D 14 13
AE A9 A0 A7 B2 B5 BC BB 96 91 98 9F 8A 8D 84 83
DE D9 D0 D7 C2 C5 CC CB E6 E1 E8 EF FA FD F4 F3
```

Cat-Printer note: its Cat-Printer commands all use direction byte 0x00 and the 2-byte length with a zero high byte.

## 5. Command reference

Article table, plus Cat-Printer usage. All frames use the format in section 4.

| Name | Id | Payload | Description | Response |
|---|---|---|---|---|
| Feed Paper | `A1` | LE U16 pixels | Feed paper. Cat-Printer ends a job with `feed_paper(128)`. | not described |
| Retract Paper | `A0` | LE U16 pixels | Retract paper (Cat-Printer only, not in the article). | not described |
| Set Feed Speed | `BD` | U8 speed divisor, smaller is faster | Also affects print quality via heat time. Cat-Printer: value below 4 stops the paper from moving on its printer. Default speed 32 in Cat-Printer; resets to 8 at the end. | not described |
| Print | `BE` | U8 print type, or {U8 print type, U8 gray depth} | Selects the print mode (tables below). Cat-Printer sends `BE` with payload `01` as "apply energy". | not described |
| Quality | `A4` | U8 quality | Quality 0x31..0x35. Cat-Printer sends `A4` payload `32` (50) and calls it "set dpi as 200". | not described |
| Energy | `AF` | LE U16 printhead energy | Cat-Printer: max 0xFFFF, default about 0x3000. | not described |
| Device Status | `AE` | see section 8 | Printer to host flow-control message. | n/a |
| Gray compressed scanline | `CF` | see section 6 | 4bpp LZO scanline. | not described |
| Binary compressed scanline | `CE` | see section 6 | 1bpp LZO scanline. | not described |
| Binary raw single scanline | `A2` | raw bytes (48 for 384 dots) | One bitmap line, uncompressed. | not described |
| Binary compressed single scanline | `BF` | Unknown | | |
| Lattice | `A6` | 11 bytes (see below) | Start and end markers. | not described |
| Device Info | `A8` | Unknown; Cat-Printer sends payload `00` | | not described |
| Device ID | `BB` | Unknown | | |
| Device State | `A3` | Unknown; Cat-Printer sends payload `00` | Called "start printing" on old printers (see below). | not described |
| Update Device | `A9` | Unknown; Cat-Printer sends payload `00` | Seems to refresh state and apply config. | not described |
| Battery Level | `BA` | Unknown | | |

Print type values (article):

| Value | Mode |
|---|---|
| 0x00 | Image |
| 0x01 | Text |
| 0x02 | Tattoo |
| 0x03 | Label |

Print bit depth values (article):

| Value | Mode |
|---|---|
| 0x00 | "Gray8" |
| 0x01 | "Gray16" |

Print command hardcoded CRC (article): (Text, Gray8) uses CRC `0x15`. (Text, Gray16) uses CRC `0x12`. These are not the valid CRCs. The article gives no rule for Image, Tattoo, or Label types. A normal CRC for payload `01 00` would be computed as usual; compute it with the table (inferred).

Quality values (article):

| Value | Level |
|---|---|
| 0x31 | Quality 1 (worst) |
| 0x32 | Quality 2 |
| 0x33 | Quality 3 |
| 0x34 | Quality 4 |
| 0x35 | Quality 5 (best) |

Some printers use another mapping: 0x1 "Deepen Concentration", 0x3 "Moderation Concentration", 0x5 "Thin Concentration".

Lattice frames (article and Cat-Printer, with valid CRC):

- Start: `51 78 A6 00 0B 00 AA 55 17 38 44 5F 5F 5F 44 38 2C A1 FF`
- End: `51 78 A6 00 0B 00 AA 55 17 00 00 00 00 00 00 00 17 11 FF`

Old-style "start printing" (Cat-Printer): `51 78 A3 00 01 00 00 00 FF`. New-style: `12 51 78 A3 00 01 00 00 00 FF`.

## 6. Image pipeline

From the article:

- Two data modes: raw 1bpp lines, and compressed lines (1bpp or 4bpp).
- Each scanline is sent as its own command. For a 384-dot head: 48 bytes (1bpp) or 192 bytes (4bpp) per line.
- 1bpp bit order: the leftmost pixel is the least significant bit. The 8th pixel is the most significant bit. So LSB first.
- 4bpp: the low nibble is the leftmost pixel. The high nibble is the next pixel to the right.
- Bit polarity: the article does not state it. Cat-Printer takes PBM data (1 = black, MSB first), reverses the bits of each byte, and sends it. So 1 = black (printed dot) (inferred from Cat-Printer).
- Compression: LZO (the app uses MiniLZO). The compressed payload layout:

```
| EF BE | 34 12 | FF ...
  |       |       compressed bitmap data
  |       compressed size (LE U16)
  uncompressed size (LE U16)
```

  The example bytes are placeholders in the article. The bytes `EF BE` are an example uncompressed size (0xBEEF), not a magic. Layout is: uncompressed size (U16 LE), compressed size (U16 LE), data (inferred from the text; the article's own diagram labels).
- Commands: `CE` for 1bpp compressed, `CF` for 4bpp (gray) compressed, `A2` for raw 1bpp. The article does not show a complete frame of a compressed line.
- Printers with the `newCompress` flag need zlib compression instead of LZO. The author did not test it. In the gist, X5h, X6h and all X-class rows have `newCompress` = True. Yet the author's X6h works with LZO (article). See open questions.
- The first row must be all zeroes (white). Otherwise there are printing artifacts.
- Raw lines: same line data, no compression header, so a 48-byte payload in an `A2` command (article, and Cat-Printer `draw_bitmap`).
- Resizing, grayscale conversion, dithering: not covered by the article. The author did not gamma-correct the 4bpp prints (depends on speed, energy, paper). Cat-Printer lets ImageMagick resize to the paper width and dither to monochrome.
- Gray pixel meaning (0 = black or white) in 4bpp: not stated.
- The gist has `grayScale` 0.9 and `grayPrint` for X5h-class printers (4-bit gray support). `grayPrint` is False for X6H and True for X5H, X5h, X6h.

## 7. Print sequence

The article does not give a full sequence. It says only that some printers need start and end lattice around the data and that the author's X6h does not. Cat-Printer gives this sequence (Cat-Printer printer.py `_prepare`, `_print_bitmap`, `_finish`):

1. Connect, start notifications on `ae02`.
2. `A3` get device state (payload `00`).
3. Start printing: old `51 78 A3 00 01 00 00 00 FF`, or new `12 51 78 A3 00 01 00 00 00 FF` (new kind, e.g. GB03).
4. `A4` payload `32` ("dpi 200").
5. `BD` set speed (default 32).
6. `AF` set energy (optional).
7. `BE` payload `01` (apply energy).
8. `A9` update device (payload `00`).
9. Flush.
10. `A6` start lattice.
11. One `A2` command per image line (bits reversed, 48 bytes for 384 dots).
12. `A6` end lattice.
13. `BD` speed 8.
14. `A1` feed 128 pixels. (MX05..MX10 use 128 blank lines instead.)
15. `A3` get device state, then flush.

Flow control (article and Cat-Printer):

- Printer notification `51 78 AE 01 01 00 10 70 FF` means pause: stop sending.
- Printer notification `51 78 AE 01 01 00 00 00 FF` means resume.
- Cat-Printer: buffers output, writes in `mtu`-sized chunks (200), sleeps 0.02 s after each chunk, and polls every 0.2 s while paused. It flushes when the buffer exceeds 16 chunks.
- How the job end is detected: not described. Cat-Printer does not wait for a completion notification.

The article-only method for the author's X6h (inferred): send Print `BE` with type and depth, then compressed lines, with the first line blank. The exact order is not documented.

## 8. Printer status and notifications

- Device Status `AE`, direction 1 (printer to host). Payload one byte.
  - `10`: RX buffer full, stop sending. Frame `51 78 AE 01 01 00 10 70 FF`.
  - `00`: can send again. Frame `51 78 AE 01 01 00 00 00 FF`.
- Battery (`BA`), device state (`A3`), device info (`A8`), device id (`BB`): the article says "Unknown". The app class `BluetoothUtils` handles battery (and WiFi) messages; the layout is not given.
- Paper out, lid open, overheat: Not covered by this source.

## 9. Settings

- Energy (`AF`): LE U16. Article gives no range. Cat-Printer says range 0x0000..0xFFFF, default about 0x3000. Cat-Printer CLI defaults to 0x6000 (see its code) or 0x4000 for some choices.
- Gist app energy values for X5h: deepenEnergy 5000, moderationEnergy 5000, thinEnergy 5000, grayDeepenEnergy 4715, grayModerationEnergy 4715, grayThinEnergy 4715, textEnergy 5000, tattooEnergy 5000. The raw X5h row has textEnergy 8000 (see section 10).
- Speed (`BD`): U8 divisor, smaller is faster. Gist `imgPrintSpeed` = 10 for X5h, `textPrintSpeed` = 10, `grayImageSpeed` = 40, `interval` = 4, `slowInterval` = 0. Cat-Printer default 32, end value 8, values below 4 may stall.
- Quality (`A4`): 0x31..0x35 on most printers; 0x01/0x03/0x05 on some.
- Feed (`A1`): LE U16 pixels.
- Lattice (`A6`): fixed start and end frames. Not needed on the author's X6h.
- Print type and gray depth: see section 5.

## 10. Model differences and quirks

- X6h and X6H are different models with different parameters (article and gist).
- Some models prefix every message with `0x12`.
- Some printers need the lattice start and end commands. The author's X6h does not.
- `newCompress` printers want zlib (untested).
- Print command CRC is hardcoded and invalid for Text types (0x15 for Gray8, 0x12 for Gray16).
- First scanline must be white.
- 4bpp data is not gamma-corrected by the author.
- Quality mapping differs by model (see section 5).
- Cat-Printer quirks: MX05, MX06, MX08, MX09, MX10 break on the feed command (it uses blank lines). GB03 uses the new start command (`12` prefix).
- Gist header (columns): `modelNo, A4XII, addMorPix, addMorePixNum, autoLabelCheck, backPaperNum, canChangeMTU, canPrintLabel, corePrint, d1key, deepenEnergy, detectionValue, devdpi, grayDeepenEnergy, grayImageSpeed, grayModerationEnergy, grayPrint, grayScale, grayThinEnergy, hasId, headName, imgMTU, imgPrintSpeed, interval, labelDevice, labelDeviceSize, labelValue, lzoVersion, model, moderationEnergy, newCompress, newFormat, oneLength, paperNum, paperSize, printSize, showElectricityModel, size, slowInterval, tattooEnergy, tattooPaper, tattooSpeed, textEnergy, textPrintSpeed, thinEnergy, useNewActivation, useSPP`
- Gist raw rows (copied):
  - `X5h,False,True,-1,False,40,True,True,False,,5000,1,200,4715,40,4715,True,0.9,4715,True,X5h-,180,10,4,False,0,1,,0,5000,True,False,8,2,384,384,1,2,50,0,False,0,8000,10,5000,False,True`
  - `X6h,False,True,-1,False,40,True,True,False,,5000,1,200,4715,40,4715,True,0.9,4715,True,X6h-,180,10,4,False,0,1,,0,5000,True,False,8,2,384,384,1,2,50,0,False,0,8000,10,5000,False,True`
  - `X5H,False,True,-1,False,40,True,True,False,,9500,1,200,5800,40,5800,True,0.9,5800,True,X5H-,180,10,4,False,0,1,,0,9500,True,False,8,2,384,384,1,2,50,0,False,0,9500,10,9500,False,True`
  - `X5,False,True,-1,False,40,True,True,False,,7500,1,200,0,40,0,False,1,0,True,X5-,123,10,6,False,0,1,,0,7500,True,False,8,2,384,384,0,2,0,0,False,0,13000,10,7500,False,False`
- Mapping the X5h row to the header (my reading, by position): the 8000 sits in the `tattooPaper`... no: positions are `showElectricityModel`=1, `size`=2, `slowInterval`=50, `tattooEnergy`=0, `tattooPaper`=False, `tattooSpeed`=0, `textEnergy`=8000, `textPrintSpeed`=10, `thinEnergy`=5000, `useNewActivation`=False, `useSPP`=True. So correct values for X5h: textEnergy 8000, textPrintSpeed 10, thinEnergy 5000, useSPP True, hasId True, paperNum 2, `oneLength` 8, `printSize` 384, `size` 384, `showElectricityModel` 1 (shows battery level), `backPaperNum` 40, `interval` 4, `imgMTU` 180, `lzoVersion` empty, `newFormat` False, `newCompress` True. Use these over the trimmed table in section 2 where they differ (the trimmed table's last columns were shifted: the 8000 is `textEnergy`, not tattoo).
  - Also `useSPP` = True for the X-H class: it may mean the Classic Bluetooth SPP is used by the app on those models. Not explained by the source.
  - `canChangeMTU` = True and `imgMTU` = 180 for X5h.

## 11. Example byte sequences

All from the article or Cat-Printer commander. Frames are hex.

- Quality 5 (article): `51 78 A4 00 01 00 35 8B FF`
- Pause notification: `51 78 AE 01 01 00 10 70 FF`
- Resume notification: `51 78 AE 01 01 00 00 00 FF`
- Start lattice: `51 78 A6 00 0B 00 AA 55 17 38 44 5F 5F 5F 44 38 2C A1 FF`
- End lattice: `51 78 A6 00 0B 00 AA 55 17 00 00 00 00 00 00 00 17 11 FF`
- Old start printing: `51 78 A3 00 01 00 00 00 FF`
- New start printing: `12 51 78 A3 00 01 00 00 00 FF`
- Built with `make_command` (computed with the CRC above, direction 0):
  - Apply energy: `51 78 BE 00 01 00 01 07 FF`
  - Quality/dpi 50: `51 78 A4 00 01 00 32 9E FF`
  - Feed 128: `51 78 A1 00 02 00 80 00 B6 FF`.
  - Speed 8: `51 78 BD 00 01 00 08 38 FF` (table[0x08] = 0x38).
- A raw line: `51 78 A2 00 30 00 <48 bytes> <crc> FF`.
- No full print job capture is published in the article.

## 12. Relevance to X5h

- The gist has a row for `X5h-` (headName). Settings: 384 dots, 200 dpi, `imgMTU` 180, `imgPrintSpeed` 10, `interval` 4, energies about 5000 (gray 4715), `grayPrint` True, `grayScale` 0.9, `newCompress` True, `useSPP` True, `hasId` True.
- X5h shares the parameters with X6h, the printer the author reverse-engineered. So the article is the closest source for X5h.
- Same service `ae30`, write `ae01`, notify `ae02` as the local scan of the user printer.
- Start with the raw 1bpp path: 48 bytes per line, LSB first, `A2` commands, flow control from `AE` notifications. This avoids LZO and zlib.
- Send a first blank line to avoid artifacts.
- The name prefix is `X5h-`. A library should match the prefix, not the full name. See `device-scan-x5h.md` in this folder: the local scan shows `X5h-0000`, not `X5h-14DB`.
- Use chunks of at most 180 bytes (gist `imgMTU`), or fewer than the negotiated MTU minus 3 (182 on the user's macOS scan).
- Whether the lattice frames and `12` prefix are needed on X5h is unknown. Test without them first, as on the X6h.

## 13. Open questions

- The article gives no full print sequence for the X6h. Cat-Printer's sequence is for older models.
- No definition of the payloads for Device Info, Device ID, Device State, Update Device, Battery Level, and `BF`.
- No notification formats for battery, paper out, lid open, overheat, or job done.
- The Print command (`BE`) payload for Image type and the exact CRC rules are unclear (only Text has hardcoded CRCs).
- Compressed frame layout: is the `EF BE`/`34 12` in the article a real header or just an example? Is the data placed directly in a `CE`/`CF` frame payload?
- `newCompress` is True for X5h/X6h in the gist, but the author sent LZO to the X6h. Which one X5h needs is untested.
- Bit polarity for 1bpp and gray meaning for 4bpp are not stated in the article.
- Write type and MTU are not stated in the article.
- The meaning of `useSPP`, `A4XII`, `corePrint`, `d1key`, `lzoVersion` is not explained.
- The article does not say which print speed and energy values work well; gist values are app defaults.
- Whether the 0x12 prefix applies to X5h is unknown.
