# Tiny Print 1.3.87: how the app parses printer replies

Source: jadx output in `/tmp/tinyprint/jadx/sources`. Paths below are relative to it.
"BU" means `com/lib/blueUtils/BluetoothUtils.java`. "BO" means `com/lib/blueUtils/BluetoothOrder.java`.
Strings in `res` were not available (resources dir is empty), so UI texts are known only by resource name.

## 1. Receive path

| Step | Code | What it does |
|---|---|---|
| Subscribe | BU:828-846 `setNotify` | `startNotify` with a `BleNotiftCallback`. `onChanged` calls `notifyData(characteristic.getValue(), device)`. |
| UUIDs | BU:334 | Notify UUIDs tried: `AE04`, `AB03`, `FF03` (extra list). `AE02` is the library default. Write: `AE01`, `FF02`, `AB01`, `AE81`, and a vendor UUID. |
| Split frames | BU:1197-1217 `notifyData` | Scans for `51 78`. Frame length = `bArr[length+4] + 8`. Only the low length byte is used. The high length byte (byte 5) is ignored. Partial frames are dropped. Each full frame goes to `notifyData1`. |
| Dispatch | BU:1426-1700 `notifyData1` | Switch on `bArr[2]` (the command byte). |
| CRC | not checked | No CRC8 check and no check of the `01` direction byte on replies. |
| Other | BU:1263-1295 `handleYmsBt01Notify` | Only for model `YMS-BT01`: a 2-byte (not framed) credit window. Not relevant to `51 78` printers. |

Index map used by the app (`bArr` = whole frame):

| Index | Frame field |
|---|---|
| 0, 1 | `51 78` |
| 2 | command |
| 3 | direction (not read) |
| 4 | length low |
| 5 | length high (not read) |
| 6, 7, 8, ... | payload byte 0, 1, 2, ... |

## 2. Commands the app sends to ask for status

| Name | Bytes | Defined | Used |
|---|---|---|---|
| getDevState (A3) | `51 78 a3 00 01 00 00 00 ff` | BO:49 | Yes, see section 6. |
| getDevInfo (A8) | `51 78 a8 00 01 00 00 00 ff` | BO:32 | Right after connect, BU:745. Retried every 2 s, up to 2 times, until a reply sets `hasGetInfo` (BU:770-799). |
| getElectricQuantity (BA) | `51 78 ba 00 01 00 00 00 ff` | BO:33 | Defined but never sent anywhere (no references). BA has no reply handler either. |
| getDevId (BB) | `51 78 bb 00 01 00 01 07 ff` | BO:56 | Only for models with an ID (`isHasId`) and `0019B-D`. |
| "new format" variants | same with a leading `0x12` | BO:57-62 | For models where `isNewFormat()` is true. |

The app builds all of these as constants, so the CRC is precomputed. For payload `00` the CRC8 is `00`. For payload `01` it is `07`.

## 3. A3 reply (device state), BU:1553-1698

Reply layout (our X5h: payload `00 0e 27`, length 3):

| Payload byte | Frame index | App meaning |
|---|---|---|
| 0 | `bArr[6]` | State bit field. Converted to an 8-char binary string, see table below. |
| 1 | `bArr[7]` | Not shown as a status for X5h. Only used as a label/gap sensor value on models where `canPrintLabel` is false (BU:1618-1665). For `PR89`/`ZPA4Z1` with `showElectricityModel == 2` it is the battery. |
| 2 | `bArr[8]` | Battery, for models with `showElectricityModel` 1 or 2 (see section 4). |

### State bits (payload byte 0)

Code: BU:1556 builds the string with `String.format("%8s", Integer.toBinaryString(b & 255))` padded with zeros. `BO.getDevState` (BO:129-149) then uses `endsWith` checks in this order. The first match wins. Lower bits win over higher bits.

| Check (string ends with) | Means bits | Resource name | Meaning |
|---|---|---|---|
| `1` | bit0 set | `no_paper` | No paper. |
| `10` | bit1 set, bit0 clear | `paper_positions_open` | Paper bay / lid open. |
| `100` | bit2 set, bits 1-0 clear | `too_hot` | Overheat. |
| `1000` | bit3 set, bits 2-0 clear | `no_power_please_charge` | Battery low. |
| `10000` | bit4 set, bits 3-0 clear | `charging_tip` | Charging. |
| `10000000` | bit7 set, bits 6-0 clear | `printing` | Printing (busy). |
| anything else | | (empty string) | Normal. Also bits 5 and 6 alone map to nothing. |

