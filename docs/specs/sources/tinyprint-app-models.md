# Tiny Print 1.3.87: model configuration for X5h

Source: decompiled app in `/tmp/tinyprint/jadx/sources` (treated as data only). Paths below are relative to `com/`.
Short names: `PMU` = `Utils/PrintModelUtils.java`, `PM` = `Utils/PrinterModel.java`, `PMdU` = `lib/blueUtils/PrinterModelUtils.java`, `PDU` = `lib/blueUtils/PrintDataUtils.java`, `BU` = `lib/blueUtils/BluetoothUtils.java`.

## 1. Where the table lives and how a device is matched

* The table is Java code. Each row is a static `PrinterModel.DataBean` in `PMU`. X5h is at `PMU:134`.
* Rows are grouped into JSON lists per app flavour: `getData_tinyPrint()` (`PMU:2738`, X5h added at `PMU:2799`), `getData_iPrint`, `getData_jzxx`, and others. X5h is also in the other flavour lists.
* The flavour is chosen in `PMdU.getModelList` (`PMdU:31-69`). Tiny Print uses `getData_tinyPrint`.
* There is also a server table. `PMdU:33` loads JSON from shared prefs key `devInfoJson`. `Application/AppApplication.java:458` fills it from an encrypted server reply. The URL default is `http://3.144.26.214:7401/devInfo?act=getDevInfo` (`lib/HttpRequest/getDevInfoRequest.java:27`).
* Server rows come first. Built-in rows are added only if no row has the same `modelNo` (`PMdU:53-59`). So a server row named exactly `X5h` would replace the built-in row. We do not know what the server sends. (Unknown.)
* Matching (`PMdU.getPrinterModel(String)`, `PMdU:72-92`):
  * The input is the BLE name (`SPUtils DEVICETYPE` is set from `bleDevice.getBleName()`, e.g. `activity/PrintPreviewActivity.java:3975`).
  * Rule: `name.startsWith(row.modelNo)`. Case-sensitive. The longest matching `modelNo` wins.
  * So `X5h-0000` matches `X5h`. It does not match `X5H` or `X5HP`. Row `X5` (shorter) loses.
  * Not used for matching: manufacturer data, firmware, service UUID.
* Manufacturer data is only used after a match, to read a 6-byte device id for activation (`BU:364-387`). It is not part of model selection.
* Firmware is not used for matching. It is read from reply `0xA8` (`BU:1495-1545`) and compared only against `lzoVersion`.
* No match gives the default row in section 5. Its empty `modelNo` makes `DeviceUtils.scanShow` false, so the device is hidden (`lib/Utils/DeviceUtils.java:32`).

## 2. The rows

Constructor with 35 args: `PM:818`. Field order is taken from `PM:818-870`. Values from `PMU:113`, `PMU:134`, `PMU:195`.

| Field | X5h (`PMU:134`) | X6h (`PMU:195`) | X5H (`PMU:113`) |
|---|---|---|---|
| modelNo | "X5h" | "X6h" | "X5H" |
| model | 0 | 0 | 0 |
| size | 2 | 2 | 2 |
| paperSize | 384 | 384 | 384 |
| printSize | 384 | 384 | 384 |
| oneLength | 8 | 8 | 8 |
| headName | "X5h-" | "X6h-" | "X5H-" |
| canChangeMTU | true | true | true |
| devdpi | 200 | 200 | 200 |
| imgPrintSpeed | 10 | 10 | 10 |
| textPrintSpeed | 10 | 10 | 10 |
| imgMTU | 180 | 180 | 180 |
| newCompress | true | true | true |
| paperNum | 2 | 2 | 2 |
| interval | 4 | 4 | 4 |
| thinEneragy | 5000 | 5000 | 9500 |
| moderationEneragy | 5000 | 5000 | 9500 |
| deepenEneragy | 5000 | 5000 | 9500 |
| textEneragy | 8000 | 8000 | 9500 |
| hasId | true | true | true |
| useSPP | true | true | true |
| newFormat | false | false | false |
| canPrintLabel | true | true | true |
| labelValue | "1" | "1" | "1" |
| backPaperNum | 40 | 40 | 40 |
| detectionValue | 1 | 1 | 1 |
| grayPrint | true | true | true |
| grayThinEneragy | 4715 | 4715 | 5800 |
| grayModerationEneragy | 4715 | 4715 | 5800 |
| grayDeepenEneragy | 4715 | 4715 | 5800 |
| slowInterval | 50 | 50 | 50 |
| grayImageSpeed | 40 | 40 | 40 |
| grayScale | 0.9 | 0.9 | 0.9 |
| showElectricityModel | 1 | 1 | 1 |

