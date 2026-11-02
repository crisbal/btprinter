# Common output format for printer specification files

Each source gets one file: `docs/specs/repos/<source-name>.md` for a repository, or `docs/specs/<source-name>.md` for another source.
Use the sections below, in this order. If a section has no data in the source, write "Not covered by this source."
Give a file path and line number (or a URL) for each important fact.

1. Source: name, URL, language, license, last commit date (if known), and the purpose of the project.
2. Supported printers: model names, BLE advertised names, name patterns, paper width, print head width in dots, DPI.
3. Connection: transport (BLE GATT or classic RFCOMM), discovery method, service UUIDs, characteristic UUIDs (write, notify), write type (with or without response), MTU, and chunk size.
4. Packet format: byte layout of a command frame (header, command id, direction/type, length and its endianness, payload, checksum, footer). Give the checksum algorithm with a lookup table or code.
5. Command reference: a table with columns: name, command id (hex), payload, description, response. Include all commands that the source knows.
6. Image pipeline: how the source turns an image or text into printer data. Include resizing, grayscale, dithering, bit order (MSB or LSB first), bit polarity (1 = black or white), bytes per line, and compression (for example run-length encoding).
7. Print sequence: the exact order of commands for one print job, from connect to disconnect. Include delays, flow control (pause/resume notifications), and how the source knows that the job is done.
8. Printer status and notifications: battery, temperature, paper out, lid open, other states. Give the byte layout of each notification.
9. Settings: energy/heat, speed, quality, feed, lattice. Give value ranges and defaults.
10. Model differences and quirks: per-model differences, known bugs, workarounds, timing issues.
11. Example byte sequences: real hex examples for a full or partial print job.
12. Relevance to X5h: facts that apply to a printer that advertises itself as "X5h-14DB" (an X5h-class mini printer, possibly 384 dots wide).
13. Open questions: items that the source does not explain, or where sources disagree.