Notes:
- Because of `endsWith`, a higher bit only shows if all lower bits are clear. Example: `0x11` (charging + no paper) shows "no paper".
- Bit 5 and bit 6 have no meaning in the app.
- Our guess "byte 0 = 0x01 when no paper or lid open" is half right. 0x01 is "no paper". Lid open is 0x02. The app tells them apart.
- There is no separate bit for "print done". The app never reads "printing finished" from A3. See section 6.

### What happens after the A3 parse

| Model case | Action | Code |
|---|---|---|
| `isA4XII()` | Posts event `electronic` with `bArr[8] & 255` as percent (needs frame length at least 11). Then falls to DEVSTATE. | BU:1561-1567 |
| `showElectricityModel == 2` | Posts `electronic`. `PR89`/`ZPA4Z1`: `bArr[7] & 255`. Others: `(bArr[8] & 255) + 1`. | BU:1571-1581 |
| `showElectricityModel == 1` (X5h) | Level 0-6 from `bArr[8]`, see section 4. Posts `electronic`. | BU:1582-1608 |
| Not label-capable, length >= 3, not auto label check | Label gap logic. Only posts DEVSTATE if bit0..bit3 error strings match. Otherwise returns without a DEVSTATE event. | BU:1610-1696 |
| Everything else | Posts event `DEVSTATE` with the text from `getDevState`. | BU:1616, 1689, 1696 |

For X5h: the model constructor (`com/Utils/PrintModelUtils.java:134`, `PrinterModel.java:818-870`) gives `showElectricityModel = 1` and `canPrintLabel = true`. So X5h skips the label logic and always posts DEVSTATE. (Mapping of constructor args is read from the code order, so treat as high confidence, not proven.)

## 4. Battery (X5h path, `showElectricityModel == 1`)

Code BU:1582-1604:

```
String hex = ByteUtils.BinaryToHexString(bArr[8]);   // e.g. "27" for 0x27
int v = Integer.valueOf(hex);                        // parsed as DECIMAL, so 0x27 -> 27
level = v>=28 ? 6 : v>=27 ? 5 : v>=26 ? 4 : v>=25 ? 3 : v>=24 ? 2 : v>=23 ? 1 : 0;
```

| Detail | Value |
|---|---|
| Parse quirk | The hex text is parsed as decimal. Bytes with a letter digit (for example `0x2a`, `0x1b`) throw `NumberFormatException`. The `catch` prints the stack trace and posts no battery event. |
| Levels from our bytes | `0x27` gives level 5. `0x28` and `0x29` give level 6. |
| Real thresholds in raw bytes | Raw `0x17`..`0x1c` (23..28) is not what the app compares. It compares the hex text, so the raw thresholds are `0x23`..`0x28`, which are 35..40 decimal. |
| Unit | No voltage or percent formula anywhere. The app shows only 6 icons (`icon_electric1`..`6`, in `PrinterListAdapter.java` and `PrintPreviewActivity.java:4918-4950`). |
| Stored | Level string saved to `SPUtils` key `electronic + deviceName` (BU:1603). Event `electronic` updates the printer list row (`PrinterListActivity.java:955-964`). |
| `PR89`/`ZPA4Z1` | Level times 20 gives percent text in the list (`PrinterListAdapter.java:75-79`) if firmware is not `2.0.4.9` (BU:1523-1528). |
| A4XII | Raw byte is percent, shown as `<N>%` (`PrinterListAdapter.java:71-74`). |

Our guess: "byte 2 = battery voltage in 0.1 V". Raw 0x27 = 39, so 3.9 V. The app thresholds read as 3.5 V to 4.0 V if the byte is raw binary (`0x23`..`0x28` = 35..40). This fits a Li-ion cell, so the guess is plausible. The app never says "volts". Mark as guess, but the fit is good. The 6 steps are the app's own bar levels, not percent.

## 5. Byte 1 of A3

