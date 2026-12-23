# Event 0x6E and torque-estimate follow-up — 2026-12-23

## Scope and verification

- Offline static inspection only. No PCM, vehicle, network, email, or repository writes.
- Image: `NNV505100.bin`, base `0x80000`, `r13=0x7FFFF0`, `r2=0x848230`.
- SHA-256 rechecked: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- Task evidence scripts: `LUNA_FOLLOWUP_event6e_scan.py`, `LUNA_FOLLOWUP_event6e_refs.py`, and `LUNA_FOLLOWUP_event6e_bytes.py`.

## Event record comparison

Event records use `0x40FAB4 + event*0x14`; fields are five 32-bit words. Exact records:

| Event | Record | Field 0 | Status RAM | Data pointer | State RAM | Flags |
|---|---:|---:|---:|---:|---:|---:|
| `0x2B` | `0x40FE10` | `0x00086E6C` | `0x7FBC42` | `0x86846E` | `0x7FA110` | `0x0B020000` |
| `0x6E` | `0x41034C` | `0x0008D830` | `0x7FBC85` | `0x868B3C` | `0x7FA21C` | `0x00020000` |
| `0x6F` | `0x410360` | `0x0008D830` | `0x7FBC86` | `0x868B56` | `0x7FA220` | `0x00020000` |
| `0x71` | `0x410388` | `0x00087C10` | `0x7FBC88` | `0x868B8A` | `0x7FA228` | `0x00020000` |
| `0x72` | `0x41039C` | `0x00087C10` | `0x7FBC89` | `0x868BA4` | `0x7FA22C` | `0x00020000` |
| `0x73` | `0x4103B0` | `0x00087CB8` | `0x7FBC8A` | `0x868BBE` | `0x7FA230` | `0x00020000` |
| `0x74` | `0x4103C4` | `0x00087CB8` | `0x7FBC8B` | `0x868BD8` | `0x7FA234` | `0x00020000` |

- **Verified distinction:** event `0x2B` and `0x6E` have different field-0 targets, status bytes, data tables, state blocks, and flags. The previous event inventory says both list P0087, but this is not evidence that they share the same monitor or reaction.
- `0x2B` data `0x86846E` starts with BE16 DTC candidates `0x0087`, `0x117D`, `0x2290`, consistent with P0087/P117D/P2290 selection already traced.
- `0x6E` data `0x868B3C` starts `00 00 00 00 00 00 00 87 ...`; P0087 appears at byte offset `+6`, not at the first candidate position. Do not apply the `0x2B` low-nibble selection interpretation to `0x6E` without decoding its table consumer and status semantics.
- `0x6F` data `0x868B56` likewise has P0088 at `+6`. Event `0x71` has `0092,0091,0090` at its start; `0x72` starts `0091`; `0x73` starts `0004,0003,0001`; `0x74` starts `0003`. These records are related in code tables but do not prove common monitor behavior.
- Function-index/disassembly artifacts identify `FUN_0008D830` as a 4-byte `blr` stub. Thus field 0 for events `0x6E/0x6F` points to an empty stub. This does **not** establish that `0x6E` has no monitor: monitor qualification may be elsewhere and state/status may be updated through a common dispatcher. The field's role has not been independently proven.
- No direct monitor caller or qualification chain for `0x6E`, `0x6F`, `0x71–0x74` was recovered in this pass. Thresholds, debounce, timebase, DTC-selection algorithm and reaction remain unresolved. In particular, the generic maturation logic proven for `0x2B` (`FUN_00468CBC(0x2B, code, 2, 10, 1)`) cannot yet be attributed to `0x6E`.

## What remains proven for event `0x2B`

