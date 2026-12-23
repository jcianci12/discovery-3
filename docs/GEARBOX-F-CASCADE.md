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

## Dashboard message decoding (third-party bench/forum evidence)

Public D3 CAN work decodes several of these frames. Treat as leads until checked on this vehicle:

- `0979BAB0` (DLC8) is a gearbox/selector status frame for the instrument cluster. Bench values from `disco3.co.uk` post 2278996: `80D8...` N, `87D8...` R, `88D8...` P, `89D8...` D, `89A000B6...` Sport D, `8AA000BE...1D`..`6D` Command Shift 1-6. A Russian D3 CAN list attributes fault values to this ID: H = transmission fault/limited gears, F = transmission fault/limited gears, 0x1F = fault and overheat, 0x20 = transmission fault, 0x30 = sport, 0x08 = command shift selected. In the 19 Dec capture the pre-fault value was `8AA000BEC2F7FF4D` (Command Shift 4 per the bench pattern), then byte7 4D->4C at 26.026.
- `071C0AA0` (DLC6) is labelled selector / "transmission fault: limited gear is available / transmission overheating slow down". Its content is not a simple gear code (three 16-bit words, for example `05A8 05A8 3DA8` -> `05AB C5AB 05AB` at 25.971).
- `108CF1F0` is a dashboard lamp/HDC/DSC message, not engine data: bench decode shows data[0] 0x08 "HDC switched off", 0x01 ABS warning, data[3] 0x02 HDC lamp, data[6] 0x80 traction control lamp. This explains why `/64` RPM never matched.
- `17ADBF70` produces the "Transmission Fault Traction Reduced" message and low-range lamp bits; its data[0] values 0/1/2/3/4 seen in the fault window.
- `17BDFFE0` is the tachometer; bench sweep confirms RPM in the bytes we validated against PID 0C.
- `17D80420` is the coolant gauge and emissions warning lamp frame; `0BD5FDF0` is the speedometer; `17E012B0` is the terrain response knob.

Interpretation: the F/limited-gear display is produced from messages the gearbox/selector side sends to the cluster (`0979BAB0`, and likely `071C0AA0`), not from a missing PCM engine-data frame. The cluster message set changes together because the vehicle enters that state. Which module is the origin, and the exact bit positions, still need confirmation against this vehicle and its diagnostic data.

## Static trace attempt (2026-12-23)

- NNV505100 PCM image has no 29-bit CAN ID literals for `071C0AA0`, `0979BAB0`, `17BDFFE0`, `108CF1F0`, `17ADBF70`, `17D80420`, `17E012B0`, or `0BD5FDF0` (searched both endian and with bits 29-31 masked). Combined with the earlier CAN TX non-discovery, the PCM image holds no plain ID table for these dashboard messages. Tracing `071C0AA0` needs the sending module's firmware (likely TCM/selector, not proven).
- Observed ordering around the three transitions: `071C0AA0` changes first, `0979BAB0` follows about 55-80 ms later, then the other cluster frames. Polling did not resolve P0087 status to better than ~2 s.
- SDD VM contains `L319_MY12_00/TCM/recommendations/TCM.xml`, `Common/TCM/.../P_X3_TCMZF_CAN_1.xml`, and L319 TCM EXML files. Extraction of those for TCM fault names and DIDs is pending the slow VMDK read.

## Second-opinion clarification (GPT-6.3 Astra, 2026-12-23)

- `0979BAB0` plausibly TCM gear/display status (medium-high); `071C0AA0` plausibly TCM/transmission-related fault broadcast (medium). Exact F bit encoding unproven.
- Causality unresolved: P0087 could have registered ~1 s before to ~2 s after the 071C0AA0 transition. A valid torque derate is not the same as missing/invalid torque data.
- Overclaims to avoid: 071C0AA0 is first *observed* candidate not proven initiator; absence of literal ID constants in PCM image does not exclude PCM transmission; 0x2F DTC status gives no onset timestamp; F + inhibited shifts = fail-safe, not necessarily mechanical failure.
- Highest-value next step: read TCM DTC/snapshots (19 02 FF, 19 03, 19 04, 19 06) and investigate the existing `0x18DA1CF1 -> NNV502670` responder without assuming it is TCM.

## Receiver evidence needed

Recovered SDD 130 `SPA/JLR5E/WORKING/L319MY07/pids/TCM.xml` from archived VM. Lines 257–264: L319 MY05 automatic, 500K 29-bit physical fixed target 18, srcId 20. F1 tester convention from PCM remains unverified here. `ABS.xml` has no L319 qualifier. SDD Snapshot module-qualified `D9E0` = TCM current engine torque (one byte); `DD8C` = TCM engine speed. These are snapshot definitions, not guaranteed live DIDs. Do not apply the Jaguar 16-bit sentinel to D9E0.

Stationary, save a single TCM `--did F188 --json` result first. Confirm identity from content, not just an acknowledgement. If confirmed, save `--dtc --json` and scan-tool freeze frames before clearing anything. Compare communication, invalid-data, voltage and ratio faults. If supported compare raw `--did DD8C,D9E0` with PCM values. No induced faults, writes, or resets. A negative reply shows a responder only.

Offline verification: `e2e testing/d3_cascade_replay.py` replays Dec 19 logs and simulates segmented replies including EXT suffix and a sequence error. The old reader could accept truncated responses and parse E from EXT as data. No vehicle test.