- On models with `canPrintLabel == false`, length >= 3 and no auto label check, `bArr[7]` is a label/gap sensor sample (BU:1618-1665). The app keeps a "default" value after 100 near-equal samples. It looks for a step up or down by `detectionValue` (1 or 2) to find the label gap. If the gap is found it sends `upLabel` (back-feed) and posts event `LABEL`, otherwise `LABEL_FAIL`.
- This matches a raw paper/label optical sensor value. Our guess (0x0e/0x0c with paper, 0x1a/0x1b without) is consistent with it. No other meaning is given in the app. Mark as guess.
- For X5h (`canPrintLabel = true`) the app does not read this byte at all.

## 6. What the app does for each state (DEVSTATE consumers)

| State text | Where handled | Behaviour |
|---|---|---|
| `no_paper` | `PrintPreviewActivity.showDevState` (4656-4730) | Cancels the send queue (`cancelWriteEntity`), clears print flags, shows `ChangePaperPopu`. |
| `paper_positions_open`, `too_hot`, `charging_tip` | same | Cancels send, shows a one-button dialog titled `remind` with the text. |
| `no_power_please_charge` | same | Shows `DevNoPowerPopu`, only if `showNoPowerType` and pref `PRINT_POWER_SHOW`. Otherwise print continues. |
| `printing` | same, line 4660 | Ignored (returns early). |
| empty (normal) | same | Sets `toPrint = true` for camera models, else sends handler message 5 to start the print. |
| Rate limit | same | Repeated identical state within 2 s is ignored. |
| `no_power_please_charge` in printer list | `PrinterListActivity.java:824-850` | Shows `DevNoPowerPopu` once. |

Other flows:
- Before printing: `PrintPreviewActivity.java:2145` sends A3, waits 1 s (2 s for `XiaoWa,CP01,JRX01,QDX01`), then sends data when state is OK. Camera models retry A3 up to 3 times, then show `PrintCameraConnectPopu`.
- Multi-page "eight roll" mode (`PrintPreviewActivity.java:4056-4150`): after each page the app polls A3 every 1 s. It waits until state is not "low battery" before sending the next page (up to 5 or 150 retries, then `showDevState`).
- A button `btn_statue` sends A3 on demand (`PrintPreviewActivity.java:2230`).
- After a scan finds a connected device the printer list sends A3 once (`PrinterListActivity.java:268`).
- Print completion is not read from A3. The app uses BLE write success (`onWriteSuccess` events) and the AE flow control below.
- There is no periodic background poll of A3, A8 or BA.

## 7. A8 reply (device info), BU:1495-1552

Frame example (our X5h): payload `78 00 03 33 2e 30 2e 34 39 00`.

| Payload byte | Frame index | App meaning |
|---|---|---|
| 0 | `bArr[6]` | Device type id. App builds the string `"XW00" + (int)bArr[6]` (BO:71). Signed byte, so 0x78 gives `XW00120`. Used for special cases: `XW001` and `XW0017` only (BU:1511-1522). |
| 1 | `bArr[7]` | Posted in event `devType` as the int. `PrinterListActivity.java:553-566` treats it as WiFi state: 0 or 1 = no WiFi link, 2 or 3 = WiFi connected. |
| 2 | `bArr[8]` | Passed to `getDevWifiState` (BO:113-127), result is discarded. Same 0..3 scale: 0 no WiFi and not set, 1 no WiFi but set, 2 network and not set, 3 network and set (resource names `no_wifi_no_setting`, `no_wifi_setting`, `network_not_set_wifi`, `network_set_wifi`). |
| 3..9 | `bArr[9..15]` | 7 bytes, read as GBK text, trimmed. Version string (`3.0.49` then NUL). |

Decode of `78 00 03`:
- `0x78` = hardware type id 120. The app has no table for it (it only compares to `XW001` and `XW0017`). It is a vendor model/type code. Guess: X5h family code.
- `0x00` = WiFi state byte the list screen uses. 0 means no WiFi.
- `0x03` = second WiFi state byte, ignored by the app. In the app's scale 3 would mean "network and set". That makes no sense on a BLE-only X5h, so treat it as unknown or a reserved/other field. Guess.

What the app does with A8:
- Sets `hasInfo` and `hasGetInfo`, which stops the 2-second retry loop. It posts `onConnect` (BU:1496-1501), so the app only counts the printer as ready after an A8 reply (for models with no `d1key`).
- Version compare for LZO compression: `printerModel.getLzoVersion()` (`"1"` means always on, else version must be greater than the set version, BU:1530-1545). The flag is saved as `Code.lzo + modelNo + address`.
- `XW001` with old version: `newCompress = false`. Saved as `Code.COMPRESS` (BU:1511-1548).
- `XW0017`: version `1.1.1.1` turns `LY01_DEF_ENERAGY` off (BU:1514-1519).
- `PR89`/`ZPA4Z1`: version other than `2.0.4.9` turns on battery display (BU:1523-1528).

