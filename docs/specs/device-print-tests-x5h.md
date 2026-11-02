# Print tests on the user printer (X5h)

Note: the test scripts named in this file (`scripts/probe.py`, `scripts/observe.py`, `scripts/printtest.py`, `scripts/graytest.py`) were removed later. They are in the git history. `btprinter monitor` and `btprinter calibrate` replace them.

Test date: 2026-11-02. Tool: `scripts/printtest.py` (`bleak` on macOS, Pillow for text). The printer was next to the Mac, with no other device near.

## Write settings

- Chunk size: 180 bytes. The MTU is 185.
- Delay between chunks: 20 ms.
- No pause notification (`AE 10`) arrived in any test. The largest job was 7 x 2380 bytes, sent in about 2 s.
- After the last chunk, the `A3` reply arrived about 3 to 5 s later. The printer answers queries only after it finishes the print data before them.

## Test 1: feed

Frames: `A3`, `BD 08`, `A1 40 00` (64 lines).

Result: the paper moved forward. Nothing printed.

## Test 2: 1-bit pattern with `A2` lines

Sequence (from Cat-Printer):

1. `A3 00` (get state)
2. `A4 32` (quality)
3. `BD 20` (speed 32)
4. `AF <energy LE16>`
5. `BE 01` (apply energy)
6. `A9 00` (update)
7. `A6 aa 55 17 38 44 5f 5f 5f 44 38 2c` (lattice start)
8. One `A2` frame per line, 48 bytes each
9. `A6 aa 55 17 00 00 00 00 00 00 00 17` (lattice end)
10. `BD 08`, `A1 50 00` (feed 80 lines)
11. `A3 00`, wait 5 s, disconnect

The pattern had a left-quarter block, an 8-dot staircase, a checkerboard, 1-dot vertical lines, a full-width frame, and a black bar.

Result: all parts printed correctly at energy 5000. This confirms the image format:

- 384 dots per line, 48 bytes per line.
- The leftmost dot is the low bit of the first byte.
- A 1 bit prints black.
- Uncompressed `A2` lines work. The X5h does not need `CF` compressed lines.
- The `12` prefix is not necessary.

## Test 3: energy levels

Each level was one complete job (steps 2 to 9 above) on the same connection. Each row had a text label, a black bar, and a 1-dot checkerboard. The energy changed between jobs, so the printer accepts a new `AF` value inside one connection.

| Energy | Result |
|---|---|
| 3000 | Not rated |
| 5000 | Not rated |
| 8000 | Not rated |
| 12000 | Acceptable. Small defects. |
| 16000 | Very good |
| 24000 | Best |
| 32000 | Not rated |

Decision: the library uses 12000 as the default energy. The energy must be a configuration value, so that the user can select a darker print (16000 to 24000).

## Test 4: long job and flow control

A Markdown sample of 867 lines (48711 bytes) was sent in one stream, with no pauses.

Result without flow control:

- The host sent all data in 5.7 s. The printer needed 20 s to print it.
- The printer sent no pause message (`AE`).
- After about 600 lines, the printer dropped lines. The text looked squashed, and the last blocks were unreadable.

Result with `A3` flow control (segments of about 6000 bytes, each followed by `A3`, at most two unanswered):

- The `A3` replies arrived every 2.9 s, one per segment of about 105 lines. This gives about 36 lines per second.
- The full sample printed correctly in 24.2 s.

Conclusion: the X5h buffer holds more than 12 KB but less than about 30 KB. The printer has no working pause message, so the host must limit the data in flight.

## Test 5: speed 10, energy lag, and command order

Test 5a: energy strip at speed 10 (levels 3000, 5000, 8000, 11600, 16000, 24000), with the Cat-Printer order (`A4 32`, `BD`, `AF`, `BE 01`, `A9`, lattice). The 3000 row was dark, the rows from 5000 to 16000 were lighter, and 24000 was good. This did not fit the labels.

