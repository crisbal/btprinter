# Spec: tinyprints (StefanAvra/tinyprints)

Important: this repository does NOT contain a Bluetooth printer driver. It is a Flask web app. The printer code lives in a different repo (`tinyprints-printer`), which was not cloned. Almost all sections below are "Not covered by this source."

## 1. Source

- Name: tinyprints.
- URL: https://github.com/StefanAvra/tinyprints (local clone: repos/tinyprints).
- Language: Python (Flask, SQLAlchemy, Alembic migrations) plus one small JS file (app/static/tinyprint.js). No BLE code.
- License: GNU GPL v3 (README.md:54-56, LICENSE).
- Last commit: 977aeef, Wed Feb 15 2023, "Update README.md".
- Purpose: web app where friends submit small texts and vote. The winner is downloaded by a thermal printer on a Raspberry Pi that prints on 58 mm receipt paper (README.md:6-13). The printer-side code is in https://github.com/StefanAvra/tinyprints-printer (README.md:15-16). That is the repo to study next.
- Server API: `get_last_winner()` returns the last closed-voting text as JSON (app/api.py:6-8). `close_voting(pw)` checks a password and closes voting (app/api.py:10-14).

## 2. Supported printers

- No model names, BLE names or patterns appear in the code.
- Paper width: 58 mm receipt paper (README.md:8, app/routes.py:34).
- Print head: "the printer has 384 dots per line but cannot heat them all up at once" (TODO.md:12). This is a note, not measured. No DPI given.
- Text limits used by the web UI: 32 columns, 24 rows (app/static/tinyprint.js:2-3).
- Printer is not described as Bluetooth anywhere. Transport is unknown from this repo.

## 3. Connection

Not covered by this source.

## 4. Packet format

Not covered by this source.

## 5. Command reference

Not covered by this source.

Only a hint: TODO.md:9 says the printer has modes "bold, double height, double width, underlined". This suggests ESC/POS-like text modes. No command bytes are given.

## 6. Image pipeline

Not covered by this source.

Only hints: TODO.md:11 plans "upload custom images and convert them to 1bit dithered pngs". TODO.md:12 says to dither to the number of dots the printer can heat at once. Images are not implemented (README.md:11: "images will be added soon").

## 7. Print sequence

Not covered by this source.

Only the data flow: the printer downloads the winning text from the web API (README.md:13, app/api.py:6-8).

## 8. Printer status and notifications

Not covered by this source.

## 9. Settings

Not covered by this source.

## 10. Model differences and quirks

- Text must be ASCII only. app/static/tinyprint.js:26-30 and 35-43 drop all characters outside 0x00-0x7F in the browser.
- app/chars.py:1-3 lists allowed code points, with the comment "code page 437 ... apparently the printer can print all these letters. this needs some testing". The author did not verify it. It lists the range from 0x57 upward and Latin-1 letters such as 0xC7, 0xFC, 0xE9 (app/chars.py:4-60). This suggests a CP437 text mode. The list was only read to line 60.
- Line width is not accurate at 32 columns (app/static/tinyprint.js:6-7 comment).

## 11. Example byte sequences

Not covered by this source.

## 12. Relevance to X5h

- None for the protocol. There is no X5h mention, no BLE and no packet data.
- Weak hint only: a 58 mm, 384-dot-wide head with 32 text columns matches X5h-class printers. The 384-dot figure is the same as expected for X5h-14DB.
- Use `tinyprints-printer` and other sources for the real protocol.

## 13. Open questions

- What transport and protocol does the printer use? It is answered only in the other repo (tinyprints-printer), which was not provided.
- Which printer model is it? Not stated.
- Is app/chars.py really CP437-correct? The author says untested (app/chars.py:3).


# Companion repository: tinyprints-printer

Repo path: repos/tinyprints-printer. The whole code is one 43-line script. It does not use BLE.

## 1. Source

- Name: tinyprints-printer. URL: https://github.com/StefanAvra/tinyprints-printer.
- Language: Python 3 (tinyprints-printer.py). License: GPL-3.0 (LICENSE:1-2). Last commit: 2021-01-31.
- Purpose: a cron job on a Raspberry Pi. It closes voting on the tinyprints API, fetches the winning text, and prints it on a thermal printer over a serial port (README.md:2-4).

## 2. Supported printers

