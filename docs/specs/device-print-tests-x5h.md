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