Test 5b: lag test with the same order. Labels 3000, 3000, 24000, 24000, 3000. Result: dark, light, light, dark, dark. Each row printed with the energy of the row before it. The first row used the energy from the previous print, so the printer also keeps the energy across connections.

Test 5c: the same test with the vendor app order (`A4 33`, `AF`, `BE 00`, `BD`, lines, no `A9`, no lattice). Labels 24000, 3000, 24000, 3000. Result: dark, light, dark, light. The energy applies to the job that sets it.

Conclusions:

- With the Cat-Printer order, the X5h applies `AF` one job late. The cause is one of `A9`, the lattice frames, `BE 01`, or `AF` after `BD`. It was not narrowed down.
- The library uses the vendor app order.
- The ratings of test 3 were shifted by one row. "24000 best" was 16000, "16000 very good" was 12000, and "12000 acceptable" was 8000.

Test 5d: new energy strips with the vendor app order, levels 4000, 6000, 8000, 10000, 12000, 16000, 24000, at speed 10 and at speed 32. Result: 8000 to 12000 works well at both speeds.

Test 5e: the same Markdown text (585 lines) at energy 10000. Speed 10 took 16.2 s, speed 32 took 14.5 s. The speed value has a small effect on the print time.

Decision: default energy 10000, default speed 32.

## Test 6: run-length lines (`BF`)

The Markdown sample (867 lines) printed correctly with `BF` lines (`pixel << 7 | run`, see `sources/tinyprint-app-protocol.md`). The job had 20359 bytes instead of 48711 (42%).

The print took 34.1 s, against 24.2 s with `A2` lines. In this run, the flow control also limited each segment to 100 lines. The cause of the slower print is not known. Test 5e (`BF` lines, 585 lines in 14.5 s, about 40 lines per second) was not slower than the `A2` result of test 4.

## Test 7: 4-bit gray mode (`CF`)

Tool: `scripts/graytest.py`. Job order from the vendor app: `A4 33`, `AF` (energy 4715), `BE 00 01` (gray, 16 levels), `BD 28` (speed 40), 16 blank lines, then `CF` blocks of 20 lines, each followed by `BD 28`, then `BD 0F` and two `A1 30 00`.

`CF` payload: raw length (uint16 LE), packed length (uint16 LE), LZO1X data. The LZO data was a literal-only stream (the raw bytes, with an LZO header byte and the end marker `11 00 00`). This needs no LZO library. `python-lzo` decoded the streams correctly for sizes 0 to 7000 bytes.

The print had a ramp of 16 bars (levels 0 to 15), and two text lines with different nibble orders.

Result:

- The printer accepted the job and answered `A3` at the end.
- Levels 0 to 3 printed white. Levels 4 to 15 were all different shades. Level 15 was solid black.
- Line A (left dot in the low nibble) was sharp. Line B (left dot in the high nibble) was blurry.

Conclusions:

- The X5h supports 4-bit gray printing over BLE.
- Two dots per byte, with the left dot in the low nibble. The vendor app is right. tinyprint-x6h uses the high nibble first, which is wrong for the X5h.
- Uncompressed (literal-only) LZO blocks work, so real compression is optional.
- At energy 4715, levels 1 to 3 do not print. The usable levels are 0 (white) and 4 to 15, so 13 levels. The vendor app uses 14 levels and never sends 1 or 2.

## Test 8: gray photo and flow control for gray data

Tool: `scripts/graycompare.py` with the Einstein test photo (320 lines, 61440 bytes of 4-bit data). Gray energy 4715. Each run printed the photo with 13 levels (0 and 4 to 15), with no dither.