- No model name is given anywhere. README.md:4 says only "my thermal printer".
- No BLE name, paper width, head width or DPI is given.
- The commands used are standard ESC/POS (see section 5). So it is some ESC/POS serial thermal printer.

## 3. Connection

- Transport: UART serial, not BLE and not RFCOMM. The device is `/dev/serial0` (tinyprints-printer.py:10). It is the Raspberry Pi hardware UART.
- Library: pyserial 3.5 (requirements.txt:13). It is opened with defaults only: `serial.Serial('/dev/serial0')`. The pyserial default baud is 9600, 8N1. The code sets no baud, so the real baud is the pyserial default (inferred, not stated in the repo).
- No UUIDs, no MTU, no chunking, no write-type choice. Each `ser.write` is sent as is.
- No flow control and no reads from the printer.

## 4. Packet format

- There is no framing in this repo. No header, length, checksum or footer.
- Data is a raw stream. It mixes ESC/POS commands with plain ASCII text. Lines end with `\n` (tinyprints-printer.py:36,39).
- Text is encoded with Python `.encode()`, which is UTF-8 (tinyprints-printer.py:35,38,41-42).
- Checksum: Not covered by this source.

## 5. Command reference

Third-party protocol library: none for the printer. Only pyserial for the port. The printer protocol is ESC/POS, which is visible from the calls.

| name | id | payload | description | response |
|---|---|---|---|---|
| ESC ! n "print mode" | 1B 21 | n = 00 | Reset print mode to normal. Comment says "reset" (tinyprints-printer.py:33,37) | none read |
| ESC ! n | 1B 21 | n = 08 | Emphasized (bold) mode. Bit 3 of n. Comment says "bold" (tinyprints-printer.py:34) | none read |
| Line feed | 0A | none | End of line and print buffer (tinyprints-printer.py:36,39,40,43) | none read |
| Text | printable bytes | ASCII/UTF-8 | Printed with the current mode (tinyprints-printer.py:35,38,41,42) | none read |

No other commands are used. The ESC ! meaning is from the ESC/POS standard, not from the repo.

## 6. Image pipeline

Not covered by this source. It prints text only. There is no image code.

## 7. Print sequence

Order of the job after the API calls (tinyprints-printer.py:24-43):

1. HTTP POST `/api/close` with form field `pw` (line 19, 24). HTTP GET `/api/lastwinner` (line 14, 27). JSON fields used: title, text, id, votes, created (lines 35-42).
2. `1B 21 00` reset (line 33).
3. `1B 21 08` bold (line 34).
4. Title text, then `\n` (lines 35-36).
5. `1B 21 00` normal (line 37).
6. Body text (line 38), then `\n\n\n` (line 39).
7. `#<id>  upvotes: <votes>\n` (lines 40-41).
8. `created` string (line 42), then `\n\n\n` (line 43) to feed paper.

- No delays, no flush, no close, no job-done check. The port is never closed explicitly. The process exit ends it.

## 8. Printer status and notifications

Not covered by this source. The script never reads from the port.

## 9. Settings

Not covered by this source. No heat, speed, density or feed commands are sent. The only setting is bold on or off.

## 10. Model differences and quirks

- No model info. The script does not set a code page, so non-ASCII text depends on the printer default. The companion web app filters text to ASCII (see the section above for the tinyprints repo).
- UTF-8 encoding is used, which is only safe for ASCII on most ESC/POS printers.
- Authentication: API key from env `TINYPRINTS_API_PASSWORD`, default `dev` (tinyprints-printer.py:7).

## 11. Example byte sequences

Derived from the code, for title "Hi" and body "Yo" (not captured from a real printer):

```
1B 21 00  1B 21 08  48 69 0A  1B 21 00  59 6F 0A 0A 0A  23 31 20 20 ...
```

## 12. Relevance to X5h

- Almost none. X5h uses BLE (service ae30, write ae01, notify ae02). This repo uses a wired serial port and plain ESC/POS.
- Do not copy anything from it for the X5h frame format, checksum, image pipeline or settings. None exist here.
- Only a small idea carries over: text-only printing can be sent as bytes, with feed lines at the end. For X5h this must still be done with its own protocol.

## 13. Open questions

- Which printer model and baud rate? Not stated.
- Does the printer really honor ESC ! 08 as bold? Not verified in the repo.
- X5h protocol details must come from other sources. This repo has none.
