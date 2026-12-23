# Gearbox F and loss of shifts — 2026-12-23

Driver reports F and no shifts with P0087. There is no timestamped F indicator or TCM diagnostic reply in these logs.

## Replay

Use `python tools/can_fault_sim/cascade.py <rolling.csv> <reference.csv.gz>` on the LilyGO rolling logs or repository SavvyCAN files. Compare host timestamps within each rolling capture. The serial stream undersamples the bus. First observation is not necessarily the first transmission.

In `rolling_20261219-124251_3`, `131158_1` and `155855_7`, ID `071C0AA0` (DLC 6) changes `(byte2 >> 6, byte4 >> 4)` from `(0,3)` to `(3,0)` at 12:42:48.446, 13:11:56.412 and 15:58:25.971 (zero-based bytes). Overlapping windows are not independent events. All 261,084 samples in the two Bunnings drives and parked lift reference remain `(0,3)`.

At 15:58:25.899 -> 25.971, `05 A8 05 A8 3D A8` becomes `05 AB C5 AB 05 AB`. The three low 11-bit values remain equal within each frame; the high bits change. This looks like a status change, not a missing frame. Sender, units, validity and meaning remain unknown. Companion changes observed in all three windows:

- `17D80420` byte 5 low three bits 0 -> 7.
- `0BD5FDF0` bytes 2:3 E014 -> E3F4.
- `108CF1F0` bytes 1 and 3 C0/04 -> D4/8C.
- `17E012B0` 0010 -> 5517. Do not decode 55 as a gear.

The 071C state returns to `(0,3)` at 13:14:27.485 and 15:59:10.379 near stop/restart. P0087-00 status 2F observed at 13:11:58.466 and 15:58:59.041, not necessarily onset. No simultaneous diagnostic evidence for the first event. The 16:06 diagnostic-only event is separate.

`17BDFFE0` bytes 2:3 BE low 13 bits with upper bits 001 track PID 0C: 39 distinct (device_ms, RPM) pairs within 200 ms, max absolute difference 18 rpm on Dec 19. `108CF1F0` /64 is contradicted by paired readings. At 15:58:25.855 -> 26.346, candidate RPM rises 1770 -> 2563 while wheel channels change little. This does not identify a gear or prove clutch slip. The monitor now uses the new candidate and queues a capture on the status transition under normal cooldown rules. Use full-bus mode, not `--diag-only`.

## Receiver evidence needed

Recovered SDD 130 `SPA/JLR5E/WORKING/L319MY07/pids/TCM.xml` from archived VM. Lines 257–264: L319 MY05 automatic, 500K 29-bit physical fixed target 18, srcId 20. F1 tester convention from PCM remains unverified here. `ABS.xml` has no L319 qualifier. SDD Snapshot module-qualified `D9E0` = TCM current engine torque (one byte); `DD8C` = TCM engine speed. These are snapshot definitions, not guaranteed live DIDs. Do not apply the Jaguar 16-bit sentinel to D9E0.

Stationary, save a single TCM `--did F188 --json` result first. Confirm identity from content, not just an acknowledgement. If confirmed, save `--dtc --json` and scan-tool freeze frames before clearing anything. Compare communication, invalid-data, voltage and ratio faults. If supported compare raw `--did DD8C,D9E0` with PCM values. No induced faults, writes, or resets. A negative reply shows a responder only.

Offline verification: `e2e testing/d3_cascade_replay.py` replays Dec 19 logs and simulates segmented replies including EXT suffix and a sequence error. The old reader could accept truncated responses and parse E from EXT as data. No vehicle test.