- `FUN_0044E630` qualifies target-minus-sensor rail error and calls `FUN_00468CBC` for event `0x2B`; counters and normalized-deviation gates are in `LUNA_P0087_MONITOR_DETAIL_REPORT_20261222.md`.
- Event status reaches `0x7FBB00/01`, aggregate `0x7FBD9B`, and master reaction `0x7FBD5C`. The reaction selects the calibrated torque candidate and RPM candidate; final arbitration reaches commanded torque `0x7FA920` and requested quantity `0x7FA506`.
- No direct engine-stop or zero-quantity path is proven. No claim here transfers this reaction to event `0x6E`.

## Delivered/actual torque question

- Existing DID evidence confirms requested-chain meanings: `0x12BF -> 0x7FA93C` driver request; `0x12C0 -> 0x7F9DA2` post-transient request; `0x12C1 -> 0x7FA920` indicated torque setpoint. `FUN_004481C4` conditions request values; none proves physical delivered torque.
- `FUN_004655C0` uses `0x7F9DA2`, `0x7FA916`, and `0x7FB740`, and has directional comparisons/persistence state. It remains unproven whether either comparison operand is an actual/delivered torque estimate or instead a limit, status, or other request-side value.
- Raw r13-relative instruction scan found these exact accesses:
  - `0x7FA916` (`r13-0x56DA`): store `sth` at `0x4655B8`; loads `lha` at `0x465614` and `0x46580C`.
  - `0x7FB740` (`r13-0x48B0`): store `sth` at `0x465618`; loads `lha` at `0x465664`, `0x4656EC`, `0x465A10`.
  - Flags: `0x7FBB71` stores at `0x087E0C`, `0x087EC8`, `0x47960C` and loads/stores near `0x479964/970`; `0x7FBB72` read at `0x45D770`; `0x7FBB73` stores at `0x087E08`, `0x087EC4`, `0x479290` and loads/stores near `0x4795EC/F8`. No direct r13-relative reference to `0x7FBB70` appeared in this limited opcode scan, so do not infer it is unwritten.
- These addresses cluster around the `FUN_004655C0` candidate, but instruction references alone do not identify values. Loads use signed halfword (`lha`), and stores are halfword. Producer identity, units/scaling, labels, and consumer meaning are unresolved.
- No downstream event/DTC, final-torque, requested-quantity, CAN-frame, or report path from flags `0x7FBB70..73` is established. Existing `FUN_004655C0` decompile review found no direct `FUN_00468CBC` call.
- P0087 shortfall is proven to affect the *request-side* torque arbitration through the fault torque curve and RPM candidate. There is no evidence that it invalidates a separate delivered-torque estimate. Because such an estimate has not been identified, “estimate remains valid” is also unproven.

## CAN/TCM invalidity and U2023

- No firmware path was found that directly marks a torque estimate invalid for CAN/TCM. No validity flag, torque-field packer, message descriptor, sentinel, or transmit edge is proven.
- U2023 linkage is therefore **not established**. Existing CAN review identifies `0x108CF1F0` as the strongest PCM engine-data candidate from capture/DBC evidence, but its byte 4 is not proven torque and no validity bit is proven. The P0087 internal torque-limit path does not establish a CAN invalidation path.
- Direct U2023 linkage requires evidence connecting a producer/validity flag or P0087 reaction to a PCM torque payload or timeout. None exists in the evidence reviewed.

## Next bounded static work

1. Recover decompiles for `FUN_0008D830`, `FUN_00086E6C`, and the table consumers that read event records/state/data, then identify field semantics and whether event `0x6E` monitor is dispatched elsewhere.
2. Decode `FUN_004655C0` and full callers/writers around `0x4655B8`, `0x465618`, and all reads of `0x7FA916`/`0x7FB740`; resolve inputs before labeling torque.
3. Trace `0x7FBB70..73` through complete references and any output/report/CAN serialization paths. Keep U2023 unlinked absent a direct dataflow edge.

## Limits

The table and PPC displacement scans establish addresses/accesses, not semantic labels. Event names outside the DTC words rely on the earlier inventory. No scheduler period or runtime state was inferred.