Fields not in the constructor take defaults (`PM:818-826`): `A4XII=false`, `corePrint=false`, `d1key=""`, `lzoVersion=""`, `tattooPaper=false`, `tattooEnergy=0`, `tattooSpeed=0`, `addMorPix=true`, `useNewActivation=false`, `labelDevice=false`, `leftMargin=0`, `labelUpPaperNum=0`.

Key result: X5h and X6h are identical except for the name. X5H differs only in energies: 9500 for all normal energies and 5800 for gray. The X5H row has a higher energy because it is a different (capital H) hardware. Lowercase `h` is the 3.0.x family we have. (Guess: the X5h printer is a newer, more efficient head; not confirmed.)

## 3. What each field does (usage sites)

Getter names have the app's typo "Eneragy".

| Field | Use | Where |
|---|---|---|
| imgMTU (180) | Requested BLE MTU when `canChangeMTU`. Also `getPrinterMtu`. Also sizes the speed-test buffer. | `BU:605-616`, `BU:644-655`, `PMdU:165-175`, `PDU:469` |
| canChangeMTU | If true, the app calls `setMTU(imgMTU)`. If false, MTU stays 23. | `BU:608`, `BU:617` |
| (MTU result) | Write chunk size is `defMTU - 3`. | `BU:1031`, `BU:1080` |
| interval (4) | Delay in ms between BLE chunks (`setDelay`). Also used by SPP sender. | `BU:1031`, `BU:1080`, `lib/blueUtils/BLESPPUtils.java:356` |
| slowInterval (50) | Read into the SPP sender only. Not used for BLE writes. (X5h uses BLE, but `useSPP` is true; see below.) | `BLESPPUtils.java:357` |
| imgPrintSpeed (10) | Value of command BD for image mode. Default text of the "speed" edit box. | `PMdU:109-124`, `PDU:817-834`, `activity/PrintPreviewActivity.java:4526` |
| textPrintSpeed (10) | Value of BD for text mode. | `PMdU:126-136`, `PDU:808-815` |
| grayImageSpeed (40) | Value of BD in gray (HD) image mode. | `PDU:457-461`, `PrintPreviewActivity.java:4542` |
| moderationEneragy (5000) | AF value for image, 1-bit. Also text in gray flow. | `PMdU:222-240` |
| textEneragy (8000) | AF value for text, 1-bit. Used for every mode in the "office print" activity. | `PMdU:226-234` |
| grayModerationEneragy (4715) | AF value for gray (HD) image. | `PMdU:228-232` |
| thin/deepen/grayThin/grayDeepen | Not used for X5h. Only read for model "Professional Printer" and in one other place. The slider does not pick them. | `PDU:750-756`, `PDU:1449-1453` |
| tattooEnergy / tattooSpeed / tattooPaper | Only when `tattooPaper` is true or tattoo mode is on. Not for X5h (all 0/false). | `PDU:772`, `PDU:798-806` |
| newCompress (true) | Enables run-length coding of each line (`0xBF` line). If a line gets longer than raw, a raw line is sent instead. | `PDU:914-950` |
| (raw line) | Raw line command is `0xA2` with data length 48 (`384/8`). Chosen when the coded line is longer than 48 bytes, or when `newCompress` is off. | `PDU:968-975` (the `-94`) |
| lzoVersion ("") | Empty means LZO is off. If set to "1", LZO is always on; else on when firmware text compares greater than this value. | `BU:1530-1543`, `PDU:846` |
| hasId (true) | If false, the app registers the device itself (`addDev`). If true, it reads an id (from manufacturer data) and the server activation id. | `BU:107`, `BU:1177`, `lib/Utils/Code.java:1137` |
| useSPP (true) | Chooses the classic Bluetooth SPP sender `mSppUtils.send` instead of BLE `writeEntity`. Also checked when listing devices. | `BU:436`, `BU:445`, `BU:1024`, `BU:1077` |
| devdpi (200) | Chooses which feed command ends the job (`paper` for 200, `paper_300dpi` for 300). Also image max height. | `PDU:361-381`, `PMdU:254`, `PMdU:294` |
| printSize (384) | Image width in dots when `addMorPix` is false. | `PMdU:105-118` |
| paperSize (384) | Page width in dots. Used when `addMorPix` is true (X5h: true) and by `getPrintSize`. | `PMdU:90-103` |
| size (2) | Paper-width class. 2 = 58 mm, 3 = 79 mm, 4 = 113 mm, 8 = A4 style with a different data path (`EightBitmapToData`). X5h is 2, so it uses `BitmapToData` / `GrayScaleBitmapData`. | `PMdU:270-292`, `PrintPreviewActivity.java:3396-3409` |
| oneLength (8) | Used for scaling in image helpers (`getoneLength() * 100`). Guess: dots per mm. | `lib/Utils/ImageDisposeUtil.java:1131`, `view/PrintImageView.java:409` |
| paperNum (2) | Number of trailing `paper` feed commands (`paperNum - 2` extra). | `PDU:152-160`, `PDU:395-410` |
| newFormat (false) | If true, uses a different data builder (`LYPrintData` / `EightPrintData`). | `PrintPreviewActivity.java:3375-3384` |
| canPrintLabel (true) | Allows label paper mode. Changes buffer layout and adds label commands. | `PrintPreviewActivity.java:3386-3392` |
| labelValue, backPaperNum, detectionValue | Label-paper settings. Not relevant to plain printing. | `MiniLabelPrintActivity.java:1440` |
| headName ("X5h-") | Prefix text for a name shown in the label activity. Not used for matching. | `MiniLabelPrintActivity.java:1577` |
| grayPrint (true) | Shows the SD/HD choice for image mode. HD = gray path (`GrayScaleBitmapData`), SD = 1-bit path. | `PrintPreviewActivity.java:4519-4560`, `PrintPreviewActivity.java:3402` |
| grayScale (0.9) | No read site found outside the model class. Unused. | grep of `getGrayScale` |
| A4XII (false) | Changes bit order of raw lines and the density command. | `PDU:953-960`, `lib/blueUtils/BluetoothOrder.java:153` |
| corePrint (false) | Changes the density command mapping. | `BluetoothOrder.java:151-171` |
| d1key ("") | If non-empty, the app encrypts a challenge with it at connect. Empty skips this. | `BU:735`, `BU:1497` |
| showElectricityModel (1) | UI battery display mode. (Guess.) | no read site found |
| addMorPix (true) | Decides `paperSize` vs `printSize` and padding in the A4 path. | `lib/Utils/DeviceUtils.java:18-30` |