| Run | `CF` block | Segments in flight | Write delay | LZO | Result |
|---|---|---|---|---|---|
| 1 | 20 lines | 2 × 6000 bytes | 20 ms | literal | Cut lines, then the job stopped halfway |
| 2 | 20 lines | 3 blocks (11.6 KB) | 8 ms | literal | Smooth, 3 cut lines halfway |
| 3 | 20 lines | 4 blocks (15.5 KB) | 8 ms | literal | Whole lines missing, jagged |
| 4 | 10 lines | 6 blocks (11.6 KB) | 8 ms | literal | Good, a few short stops |
| 5 | 10 lines | 6 blocks (about 5.8 KB) | 8 ms | `lzallright` | Perfect |

Each segment ends with `A3`, as in the 1-bit flow control. A cut line appears where the print head stops, because the buffer ran empty.

Conclusions:

- In gray mode, the X5h buffer holds about 12 KB of raw gray data, but less than 15.5 KB. More data in flight drops lines.
- The printer prints about 28 gray lines per second at speed 40 (`A3` replies every 0.33 to 0.39 s per 10-line block).
- Small blocks keep the buffer fuller between refills. With 20-line blocks and 3 in flight, the buffer can fall to two blocks, and a short Bluetooth delay then stops the head.
- Real LZO1X compression (`lzallright`, a wrapper around the C++ `lzokay` library, with ready-built wheels) halves the data: 50% for the plain gray photo, 55% for a dithered one. `python-lzo` decodes its output correctly. The printer accepts these blocks.
- Working setting: 10-line `CF` blocks, LZO compressed, 6 blocks (60 lines) in flight, 8 ms between writes.

## Test 9: library gray mode, lost data, and 1-bit speed

Test 9a: `scripts/graycompare.py` with the library gray mode (`print_gray_lines`: 10-line LZO blocks, 6 in flight). With 8 ms between writes, the job stopped at 240 of 336 lines. The last block went out normally, and then the printer stopped answering. After that, `A3` got no reply at all.

Test 9b: recovery. 4000 zero bytes, then `A3`. The printer answered `00 0e 27` again, with no restart. Likely cause: one BLE packet was lost. The printer then read all later data as part of the broken frame. The zero bytes filled up that frame. The library now does this resync when a status query or a segment gets no reply (`Printer.resync`).

Test 9c: the same comparison with 20 ms between writes. All three images printed with no stops: 1-bit Stucki (321 lines) in 8.0 s, gray flat (336 lines) in 10.9 s, and gray with dither (336 lines) in 10.3 s. With LZO, gray needs about 4 KB/s, and 20 ms writes give about 9 KB/s. The library uses 20 ms for gray too.

Test 9d: 1-bit text (218 lines, energy 10000) at different speeds.

| Speed (`BD`) | Time | Print |
|---|---|---|
| 32 | 4.8 s | Best |
| 48 | 4.8 s | Worse than 32 |
| 64 | 6.3 s | Worse than 32 |

With test 5e (speed 10 slower than 32), speed 32 is the fastest and best value. The printer prints about 45 1-bit lines per second. The BLE link is not the limit, because `BF` lines are short. The default stays at speed 32.

## Test 10: gray flat against gray with dither

The Einstein photo showed little difference between the two gray modes, because the texture of the photo hides the steps between levels. A smooth ramp (`build/dither/ramp/original.png`, 384 × 120, no sharpening and no gamma) printed in both modes. Result: gray with dither looked best. Gray flat showed the steps between the 13 levels. `--mode gray` (with dither) stays the gray default.

## Test 11: print mode `BE 00` against `BE 01`

The vendor app sends `BE 00` for images and `BE 01` for text. Four calibration rows (label, black bar, 1-dot checkerboard) printed at speed 32: `BE 00` and `BE 01`, each at energy 8000 and 10000.

Result: with `BE 00`, the checkerboard printed darker. `BE 01` prints fine detail lighter at the same energy.

Decision: the library keeps `BE 00` for all 1-bit jobs, because text with `BE 00` looked good in all earlier tests. `protocol.print_job_frames(..., mode=0x01)` selects the text mode.