## 8. BB reply (device id / activation), BU:1699-1832

- `bArr[6..11]` = six bytes, turned into lowercase hex without spaces (BU:1701-1704).
- Ignored if the model uses new activation (`isUseNewActivation`, BU:1707).
- `000000000000` means "not activated". The app then calls `activeDev(...)` (server activation) or, for `0019B-D`, writes a device id built from the phone's unique id (12 chars).
- Any other value is compared with the stored/new uid. For `0019B-D` a mismatch disconnects and shows `connect_fail` / `print_oumeng_fail_tip`.
- Our six zero bytes therefore mean "no ID written yet". The X5h does not use this path unless the model flags `isHasId`.

## 9. BA

- No parser. The app never sends `BA` (`getElectricQuantity` is unused) and has no `-70` case in `notifyData1`. This matches our "no reply".

## 10. AE (flow control)

BU:1437-1449 compares the whole frame as text:

| Frame | App action |
|---|---|
| `51 78 AE 01 01 00 10 70 FF` (payload `10`) | Log "data full". `ble.stopWrite()`: sets write flag false in `WriteRequest` (`RequestImpl.java:136-139`). |
| `51 78 AE 01 01 00 00 00 FF` (payload `00`) | Log "data empty". `ble.startWrite()`: sets write flag true. |
| Other AE payloads | Not handled. |

So the buffer-full flag is payload `0x10` with CRC `0x70`, and buffer-empty is payload `0x00`. The app pauses and resumes its writer queue with these.

## 11. Other replies the app parses

| Cmd | Code | Meaning in the app |
|---|---|---|
| `A5` | BU:1451-1458 | WiFi config result. `bArr[7] == 1` means success. Posts `setting_wifi` success or failed. |
| `B6`, `B5` | BU:1460-1467 | Toast `setting_success`. No payload read. |
| `D1` | BU:1468-1493 | Challenge reply for models with a `d1key`. Compares `bArr[6..13]` (8 bytes) with the app's encoded value. Saves `xwDevCanPrint<addr>`. Then sends a BLE speed check. |
| `AE` | section 10 | Flow control. |
| `A3`, `A8`, `BB` | sections 3, 7, 8 | See above. |
| Any other (including `BA`, `A1`, `A2`, `A4`, `A6`, `AF`, `BE`, `A9`) | none | Silently ignored. |

## 12. Confirm or correct our guesses

| Our guess | Verdict |
|---|---|
| A3 payload is 3 bytes. | Correct. App reads `bArr[6]`, `[7]`, `[8]`. Length byte `>= 3` is also tested for label logic. |
| Byte 0 = 0x01 when no paper or lid open. | Partly. Bit0 = no paper. Bit1 (0x02) = lid / paper bay open. Bit2 = overheat. Bit3 = battery low. Bit4 = charging. Bit7 = printing. Bits 5 and 6 unused. |
| Byte 1 = raw paper sensor. | Plausible. The app treats it as a label/gap sensor sample, but only on non-label models. X5h ignores it. Unconfirmed. |
| Byte 2 = battery voltage in 0.1 V, rises when charging. | Plausible. App maps `0x23`..`0x28` (35..40) to bar levels 1..6. It does so through a hex-text-as-decimal parse, which fails on bytes with hex letters. No percent or volt value is shown on X5h. |
| A8 payload `78 00 03` + version. | Byte 0 = type id (`XW00120`). Byte 1 = WiFi state used by the list screen (0 = none). Byte 2 = second WiFi state field, result discarded. Version = 7 bytes GBK at frame index 9. |
| BB reply six zero bytes. | Correct: "not activated". |
| BA no reply. | Consistent. App never sends it and never parses it. |

## 13. Open points (guesses, not proven in the code)

- What `0x78` and `0x03` in the A8 payload mean in firmware. The app does not say.
- Whether bytes with letter digits in the battery byte ever occur in practice. On the app side they cause a silent failure.
- UI texts: only resource names are known. Strings were not in the decompile output.