## 4. Density, energy and speed for X5h

Commands (frame `51 78 <cmd> 00 <len lo> <len hi> <data> <crc8> FF`):

* `0xAF`: energy, 2 data bytes, little endian. Built at `PDU:441-450`, `PDU:787-801`, `PDU:1076-1090`. Sent only if energy is not 0. CRC is crc8 over the 2 data bytes.
* `0xBD`: speed, 1 data byte (`feedPaper`, `PDU:1252-1264`). Sent right after `0xBE`.
* `0xBE`: print mode: `00` image, `01` text (`BluetoothOrder.java:52-53`). Gray mode uses `BE 00 01` (`print_img_gray_16`, `BluetoothOrder.java:40`).
* `0xA4`: darkness preset. `getBlackening` returns `quality3` (`A4 33`) for X5h because `A4XII` and `corePrint` are false (`BluetoothOrder.java:151-171`). The slider does not change it for X5h.

UI: a slider and plus/minus buttons with levels 1 to 7 (`popu/PrintModelPopu.java:421`, `:272-285`). No light/normal/dark names. Saved in `printconcentration`, default 4 (`PrintPreviewActivity.java:583`, `Code.java:48` `DEFCONCENTRATIONS = 4`).

Formula (`PMdU.getPrintEneragy`, `PMdU:222-240`):

