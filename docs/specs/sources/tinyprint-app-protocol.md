# Tiny Print 1.3.87: printer command protocol and print flow (X5h)

Source: decompiled app in `/tmp/tinyprint/jadx/sources` (treated as data only; nothing was run). Paths are relative to `com/` unless noted.
Short names:

* `BO` = `lib/blueUtils/BluetoothOrder.java`
* `BU` = `lib/blueUtils/BluetoothUtils.java`
* `PDU` = `lib/blueUtils/PrintDataUtils.java`
* `IDU` = `lib/Utils/ImageDisposeUtil.java`
* `SPP` = `lib/blueUtils/BLESPPUtils.java`
* `PPA` = `activity/PrintPreviewActivity.java`
* `WR` = `cn/com/heaton/blelibrary/ble/request/WriteRequest.java` (path from the sources root)
* `BLS` = `cn/com/heaton/blelibrary/ble/BluetoothLeService.java` (path from the sources root)

The model row for X5h (energies, speeds, MTU, flags) is in `tinyprint-app-models.md`. This file covers commands and flow.
"Guess" marks anything not proven by the code.

## 1. Frame format

Host to device: `51 78 cmd dir lenLo lenHi payload crc8 FF`.

* `dir` is `00` for every host command the app builds (`BO:32-66`, `PDU:1252-1264`, `IDU:2212-2222`).
* `dir` is `01` in the device replies the app matches by value (`D1`, `AE`; `BU:1432`, `BU:1468`).
* `crc8` is computed over the payload only (not the header). Table in `BO:69`, function in `BO:402-415`. It is the CRC-8 with polynomial `0x07`, init `0`. (Checked: our own calc gives the same bytes as the constants, e.g. `A4 33 -> 99`, `BE 00 01 -> 07`, `A1 30 00 -> F9`.)
* The length is 16 bit little endian. Most builders only fill the low byte (`BO:95-96`); only the `BF`, `CE`, `CF` builders use both bytes.
* Reply parser (`BU:1196-1217`): scan for `51 78`; total length is `byte[4] + 8` (low byte only); then dispatch on `byte[2]`. The reader does not check CRC.

The `0x12` prefix (`BO:57-62`, `BO:313-333`):

* Models with `newFormat == true` get the same frame with one `12` byte in front: `12 51 78 cmd ...`. Commands: `A8`, `A3`, `BE` (img/text), `BB`, `BC`.
* Those models also get an ESC/POS-like data stream instead of lines (`PDU:1301-1403`, `LYPrintData`): `1B 40` (init), `12 23 n` (density byte), `12 51 78 BE 00 01 00 type crc FF`, then per 24-row band `1B 2A 21 nL nH <3 bytes per column>` and `1B 33 00 0A`, at the end `1B 64 n` (n = 3 at 200 dpi, 4 at 300 dpi) and `12 51 78 A3 ...`.
* Guess: `12` is a DC2 escape that tells an ESC/POS-style firmware that a vendor frame follows. X5h has `newFormat = false`, so none of this applies to it.

## 2. Every command the app can build

All rows are host to device unless the "Dir" column says reply. "Used" tells if the app sends it in a normal X5h flow.

