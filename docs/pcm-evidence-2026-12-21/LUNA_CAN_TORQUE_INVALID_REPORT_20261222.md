# U2023 engine-torque CAN invalidity review — 2026-12-22

## Scope and evidence

Offline/read-only review only; no vehicle/network/ECU interaction or writes. Three SavvyCAN captures reviewed: `drive-to-bunnings.csv.gz` (813,290 frames), `drivehomefrombunnings.csv.gz` (1,518,144), `parked-up-with-a-lift.csv.gz` (1,091,394), plus available small captures and repo references. Scripts `torque_capture_summary.py` and `torque_correlate.py` are in this lane. Timestamp-aligned correlations use nearest target frame within 50 ms; correlations are exploratory and cannot assign signal meaning.

## Finding: no confirmed torque signal or invalid encoding

**No reviewed artifact proves a CAN ID/field carrying PCM engine torque to TCM, nor any invalid/sentinel/status value that causes U2023.** Best candidate remains `0x108CF1F0` because DBC explicitly declares `Engine_Data` transmitter PCM and documents both RPM bytes 5–6 and byte-4 `Load_raw`. However, byte 4 is only an unscaled load/MAP candidate; it is not identified as engine torque. This frame can carry engine speed plus an engine-load-like value, a plausible TCM input pair, but torque information/invalid semantics remain unproven. Confidence: medium for PCM attribution (DBC/capture), high for RPM candidate, low for load meaning, none for torque/U2023 semantics.

## Candidate message table

| ID | Evidence in captures | Plausible role | Assessment |
|---|---|---|---|
| `0x108CF1F0` | 30,732 / 57,820 / 41,531 frames across three captures; 8 bytes. DBC PCM `Engine_Data`. b5:b6 raw `0xC821` at idle gives 800.52 with candidate `/64`; b4 varies ~0x3C–0x8A across driving captures and ~0x62–0x64 while parked. | PCM engine speed + load/torque-related info | Strongest candidate for TCM engine information, but no torque scale, invalid marker, validity bit, counter, or checksum identified. b5:b6 are not torque. No observed 0xFFFF/0x8000/0x7FFF candidate sentinel in b5:b6; does not exclude other invalid encoding. |
| `0x17A9FFE0` | 31,112 / 57,867 / 41,564 frames. Byte b2=b5 in sampled payloads; b1/b4 show small structured ranges; b6 typically 0xFB–0xFD. In timestamp pairing, one varying byte correlates with `0x108CF1F0` RPM at r≈0.54 outbound, 0.37 return; parked r≈0.03. | Maybe engine/cruise/revs or related | Interesting load/engine-state candidate, but no DBC TX assignment; correlation is not a torque definition or PCM-origin proof. Repeated/complementary-looking fields could be protocol structure, not validity/counter proof. |
| `0x17D5FFF0` | 15,544 / 28,911 / 20,766 frames. Several bytes change; candidates b4/b5 vary in drive captures; b6 usually 0x03 or 0x83. | Unknown engine/load/status | Weak correlation to engine candidate; no TX owner or torque semantics. `b6` high bit could be status but remains speculative. |
| `0x17B1FFF0` | 31,088 / 57,821 / 41,533 frames; b4/b5/b6 change across drive captures. | Unknown throttle/load/status | No DBC TX assignment; no established correlation or torque scale. b5 is usually 0x03/0x83; cannot label 0x80 as validity. |
| `0x17BDFFE0` | 24,889 / 46,293 / 33,251 frames; DLC 5, b0 often 0x3F–0x41, b3 highly variable. | Community “rpm/tacho” candidate | Not established as PCM torque or even RPM here; no DBC transmitter assignment. |
| `0x0979BAB0` | 61,990 / 115,632 / 83,057 frames; DLC 8, very frequent. b0 usually 0x89; b5 usually 0xF7; b6 usually 0xFF; b4 highly variable. | Community gearbox/gear-display candidate | No local definition for “3.10/0x10 F” or byte/bit encoding. No documented F payload found in reviewed files. Frequency/payload changes do not identify TCM fault state. |

## Correlation and invalidity checks

- `0x108CF1F0` b4 load candidate ranges 65–125 in outbound drive, 60–138 on return, and 98–100 while parked. A byte with these ranges does not resemble obvious fixed sentinel, but neither its nominal range nor validity semantics are known.
- Exploratory per-byte correlations to `/64` RPM / b4 load show `0x17A9FFE0` strongest candidate-byte RPM correlation in the two drive captures (r≈0.54 / 0.37), while `0x17D5FFF0` has only modest correlations (largest absolute r≈0.36). Correlation may reflect common driving state and does not establish torque direction, owner, units, or TCM reception.
- No obvious all-FF/all-00 payload, explicit validity flag, monotonic alive counter, checksum, or known sentinel has been decoded in the strongest candidate. Some bytes are constant or structured, but encoding remains unknown. No TCM reception/acknowledgement can be inferred from passive observer captures.
- All three captures have no separately recorded ECU transmitter metadata; SavvyCAN `Rx` only means receive at the logger. DBC transmitter assignment supports `0x108CF1F0` as a PCM-origin candidate, but is not itself OEM bus proof.

## U2023 and `0x0979BAB0` search

- Exact repo search for `U2023`, `0979BAB0`, `3.10`, `0x10 F`, `engine torque`, and `invalid torque` returned no local U2023/gear-display bit definition. User-provided workshop-manual context says ECM supplies TCM engine speed and torque and invalid/missing speed/torque can trigger fixed-gear limp; this does not name a CAN arbitration ID or encoding.
- Existing firmware reverse-engineering reports identify torque-related PCM RAM/DIDs: `0x12BF` driver requested torque, `0x12C0` torque request after load-transient correction, `0x12C1` indicated engine torque setpoint, with converter `Nm=(raw-0x8000)/32`. They do **not** map these values into a CAN TX payload. Firmware scan did not recover a TX descriptor, payload builder, CAN ID constant, or mapping from those RAM values to `0x108CF1F0` bytes. Avoid treating DIDs/setpoint as delivered torque or broadcast proof.
- Plausible U2023 classes only: expected message timeout/missing frame; malformed/out-of-range torque value; internal torque-valid state conveyed by an undiscovered field; or invalid engine-speed + torque pair. Current captures do not distinguish them. An engine stopping/P0087/ECM derate could cause zero/stale or unavailable engine information, but no synchronized fault CAN capture establishes this chain.

## Next evidence needed

1. Obtain an OEM/TOPIx/Sarex message definition or verified TCM monitor/receiver mapping that names ECM torque ID, byte/bit layout, scale, invalid values, counter/checksum, and timeout.
2. Capture full bus passively across a U2023/F event with synchronized PCM DIDs `0x12BF/0x12C0/0x12C1`, RPM, PCM DTC status, TCM DTC/status, and complete CAN payloads. Preserve timestamps and frame gaps; do not inject or alter traffic.
3. For `0x0979BAB0`, collect a verified display/gear-position map or an annotated event capture before decoding F status; present captures do not show a known F event.
