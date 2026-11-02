# Print tests on the user printer (X5h)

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