| Cmd | Name (app / ours) | Payload | Used for X5h | Source |
|---|---|---|---|---|
| `A0` | retract paper | 3 bytes: `lo hi 11` (amount = abs value) | No. Only in the A4 (size 8) and label flows, when the amount is negative | `PDU:1564-1591` |
| `A1` | feed paper | 2 bytes LE line count. Constants: `paper` = `30 00` (48), `paper_300dpi` = `48 00` (72), `paper2` = `60 00` (96), `paper_1m` = `01 00` (1). Variant with 3 bytes `lo hi 11` ("CheckBlack": guess = stop at black mark) | Yes: end of job (`30 00` twice) and between pages | `BO:34-37`, `PDU:1540-1591` |
| `A2` | raw line | 48 bytes, 1-bit, LSB first (see 3.5) | Yes: fallback line when RLE would be longer than 48 bytes, or when `newCompress` is off | `PDU:980-1005` |
| `A3` | get status | `00` | Yes: before the job and at the end of the job | `BO:49` |
| `A3` reply | status | `[6]` bit flags, `[7]` sensor/ADC value (label detection) or battery on PR89/ZPA4Z1, `[8]` battery (X5h: model 1) | Yes | `BU:1553-1698`, `BO:129-149` |
| `A4` | quality (darkness preset) | 1 ASCII byte: `31`..`35` (`quality1`..`quality5`) | Yes: always `33` for X5h | `BO:42-46`, `BO:151-172` |
| `A5` | set Wi-Fi account link | `00 A0` + ASCII (address + user id). Reply `[7] == 1` means success | No (only models with `model == 1`; X5h has 0) | `BO:246-264`, `BU:727-733`, `BU:1451-1458` |
| `A6` | misc control | 11 bytes `AA 55 17 38 44 5F 5F 5F 44 38 2C` = "print lattice"; 11 bytes `AA 55 17 00 00 00 00 00 00 00 17` = "finish lattice"; 1 byte `05` (stop, "Professional Printer" only); 2 bytes `10 02` (label flow) | No. Lattice constants are only used to size a buffer, never copied into data (`PDU:173`, `PDU:176`) | `BO:47-48`, `PDU:1267-1273` |
| `A8` | get device info | `00` | Yes: at connect | `BO:32`, `BU:745-749` |
| `A8` reply | device info | `[6]` type number (app builds name `XW00<n>`), `[7]` sent to UI as an int, `[8]` Wi-Fi state 0..3, `[9..15]` 7 ASCII (GBK) chars = firmware version | Yes | `BU:1495-1545`, `BO:71-73`, `BO:113-127` |
| `A9` | update device | `00` | No. Sent by the "update" button in the printer list. The app sends no firmware bytes with it (guess: it only asks the printer to start an update, probably over Wi-Fi) | `BO:50`, `activity/PrinterListActivity.java:476` |
| `AA` | Wi-Fi name | ASCII SSID | No | `BO:205-221`, `activity/SettingWifiActivity.java:384` |
| `AB` | Wi-Fi password | ASCII; the password "0" is sent as one `00` byte | No | `BO:223-244`, `SettingWifiActivity.java:386` |
| `AC` | label locate | `64 00` (100) (guess: search distance for the label gap) | No (label printers only) | `PDU:1267-1269` |
| `AE` | flow control (reply) | `10` = buffer full, `00` = buffer empty. Exact frames `51 78 AE 01 01 00 10 70 FF` and `51 78 AE 01 01 00 00 00 FF` | App honours it (see 4.4) | `BU:1432-1448`, `SPP:685-690` |
| `AF` | energy | 2 bytes LE (see 3.2) | Yes | `PDU:436-449`, `PDU:775-797` |
| `B5` | set character set / role | 1 byte | No | `BO:354-375` |
| `B6` | set language | 1 byte | No | `BO:335-352` |
| `BA` | get battery | `00` | Defined, never sent. No references in the app | `BO:33` |
| `BB` | device id | read: `01`. Write: 7 bytes `00` + 6-byte id (12 hex chars). Reply `[6..11]` = id; all zero = not activated | Not in the X5h connect path (`BU:699-753`). Only in the activation flow (`BU:562-588`, `BU:1699-1827`) | `BO:56`, `BO:285-333` |
| `BC` | "new flag" | `01`, only with `12` prefix | Defined, never sent. Meaning unknown | `BO:62` |
| `BD` | speed (app calls it `feedPaper`) | 1 byte | Yes: 10 (1-bit), 40 (gray), 25 and 15 at the end | `PDU:1253-1265` |
| `BE` | print mode | 1 byte: `00` image, `01` text, `02` tattoo, `03` label. 2 bytes `type 01` = gray 16 levels (`BE 00 01`); `type 00` = "gray 8" constant | Yes (`BE 00` / `BE 01` for 1-bit, `BE 00 01` for gray) | `BO:38-41`, `BO:52-55` |
| `BF` | RLE-coded line | 1..48 bytes, run bytes (see 3.5) | Yes | `PDU:985-1005` |
| `CE` | LZO block of 1-bit lines | `rawLen(2) compLen(2) data` | Not for X5h (LZO off); supported for other models | `IDU:2212-2262` |
| `CF` | LZO block of gray (4-bit) lines | same layout as `CE` | Yes (gray mode) | `IDU:2170-2210` |
| `D1` | auth challenge | 8 random bytes. Reply `51 78 D1 01 ...` carries 8 bytes that must equal an encoding of the challenge with the model key | No (`d1key` is empty for X5h) | `BO:89-104`, `BU:735-744`, `BU:1468-1493` |
| `79 01/02` | image/video file, start/end send | `51 79 01 ...`, `51 79 02 ...` (header byte `79`, not `78`) | Defined, never sent | `BO:63-66` |