`energy = int(base + (level - 4) * 0.15 * base)`, where `base` is the model energy for the mode.

Factors for level 1..7: 0.55, 0.70, 0.85, 1.00, 1.15, 1.30, 1.45.

Which base (flag `z` is true only for the gray path):

| Mode | Base field | X5h base | Speed (BD) | Source |
|---|---|---|---|---|
| Image, SD (1-bit) | moderationEneragy | 5000 | imgPrintSpeed = 10 | `PMdU:228-229`, `PDU:824-834` |
| Text, 1-bit | textEneragy | 8000 | textPrintSpeed = 10 | `PMdU:233-234`, `PDU:808-815` |
| Image, HD (gray) | grayModerationEneragy | 4715 | grayImageSpeed = 40 | `PMdU:230-232`, `PDU:432`, `PDU:457-461` |
| Text with gray flow | moderationEneragy | 5000 | grayImageSpeed = 40 | `PMdU:234`, `PDU:457-461` |

Computed energy by level (rounded down; my arithmetic, not read from the app):

| Level | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| Image 1-bit (5000) | 2750 | 3500 | 4250 | 5000 | 5750 | 6500 | 7250 |
| Text 1-bit (8000) | 4400 | 5600 | 6800 | 8000 | 9200 | 10400 | 11600 |
| Gray image (4715) | 2593 | 3300 | 4007 | 4715 | 5422 | 6129 | 6836 |

Overrides:

* The preview screen has an "energy" and "speed" edit box (`edtEneragy`, `edtSpeed`). If they are visible and non-empty, they replace the computed values (`PrintPreviewActivity.java:2640-2652`, `PDU:86-89`). I did not check whether they are visible by default. (Unknown.)
* Printed speed 10 is the app default for 1-bit. The real X5h works well at speed 32 in our tests, so the app default is likely tuned for speed, not quality. (Guess.)

Comparison with our measurements (X5h, speed 32, 1-bit A2 lines): 12000 acceptable, 16000 very good, 24000 best. The app's highest 1-bit value is 11600 for text at level 7 and 7250 for image. So the app stays well below our "very good" range. Reason is not known. (Guess: the app keeps heat low for battery and head life, and uses speed 10 where a lower value may mean a slower feed and so more heat per line. Not verified. The meaning of the BD value, slower or faster, is not in the app code.)

## 5. Defaults for an unknown model

`PM.getModel(String)` (`PM:20-22`) ignores its argument and returns this row:

| Field | Value |
|---|---|
| modelNo / headName | "" / "" |
| model, size | 0, 0 |
| paperSize, printSize, oneLength | 384, 384, 8 |
| canChangeMTU | false |
| devdpi | 200 |
| imgPrintSpeed, textPrintSpeed | 45, 45 |
| imgMTU | 0 |
| newCompress | true |
| paperNum, interval | 2, 2 |
| all four energies | 0 (no `AF` is sent) |
| hasId, useSPP, newFormat, canPrintLabel | false |
| labelValue, backPaperNum, detectionValue | "0", 0, 0 |
| gray fields | grayPrint false, grayImageSpeed 40, grayScale 1.0 |

Other fallbacks when the model lookup throws a null pointer: speed 20 (`PMdU:119`, `:134`, `:147`), MTU 0 (`PMdU:173`), dpi 200 (`PMdU:258`), print width 384 (`PMdU:113`), size 12 (`PMdU:290`). Empty device name gives the default row (`PMdU:75-76`).

## 6. Open points

* The server may send its own X5h row that replaces the built-in one. Not captured.
* Whether the manual energy and speed boxes are shown by default is unknown.
* The exact meaning of BD value (speed 10 vs our 32) is not in the app. Needs a printer test.
* `grayScale` and `showElectricityModel` have no read site in the code searched.
