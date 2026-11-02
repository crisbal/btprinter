# Query probe of the user printer (X5h)

Probe date: 2026-11-02. Tool: `scripts/probe.py` (`bleak` on macOS). The script sends query commands to `ae01` and logs notifications on `ae02`, `ae04`, `ae05`, and `ae3c`. No print or feed commands were sent.

## Replies

All replies arrived on `ae02`. No data arrived on `ae04`, `ae05`, or `ae3c`. Each reply uses the command frame with `dir` = `01`. The CRC-8 of each reply payload is correct.

| Query | Sent | Reply | Payload |
|---|---|---|---|
| `A3` get state | `51 78 a3 00 01 00 00 00 ff` | `51 78 a3 01 03 00 00 0e 28 0e ff` | `00 0e 28` |
| `A8` get info | `51 78 a8 00 01 00 00 00 ff` | `51 78 a8 01 0a 00 78 00 03 33 2e 30 2e 34 39 00 4f ff` | `78 00 03` + `"3.0.49"` + `00` |
| `BB` get id | `51 78 bb 00 01 00 00 00 ff` | `51 78 bb 01 06 00 00 00 00 00 00 00 00 ff` | six `00` bytes |
| `BA` battery | `51 78 ba 00 01 00 00 00 ff` | No reply (also in a clean run) | |

The two `A3` replies in the first runs were identical (`00 0e 28`). After the printer rebooted, every `A3` reply was `00 0c 28`. Byte 1 changes, so it is a measured value and not a constant.

## Interpretation

These meanings are guesses. They need more data, for example a probe with low battery or with no paper.

- `A3` byte 0 = `00`: status flags. Zero means that no error bit (paper out, cover open, overheat, low power) is set. This matches the kitty-printer bit table.
- `A3` bytes 1-2 = `0e 28`: unknown. As uint16 LE, the value is 10254. Candidates are a voltage or a temperature.
- `A8` reply: firmware version `3.0.49`. The bytes `78 00 03` before it are unknown. The value `0x78` (120) is a candidate for a model or hardware code.
- `BB` reply: the device id is not set (six zero bytes, the size of a MAC address).
- `BA`: the printer does not answer. In runs with interference, the link dropped after `BA`. In a clean run (run 10), the link stayed up and the printer answered all later `A3` queries. `BA` is safe to send, but this printer does not report the battery with it.

## Timing and connection behavior

- In runs with interference (see below), replies arrived 2 to 13 s after the query. The replies kept the query order.
- If the host sends no data for some seconds, the printer can drop the connection. In the third run, the printer dropped the link 6 s after the `A8` query, and it sent no replies.
- After the `BA` runs, the connection took 20 s instead of 1 s.

## Connection stability tests (after a printer reboot)

`scripts/probe.py` has three modes: `queries` (default), `idle`, and `poll`.

| Run | Mode | Result |
|---|---|---|
| 1 | `queries` | `A3` reply after 6 s. Drop 13 s after connect. |
| 2 | `idle` (no data sent) | Drop 8 s after connect. |
| 3, 4 | `poll` | Connect timed out after 10 s. |
| 5 | `poll`, connect timeout 30 s | Link stayed up for 60 s, until the script closed it. Replies arrived 0.3 to 3 s after a query. Some replies were lost or arrived in pairs. |
| 6 | `poll`, connect timeout 30 s | Drop 15 s after connect. 4 replies for 8 queries. |

The printer rebooted again before run 7. The vendor app was uninstalled from the phone, and the printer was next to the Mac.

| Run | Mode | Result |
|---|---|---|
| 7 | `poll` | Stable for 60 s. 30 replies for 30 queries. |
| 8 | `idle` | Stable for 60 s with no data sent. |
| 9 | `queries` | 4 replies for 4 queries, 0.1 to 0.35 s after each query. |
| 10 | `battery` (`A3`, `BA`, then 10 x `A3`) | No reply to `BA`. Link stable. 11 replies for 11 `A3` queries, all `00 0e 28`. |

Conclusions:

- With no other device near, the link is stable, and the printer does not need a keepalive for at least 60 s.
- Replies arrive within 0.4 s. The late replies, lost replies, and drops in runs 1 to 6 came from interference. The most likely cause is the vendor app on the phone, which connects to the printer by itself.
- A library must still handle a lost link and a slow connect. Use a connect timeout of 30 s.
- The `A3` reply after the second reboot was `00 0e 28` again. Byte 1 changed between `0e` and `0c` across runs.