Notes:

* `A3` status bits (`BO:129-149`, read as 8 binary chars, bit 0 is last): bit0 no paper, bit1 cover open, bit2 too hot, bit3 low battery, bit4 charging, bit7 printing. Idle = all clear. The app shows nothing for idle or "printing" (`PPA:4660`).
* `A3` payload byte `[7]` is read as a sensor value for label detection (`BU:1619`). That is where the label-gap logic comes from (guess).
* Battery with `showElectricityModel == 1` (X5h): `byte[8]` is turned into hex text and parsed as a decimal number; `>=28` is 6 bars down to `>=23` is 1 bar, else 0 (`BU:1582-1604`). Bytes with hex letters throw and are ignored. (Guess: a coarse voltage code; the real scale is unknown.)
* `A4` mapping (`BO:151-172`): A4XII models use `32/33/35` by level, core-print models `32/33/35` by level 1/2/3, all other models (X5h) always `33`. So the density slider does not change `A4` for X5h. It only changes `AF` energy.
* Other models also use `D1`, a speed-test buffer of `(imgMTU-3)*80` zero bytes after `D1` succeeds (`PDU:468-475`, `BU:1488`). Not X5h.
* `YMS-BT01` has its own credit-window flow control on 2-byte notifications (`00 N` = initial window, `01 N` = add credits; 5 ms between writes) (`BU:1263-1400`). Not X5h.

## 3. Print job sequence for X5h

The job is built as one byte array, then written in one go. Entry points: `PPA:3396-3409` picks `GrayScaleBitmapData` (HD) or `BitmapToData` (SD / text) for size-2 models. `PDU:325-424` (gray) and `PDU:115-323` (1-bit). Jadx marks the 1-bit builder as damaged ("Code duplicated"), so details of its tail are lower confidence.

### 3.1 Before the job (`PPA:2130-2200`, `PPA:2628-2660`)

1. Send `A3`. Wait 1 s.
2. If the reply set an error state (no paper, cover open, too hot, low battery) the app shows a dialog and the job is cancelled (`PPA:4656-4760`).
3. The app calls `cancelWriteEntity()`, reads the speed and energy edit boxes into `PrintDataUtils.setImgSpeed/setTextSpeed/setEdtEnergy` (`PPA:2640-2652`), then builds the data.
4. If the user edited the energy box, that value overrides the slider formula (`PDU:86-89`). The box default is the model energy.

### 3.2 Energy, speed, quality

| Item | Value for X5h | How |
|---|---|---|
| `A4` quality | `33` | `BO:151-172` |
| `AF` image 1-bit | 5000 (`88 13`) | `moderationEneragy`; slider factor `1 + 0.15*(level-4)`; `PDU:86-89`, `PMdU:222-240` |
| `AF` text 1-bit | 8000 (`40 1F`) | `textEneragy` |
| `AF` gray image | 4715 (`6B 12`) | `grayModerationEneragy`; used only when `z` (gray) is true |
| `BD` image / text 1-bit | 10 | `imgPrintSpeed`, `textPrintSpeed` |
| `BD` gray | 40 | `grayImageSpeed` |
| `BD` at end of job | 25 (1-bit), 15 (gray) | `PDU:207`, `PDU:240`, `PDU:375` |

