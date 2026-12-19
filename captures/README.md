# CAN bus captures

Recorded CAN traffic from a 2007 Land Rover Discovery 3 (L319) 2.7 TDV6, right
hand drive, Australian market. High-speed CAN at 500 kbps with 29-bit
identifiers.

These captures are shared so other owners can analyse the same traffic. They
hold CAN frames only. They contain no GPS data, no location data, and no
personal information.

## Format

The large files use the SavvyCAN CSV export layout:

```text
Time Stamp,ID,Extended,Dir,Bus,LEN,D1,D2,D3,D4,D5,D6,D7,D8
19252171,17B452B0,true,Rx,0,7,02,EC,6E,6E,40,C0,C8,00,
```

| Column | Meaning |
|---|---|
| `Time Stamp` | 32-bit device microsecond counter |
| `ID` | CAN identifier, hexadecimal |
| `Extended` | `true` for 29-bit identifiers |
| `Dir` | `Rx` or `Tx` |
| `Bus` | Bus index, always `0` |
| `LEN` | Data length, bytes |
| `D1`-`D8` | Payload bytes, hexadecimal |

**Read the timestamp with care.** It is a 32-bit microsecond counter that wraps
at 4,294,967,296. It is not wall-clock time and it does not align across files.
In `parked-up-with-a-lift.csv.gz` the counter wraps mid-capture, so the final
timestamp is lower than the first. Sort by row order, not by timestamp, and
expect a wrap.

## Files

Large captures are gzipped. Decompress with `gunzip` or open directly with
Python's `gzip` module. SHA-256 values are in `.index.json`.

| File | Frames | IDs | Duration | Notes |
|---|---:|---:|---|---|
| `drive-to-bunnings.csv.gz` | 813,290 | 28 | ~10.4 min | Drive, suspension active |
| `drivehomefrombunnings.csv.gz` | 1,518,144 | 27 | ~8.5 min | Return drive |
| `parked-up-with-a-lift.csv.gz` | 1,091,394 | 27 | counter wraps | Stationary, suspension working |
| `drive-capture.txt.gz` | — | — | — | Raw text capture |
| `drive-capture.asc.gz` | — | — | — | Vector ASC format |
| `static-long.txt.gz` | — | — | — | Long stationary capture |
| `capture-lillygo-2026-06-11-1mbaud.txt.gz` | — | — | — | LilyGO at 1 Mbaud, stream only |
| `gully-test.txt.gz` | — | — | — | Off-road articulation test |

Small captures are stored uncompressed because they are already readable:

| File | Height mode |
|---|---|
| `normal-height.txt` | Normal ride height |
| `offroad-height.txt` | Off-road height |
| `access-height.txt` | Access height |
| `lowering-normal-to-access.txt` | Transition to access |
| `lowering-offroad-to-normal.txt` | Transition to normal |
| `baseline-now.txt` | Baseline snapshot |

## Signals in these captures

See `can/rediscovery3.dbc` for the decoded signal definitions, and
`docs/D3_CAPTURE_SIGNAL_STATUS.md` for what is confirmed and what is still a
candidate value.

Known-good:

- `0x12E9E6A0` four corner height counts
- `0x17C1D750` compressor state
- `0x17DB1320` EAS mode and target height
- `0x04C1D5B0` EAS pressure and valve routing
- `0x17AA0E20` EAS temperature block

Candidate, needs confirmation:

- `0x108DD070` engine RPM, `u16be(b5:b6)`, idle around `0xC821`
- `0x1545BEB0` four wheel speed lanes, scaling not yet derived
- `0x17B452B0` transmission shift state, only `P/N = 0` confirmed

## Known vehicle fault

The front-left height sensor on this vehicle is faulty. It glitches to `0x0D`
at normal ride height, which makes the ECU run the compressor unnecessarily.
Expect that value in the corner height data. It is a real fault in the source
vehicle, not a capture error.

## Using the captures

Open them in SavvyCAN with `can/rediscovery3.dbc` loaded. To work with them in
Python, read the CSV directly. There is no dependency on a specific tool.


## P0087 diagnostic event capture (19 December 2026)

`p0087-event-2026-12-19.csv.gz` is the rolling logger capture around a P0087
fault event on the same vehicle. It uses the rolling-capture CSV layout
(`trigger_time, trigger_reason, segment, host_time, device_ms, id, dlc, data,
flags, raw`), not the SavvyCAN layout above. It contains UDS requests/responses
to the PCM at 29-bit address pair `0x18DA10F1` / `0x18DAF110` (DTC 19 02 FF,
DIDs 1297/1298/168E, Mode 01 PIDs 0x23/0x0C). Frames: 631. Duration: about 75 s.
Trigger: DTC P0087 status 0x2F at 16:06:24.646 local time.

See `docs/P0087-DRIVE-CAPTURE-ANALYSIS-2026-12-19.md` for the decoded timeline.
