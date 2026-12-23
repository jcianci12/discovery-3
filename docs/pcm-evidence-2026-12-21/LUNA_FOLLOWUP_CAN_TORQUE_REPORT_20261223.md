# CAN torque validity and transmit packing — follow-up (2026-12-23)

## Scope / integrity

Offline static firmware and existing dataset review only. No PCM, vehicle, network, or email interaction; no repository/docs changes. Expected image SHA-256 verified by `can_torque_validity_evidence.py`: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`. Image/base/register assumptions retained: base `0x80000`, `r13=0x7FFFF0`, `r2=0x848230`. Script output: `can_torque_validity_evidence.txt`.

Prior reports reviewed: `LUNA_CAN_TX_DEEP_REPORT_20261222.md`, `LUNA_CAN_TORQUE_FW_REPORT_20261222.md`, `LUNA_CAN_OUTPUTS_REPORT_20261221.md`, `LUNA_CAN_DROP_CAUSE_REPORT_20261222.md`, `LUNA_CAN_ENGINEOFF_REPORT_20261222.md`, `LUNA_SID204_PLATFORM_RESEARCH_20261222.md`; the three named repository docs were also read. Source repo remains untouched.

## Strongest findings

- `0x108CF1F0` remains only DBC-assigned PCM `Engine_Data`, DLC 8, candidate 20-ms period. Full CSV captures contain 30,732 / 57,820 / 41,531 complete frames in the three reviewed drives. No truncated rows in these three CSVs.
- Payload structure from the three captures: b0=`0x0C`, b1=`0xC0`, b3=`0x04` fixed. b2 has 14, 22, and 1 distinct values (parked capture all `0xFF`); b4 varies through 61 / 79 / 3 values; b5 through 33 / 33 / 1; b6 is always `0x21`; b7 through 10 / 10 / 1. This mix suggests state-dependent fields but does not identify status, counter, checksum, or validity semantics.
- Candidate RPM b5:b6 is raw `0xC821` throughout the parked-up capture and common in drive captures; `/64` gives 800.52 rpm, but scale is still not independently validated. Candidate raw RPM values `0000`, `FFFF`, `8000`, `7FFF` do not occur in these captures. b4 has no `00` or `FF` values. This is only a negative observation for candidate fields, not proof those are torque or invalid encodings.
- Existing datasets do not provide trustworthy engine-off/zero-RPM periods for `0x108CF1F0`. The known low candidate-RPM windows retain roughly 20-ms frames; prior engine-off review found no verified stop/drop transition. Therefore captures cannot distinguish absent frame, stale data, and receiver rejection at U2023.
- No CAN payload builder, 8-byte serializer, transmit descriptor, or torque-validity flag was established. Existing RAM sources `0x7FA920`, `0x7FA93C`, `0x7FA9AA`, `0x7F9DA2` remain internal torque/request candidates without proven TX edge. High reference count is not TX evidence.

## Sentinel / status static review

- Broad sentinel patterns are ambiguous in this image. `A28_41479C.c` uses `0xFFFF` for scheduler/task-state initialization and tests an internal scheduler value. It is not a CAN torque path.
- `cascade_42acc0.c` checks a `0xFFFF` RAM input in engine-control calculation; surrounding operations use other internal values and interpolation. No CAN serialization or TX-buffer write appears in this context. It establishes an internal sentinel use only, not an engine-torque CAN marker.
- Other prior `0x8000` / `0x7FFF` hits are signed/fixed-point conversion, saturation, or calibration arithmetic (e.g. `cascade_43fe7c.c`), not proven validity checks. No relevant pre-transmit range/sentinel check was recovered.
- No explicit monotonic counter/checksum algorithm was proven for `0x108CF1F0`. b2 has a strong `00`/`FF` split in drive captures, but parked capture fixes b2 at `FF`; it may be a state/status field, yet could also be unrelated packing. Do not call it valid/invalid or a counter without paired receiver/OEM evidence.
- Prior firmware review searched explicit `0xFFFF`/`0x8000`/`0x7FFF` conditions and found no relevant torque CAN check. This follow-up found no contrary evidence; negative conclusion is bounded by the unresolved CAN module/peripheral mapping and scan coverage.

## Distinguishing failure classes

1. **Missing frame:** timestamp gap exceeds learned normal cadence or expected period; record last/first frame times and other IDs from same bus. Do not equate capture discontinuity or logger loss with ECU silence.
2. **Stale frame:** frame continues at normal cadence but candidate torque/speed bytes freeze while independent read-only PCM values change. A frozen pair alone is not proof; account for stationary operation and signal update rate.
3. **Invalid payload / receiver rejection:** full-length frames continue, a candidate field/bit changes to a repeatable sentinel/status pattern, counters/checksums are evaluated with OEM mapping, and TCM live/freeze-frame torque or DTC changes at matching timestamps. Without mapping, call this “payload change correlated with fault,” not invalidity.
4. **Logger/bus corruption:** compare adapter error/drop counters and independent passive capture if available; inspect CAN error frames and unrelated IDs. RX metadata only means logger received frame, not source ECU identity or TCM acceptance.

## Next capture plan (suggested checklist additions, not applied)

- Use a stationary, safe, read-only capture. Save pre-event all-module DTCs/freeze frames and PCM/TCM voltage; do not clear codes. Start full high-speed CAN capture before ignition/crank and continue through stable idle, key-off, and a safe restart. Do not induce a stall or fault on a road vehicle.
- Log every frame with monotonic/high-resolution timestamp, bus/channel, arbitration ID, DLC, all bytes, direction if adapter actually provides it, and capture-overrun/error counters. Preserve raw capture unchanged; derive CSV separately.
- Align against read-only PCM `0x128C` RPM, `0x12BF/0x12C0/0x12C1` torque values, PCM DTC status, TCM engine speed/current engine torque, TCM DTC status/freeze frame, and exact time of any `F`/U2023. Add supply voltage if tool exposes it read-only.
- Track complete `0x108CF1F0` payloads and inter-arrival gaps, plus candidate IDs already listed in checklist. Compare last valid baseline, first changed payload, first gap, first TCM value/DTC change. Include an ignition-off baseline to learn normal PCM shutdown behavior.
- At each transition compare raw bytes and candidate fields, not only derived `/64` RPM. Confirm whether frames persist during diagnostic RPM=0 and whether DLC remains 8. Separate missing, frozen, changed, truncated, and logger-drop outcomes.

## Safe emulation boundary

- Offline emulator can replay saved captures into a software-only receiver model and test four synthetic cases: normal cadence/value, dropped frames, frozen payload, and changed sentinel/status byte. Keep synthetic cases clearly labeled; do not connect transmitter to vehicle or live CAN.
- To test actual TCM acceptance on a bench would require verified Discovery 3 TCM mapping and isolated bench hardware. No bus injection or frame replay on the car is recommended. Without exact mapping, bench result cannot label a field as torque-validity semantics.

## Conclusion / confidence

No positive evidence ties torque RAM to any broadcast bytes or proves a valid/invalid TX decision. Candidate PCM frame remains `0x108CF1F0`; capture distributions reveal b2 state variation but no decoded validity, counter, checksum, torque, or sentinel field. Existing engine-off/transitions cannot establish missing-vs-stale-vs-invalid behavior. Strongest next discriminator is synchronized passive full-bus data plus read-only PCM/TCM values across natural crank/stop/restart, with capture-health data. Confidence: high for reported payload distributions and SHA; low for candidate signal meanings; unresolved for CAN packing and U2023 trigger.

### Evidence artifacts

- `can_torque_validity_evidence.py` — reproducible raw SHA + CSV payload distribution/cadence summary.
- `can_torque_validity_evidence.txt` — script output.
- Existing `torque_capture_summary.py`, `LUNA_CAN_TORQUE_INVALID_REPORT_20261222.md`, `LUNA_CAN_ENGINEOFF_REPORT_20261222.md`, and static decompiles cited above.