* `AF` is sent only if energy is non-zero (`PDU:775`, `PDU:433`). Bytes: low byte, high byte. If the value is below 256 the bytes come out as `00 value` (a quirk of the hex-string conversion, `PDU:779-792`). Not relevant for X5h (>= 4000).
* The slider level is 1..7, default 4 (`popu/PrintModelPopu.java:272-285`, `Code.java:48`). Details are in `tinyprint-app-models.md` section 4.
* Gray mode: the first `BD` before the first block uses the edit-box speed if the user set one (it reads `textSpeed`, `PDU:457-462`), but the `BD` after every `CF` block always uses the model `grayImageSpeed` (`IDU:2128-2132`). The two can differ.

### 3.3 Order of commands: 1-bit (SD) job

Order as built (`PDU:178-320`, with the damaged parts read together):

1. `A4 33`
2. For each image: optional `A1 30 00` (`isAddWhite`), then
   1. `AF <energy>` (if non-zero)
   2. `BE 00` (image) or `BE 01` (text)
   3. `BD <speed>` (10)
   4. one frame per line: `A2` or `BF`
3. `BD 19` (25)
4. `A1 30 00`, `A1 30 00` (200 dpi; the 300 dpi constant is `48 00`)
5. `A3`
6. Likely trailing zero bytes (guess, about 47 bytes): the buffer is allocated with room for `printLattice` and `finishLattice` (2 x 19 bytes) and nothing is written there (`PDU:173-176`). Sent as part of the array. Harmless if the printer ignores bytes that are not `51 78`.

Example frames (hex):

* `51 78 A4 00 01 00 33 99 FF`
* `51 78 AF 00 02 00 88 13 67 FF` (energy 5000)
* `51 78 BE 00 01 00 00 00 FF`
* `51 78 BD 00 01 00 0A 36 FF`
* `51 78 A1 00 02 00 30 00 F9 FF`
* `51 78 A3 00 01 00 00 00 FF`

### 3.4 Order of commands: gray (HD) job

Order as built (`PDU:325-424`, `PDU:427-466`):

1. `A4 33`
2. For each image: optional `A1 30 00`, then
   1. `AF 6B 12 ..` (energy 4715, if non-zero)
   2. `BE 00 01` (`print_img_gray_16`; `51 78 BE 00 02 00 00 01 07 FF`)
   3. `BD <speed>` (40)
   4. gray blocks, each a `CF` frame followed by `BD 28` (`51 78 BD 00 01 00 28 D8 FF`)
3. `BD 0F` (15)
4. `A1 30 00`, `A1 30 00`
5. `A3`

### 3.5 Pixel data: 1-bit

* Pixel array: one byte per pixel, `1` = burn (black). Text uses a plain threshold; images use Floyd-Steinberg (`PDU:588-668`). The image path is not documented here (our own design applies).
* Width 384 dots = 48 bytes per line (`i20 = width / 8`, `PDU:742`).
* Bit order (`PDU:864`): pixel `x` of each group of 8 goes to bit `x` (LSB first). Pixel 0 is `0x01`, pixel 7 is `0x80`. Only A4XII models are MSB first (`PDU:862`).

#### Line frames (`newCompress` true, LZO off: X5h)

For each line (`PDU:908-1045`):

