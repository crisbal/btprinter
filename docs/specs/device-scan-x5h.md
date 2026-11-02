# BLE scan of the user printer (X5h)

Scan date: 2026-11-02. Tool: `bleak` on macOS. Script: a short scan, connect, and GATT dump. No print commands were sent.

## Advertisement

| Field | Value |
|---|---|
| Advertised name | `X5h-0000` |
| macOS device id | `60D35CA5-703D-DDAC-FCCA-4F4FDD4AB3B4` (macOS hides the MAC address) |
| Advertised service UUID | `0000af30-0000-1000-8000-00805f9b34fb` |
| Manufacturer data | company id `56084` (`0xDB14`), data `02000000` |
| RSSI | -61 dBm |

The printer reports itself as "X5h-14DB" in other places. The BLE name is `X5h-0000`. The value `14DB` matches the manufacturer company id bytes (`0xDB14`, sent little-endian as `14 DB`). A library must not match on the full name `X5h-14DB`. Match on the prefix `X5h`, or on the service UUID `af30`.

## GATT layout

MTU after connect: 185 bytes (macOS). The usable write payload is MTU - 3 = 182 bytes.

| Service | Characteristic | Properties | Handle |
|---|---|---|---|
| `ae30` | `ae01` | write-without-response | 5 |
| `ae30` | `ae02` | notify | 7 |
| `ae30` | `ae03` | write-without-response | 10 |
| `ae30` | `ae04` | notify | 12 |
| `ae30` | `ae05` | indicate | 15 |
| `ae30` | `ae10` | write, read (value `00000000`) | 18 |
| `ae3a` | `ae3b` | write-without-response | 65 |
| `ae3a` | `ae3c` | notify | 67 |

All UUIDs use the Bluetooth base `0000xxxx-0000-1000-8000-00805f9b34fb`.

This layout is the usual "cat printer" layout: service `ae30`, command write on `ae01`, notifications on `ae02`. The `ae03` characteristic is a candidate bulk-data channel. Other sources describe its use.
