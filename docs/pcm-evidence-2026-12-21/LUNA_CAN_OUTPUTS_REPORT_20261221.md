# PCM CAN outputs and fault-indication review — 2026-12-21

Scope: offline captures only; source repo unchanged. Inputs: three SavvyCAN drive captures (813,290 / 1,518,144 / 1,091,394 frames), gzipped text and small text captures, `p0087-event-2026-12-19.csv.gz` (632 frames), DBC and cited signal/P0087 docs. `inventory.py` in this lane summarizes capture files.

## Verified or candidate PCM-origin broadcasts

- **0x108CF1F0, DLC 8**: only DBC message explicitly assigned transmitter `PCM` (`Engine_Data`). Appears in all 3 large SavvyCAN captures and ordinary text captures; all observed rows are receive-side. Payload bytes 5–6 (zero-based b5:b6) repeatedly equal `0xC821` at idle. `/64` gives 800.52 rpm, consistent with but not independently paired to OBD PID 0x0C samples (752–770 rpm idle, up to 2745 rpm). Strong RPM candidate; factor/accuracy and whole operating range unverified. This is not `0x108DD070` (README typo/cross-reference conflict; no capture evidence for 108DD070).
- DBC assigns `Load_raw` to b4 (DBC start bit 39, one-byte Motorola signal) but gives only an unscaled “engine load/MAP” comment. b4 in samples is `0x66`–`0x6C` around idle; actual load/torque meaning, scale, and fault response unverified. No direct CAN-vs-OBD correlation at P0087 event.
- Other engine-related candidates: **0x17E80420** (payload byte 3 gradual 0x4D–0x50; counter-like b1:b2; coolant candidate only) and **0x17D5FFF0** (payload changes, unresolved semantics). Neither has a DBC transmitter assignment or validated PCM-origin proof. **0x17D80420**, 0x17B1FFF0, 0x17A9FFE0 and others occur in captures but no reliable evidence assigns them to PCM or decodes torque/pedal/status.
- DBC’s remaining transmitter assignments include TCM-origin `0x17B452B0` and ABS-origin `0x1544F9F0`; they are not PCM messages. Most large capture frames are `Rx`, so capture direction is observer-relative and cannot alone identify ECU transmitter.

## Fault / limp evidence

- The P0087 rolling capture contains **only 0x18DAF110 diagnostic responses** (632 rows), not passive broadcast traffic. It cannot show PCM CAN message changes, MIL requests, torque reduction on CAN, or frame timeout behavior.
- Separate diagnostic timeline in `docs/P0087-DRIVE-CAPTURE-ANALYSIS-2026-12-19.md`: at active P0087 status 0x2F, rail actual peaked around 114 MPa then fell to 28 MPa; RPM rose briefly to 2745, fell through 744, reached 0, then restarted at 841. VCV fell from 57.3% to 0; PCV from 28.1% to 16.5%/0. These are UDS/OBD polled values, not broadcast payload evidence. They show an engine stop/restart sequence, not a demonstrated sustained RPM cap or a proved torque-request broadcast.
- No identified CAN payload for MIL/lamp request, DTC code/status, explicit limp/fault bit, accelerator pedal, torque request/delivered torque, or PCM message counter/alive bit. The b4 byte in Engine_Data is unverified load candidate, not a lamp/fault field. No counters established in 0x108CF1F0 payload.
- Other ECUs could plausibly infer abnormal operation from reduced/zero RPM or missing periodic Engine_Data, but this is a protocol-level hypothesis only. No receiver timeout thresholds or status semantics were established.

## Inventory and limits

- Three full SavvyCAN captures each have 27–28 IDs; each contains 0x108CF1F0, 0x17D5FFF0, 0x17E80420 and 0x17B452B0. Gzipped and small text capture inventory also finds 0x108CF1F0; it does not find 0x108DD070. Capture IDs include several 0x17xxxxxx frames, but unknown transmitter assignments must not be inferred from ID prefix.
- DBC evidence is a project definition, not an OEM source or validated bus database. Captures do not establish all ECUs or all operating states; likely task coverage is limited to available high-speed bus and vehicle conditions.
- Next decisive evidence: passive full-bus capture synchronized with read-only OBD/UDS RPM, engine load/torque, and DTC status during an event; correlate complete 0x108CF1F0 bytes and candidate IDs at adequate capture rate. Obtain OEM/SDD message definitions or trace receiver behavior before naming MIL, torque, counters, or timeout rules.