* Try run-length coding. If the result has 48 bytes or fewer, send `BF`: `51 78 BF 00 n 00 <n run bytes> crc FF`.
* Otherwise send `A2`: `51 78 A2 00 30 00 <48 raw bytes> crc FF`.
* `BF` run byte: bit 7 = pixel value (`1` black, `0` white); bits 0..6 = run length 1..127. Longer runs are split into 127-runs (`PDU:1236-1251`). Runs run left to right over pixels, not over packed bits.
* An all-white 384-dot line becomes `7F 7F 7F 03` (`51 78 BF 00 04 00 7F 7F 7F 03 A8 FF`) (`PDU:966-968`).
* If `newCompress` is false, every line is `A2` (`PDU:948`). `newCompress` comes from the model row (X5h: true). The device-reported value only matters for model `XW001` (`PPA:3366-3370`, `BU:1511-1515`).

#### LZO blocks (`CE`), not used by X5h

Conditions (`PDU:846`): the per-device flag `lzo<modelNo><address>` is true, or `corePrint`. The flag comes from the `A8` reply: `lzoVersion == "1"` means always on; otherwise on when the firmware string compares greater than `lzoVersion`; empty `lzoVersion` means off (`BU:1530-1541`). X5h has `lzoVersion = ""`, so LZO is off.

* Lines are packed as raw 48-byte lines (bit order as above), then cut into blocks of 18 lines (200 dpi) or 10 lines (300 dpi) (`PDU:847-852`). Block raw length 864 bytes at 384 dots.
* Each block: `51 78 CE 00 <compLen+4 LE16> <rawLen LE16> <compLen LE16> <data> crc FF`; crc over everything after the 6-byte header up to the data end (`IDU:2212-2262`).
* Compression: `MiniLZO.compress` (native lib `minilzojava`, not in the decompile; Guess: LZO1X-1, raw stream without extra header). For `corePrint` models it is zlib `Deflater` instead (`IDU:2214-2218`, `IDU:2268-2285`).
* After each `CE` block the app sends one `BD <speed>` (not for "Professional Printer") (`PDU:894-901`).

### 3.6 Pixel data: gray (4-bit)

`convert4ColorImageToPointData` (`IDU:2015-2124`):

* Image is dithered (Floyd-Steinberg style) to 14 levels (`IDU:65`, `IDU:1931-1971`).
* Each pixel becomes a 4-bit value. Dark = high. Value 0 is white. Black is `F`. Mapping: level index `i` 0..12 becomes nibble `15 - i` (`F`..`3`); the lightest level becomes `0`. Nibbles `1` and `2` are never produced (`IDU:2055-2100`).
* Two pixels per byte: the first (left) pixel goes to the low nibble, the second to the high nibble. (The code prepends each hex char to a 2-char buffer, `IDU:2056-2108`.)
* Bytes per line = width / 2 = 192 at 384 dots.
* 16 blank lines (192 x 16 zero bytes) are put in front of the image (`IDU:2025`, `IDU:2033-2035`).
* The buffer is cut into blocks of 20 lines (3840 raw bytes). Models `DL_X7` and `YMS-BT01` use 1 line per block (`IDU:2127-2137`). The tail (fewer lines) becomes one last short block (`IDU:2141-2147`).
* Each block is a `CF` frame: `51 78 CF 00 <compLen+4> <rawLen LE16> <compLen LE16> <data> crc FF`, then `BD <grayImageSpeed>` (`IDU:2170-2210`, `IDU:2155-2168`).
* The block data is MiniLZO compressed. Exception: models `FL01` and `YMS-BT01` send the raw bytes in the `CF` frame (so `compLen == rawLen`) (`IDU:2171-2172`). This suggests `CF` accepts uncompressed data. (Guess: the firmware tells them apart only by the two length fields. Not proven for X5h.)

### 3.7 Multi-copy and cancel

* Copies: the job array is written again after `onWriteSuccess` while `totalNum > 0` (`PPA:3735-3800`; the `BitmapToData` copy count is a constant 1 in the decompile, `PDU:125`).
* Cancel: `cancelWriteEntity(bytes)` stops the loop and then writes the "filled" array. For a size-2 model that is `paperSize` (384) zero bytes plus `paperNum` times `A1` (`PDU:1275-1299`, `WR:119-128`, `WR:203-250`). (Guess: the zeros flush a half-sent frame in the printer; the feeds eject paper.)

## 4. Transport

### 4.1 Which transport X5h uses in this app

The X5h row has `useSPP = true` (`tinyprint-app-models.md`). The app then does not use GATT for X5h. It opens classic Bluetooth RFCOMM with UUID `00001101-0000-1000-8000-00805F9B34FB` (`SPP:38`, `SPP:317`) and sends with `mSppUtils.send` (`BU:436-448`, `BU:1024`, `BU:1077`). The GATT code below is the path for models with `useSPP = false`. The numbers (MTU 180, interval 4) are in the same row, so they feed both senders.
This differs from our setup (BLE service `AE30`, write `AE01`, notify `AE02`). Either the real X5h is dual mode, or the app talks classic to it. (Unknown.)

### 4.2 GATT path (models with `useSPP = false`)

| Item | Value | Source |
|---|---|---|
| Services scanned | `AE00`, `FF00`, `AB00`, `AE80`, `49535343-FE7D-4AE5-8FA9-9FAFD205E455`, `AE30` | `BU:334` |
| Write UUIDs accepted | `AE01`, `FF02`, `AB01`, `49535343-8841-43F4-A8D4-ECBE34729BB3`, `AE81` | `BU:334`, `BLS:615-625` |
| Notify | Every characteristic with NOTIFY or INDICATE in a matching service is enabled, one after the other. The notify UUID list in the options is not used for choosing | `BLS:589-604` |
| Write type | `setWriteType(1)` = write without response | `BLS:464` |
| MTU request | `setMTU(imgMTU)` = 180 after notify is ready (waits 100 ms first). Up to 4 tries, 1 s apart. `defMTU = min(granted, 180)`. Until granted, `defMTU` is 23 | `BU:609-696`, `BU:848-861` |
| Chunk size | `defMTU - 3` (177 bytes at MTU 180; 20 bytes at MTU 23) | `BU:1031`, `BU:1080` |
| Delay (`interval`) | 4 ms for X5h. If `interval >= 6`: sleep `interval` after each chunk. If `< 6`: each loop turn is padded to at least `interval` ms (so chunk start to chunk start >= 4 ms) | `WR:380-398` |
| Write retry | If `writeCharacteristic` returns false, the app retries after 2 ms. Fails with `onWriteFailed` if no chunk went through for 5 s (decompile of this block is rough) | `WR:324-350` |
| Write unit | One `writeEntity` call per job. The whole job array is chunked internally. No per-line or per-frame boundaries | `BU:1031-1049` |
| Progress | Reported only when the data is larger than 200 bytes | `WR:402`, `BU:1045` |

Rate: 177 bytes per 4 ms is at most about 44 KB/s on the wire.

### 4.3 RFCOMM path (what the app does for X5h)

(`SPP:351-470`)

* Chunk = `imgMTU` = 180 bytes (`oneLength`, `SPP:355`).
* `interval` is clamped to 2..10 ms (4 for X5h) (`SPP:386-391`).
* After each chunk (`write` + `flush`) the app sleeps `interval` ms, but only while each turn took 20 ms or less. After the first slow turn it stops sleeping for the rest of the job (`SPP:428-433`).
* While sending data longer than 50 bytes the app also reads incoming bytes and parses `51 78` frames, so `AE` can arrive mid-job (`SPP:405-410`, `SPP:645-700`).
* If `isFull` is set the loop sleeps 4 ms and polls (`SPP:412-413`).
* Write errors: retry after 4 ms up to 50 times, then disconnect and post `onWriteFailed` (`SPP:437-460`).
* `slowInterval` (50) is read but I did not find where it is applied. (Unknown.)

### 4.4 Flow control: `AE`, `A3`, replies

* `AE ... 10 70`: "buffer full". GATT: `Ble.stopWrite()` sets `isWrite = false`; the writer loop then spins with no sleep and no timeout until resume (`BU:1432-1440`, `WR:208-225`). RFCOMM: `isFull = true`.
* `AE ... 00 00`: "buffer empty". `startWrite()` / `isFull = false` (`BU:1441-1448`).
* The app never waits for any reply during the job. It does not count `A3` replies, and does not pace by them.
* `A3` is sent twice: once before the job (3.1) and once as the last command of the job (`PDU:314-316`, `PDU:414-416`).
* Replies are parsed on arrival. Only error states show UI. Idle (`""`) and "printing" are ignored (`PPA:4660-4662`).

### 4.5 When does the app consider the job finished

* The app treats the job as sent when the last chunk has been handed to the stack: `onWriteSuccess` (`WR:402-407`, only for data longer than 200 bytes; `BU:1034-1036`). Then `PPA:3735-3860` shows "send complete" and closes the progress dialog (only if no more copies remain).
* It does not wait for the printer to finish printing. It does not require the trailing `A3` reply.
* The trailing `A3` reply is only used to show an error (for example paper out) if one is set. (Inferred: no code path waits for it.)

### 4.6 Connect sequence (`BU:699-819`)

1. Notify enabled, MTU request (GATT).
2. Wait 1 s, send `A8`, wait 0.5 s.
3. A background loop re-sends `A8` every 2 s until the `A8` reply arrives. After 2 rounds it gives up waiting (no disconnect for models outside the print-camera list) (`BU:755-805`).
4. Reply `A8` triggers `onConnect` (`BU:1495-1545`).

## 5. Where the app differs from our findings

| Our finding | App behaviour |
|---|---|
| No `AE` pause seen on the real X5h | The app implements `AE` pause and resume on both transports (`BU:1432-1448`, `SPP:685-690`). It also paces with a 4 ms interval alone, so it works if `AE` never comes. Nothing in the app needs `AE` |
| X5h answers `A3` only after printing all earlier data | Consistent. The app never waits for the `A3` reply at all. It sends `A3` first (1 s wait) and last, and finishes on "last byte written". It has no logic that depends on the reply time |
| Uncompressed `A2` 1-bit lines work | Consistent. The app itself falls back to `A2` per line and uses it for every line when `newCompress` is off (`PDU:948`). The normal X5h path is `BF` run-length lines with `A2` as fallback |
| (not in our summary) quality | The app never changes `A4` for X5h (`A4 33`). Darkness is only `AF` energy |
| (not in our summary) transport | App uses classic RFCOMM for X5h (4.1), not GATT |

## 6. Short list of new findings

1. `BF` (0xBF) = RLE line: byte = `pixel<<7 | run(1..127)`, left to right; used when it is 48 bytes or fewer, else `A2`. `CE` = LZO block of 1-bit lines (18 per block at 200 dpi), `CF` = LZO block of gray lines (20 per block), both `rawLen LE16, compLen LE16, data`.
2. Gray mode = `BE 00 01`, 4-bit pixels (left pixel in the low nibble, `F` = black, 14 levels), 16 blank lines first, `CF` blocks each followed by `BD 28`, job ends `BD 0F`, `A1 30 00` x2, `A3`.
3. Energy is `AF` 16-bit LE (X5h: 5000 image, 8000 text, 4715 gray); speed is `BD` (10 / 40); `A4` is always `33` for X5h; end of job is `BD 19` (1-bit), two `A1 30 00`, `A3`.
4. `A4` = quality `31..35`, `A6` = lattice/misc (the lattice frames are never sent), `A0` = retract, `A9` = update (no data), `AA/AB` = Wi-Fi SSID/password, `BA`/`BC` never sent, `BB` = device id, `D1` = auth, `0x12` prefix = "new format" ESC/POS-style models.
5. Transport: for X5h the app uses RFCOMM (`useSPP`), 180-byte chunks, 4 ms; GATT path uses write-without-response, MTU 180 requested, chunk `MTU-3`, 4 ms; `AE ... 10` = stop, `AE ... 00` = resume; the app never waits for `A3` and calls the job done when the last byte is written.
