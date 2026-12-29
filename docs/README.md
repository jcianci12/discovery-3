# Discovery 3 project documentation

- [OBD dongle BOM cost, 30 Dec](D3-OBD-DONGLE-BOM-COST-2026-12-30.md) - LCSC prices at qty 10 with substitutions for 13 dead lines and 2 stock-0 parts: ~$13.97/board. Only J1 OBD plug has no LCSC stock.
- [OBD dongle production readiness, 30 Dec](D3-OBD-DONGLE-PRODUCTION-READINESS-2026-12-30.md) — EVT-A: CAN shutdown and USB orientation fixed, 53 parts, DRC 0, verified plots; production on hold.
- [OBD dongle PCB, 28 Dec](D3-OBD-DONGLE-PCB-2026-12-28.md) — design history through the 29 Dec J1 extension; the 30 Dec review supersedes its release status.
- [Gearbox F cascade, 23 Dec](GEARBOX-F-CASCADE.md) — repeating CAN transition, corrected RPM candidate and SDD TCM evidence. Supersedes the RPM and TCM availability notes below.
- [Lessons: capture analysis and static search misses (2026-12-23)](LESSONS-CAPTURE-ANALYSIS-2026-12-23.md) — why the cascade was missed and checks to apply before the next investigation.
- [TCM SDD DIDs (2026-12-23)](TCM-SDD-DIDS-2026-12-23.md) — extracted TCM diagnostic address, live-data DID list and fault-code classes for the next read-only vehicle session.
- [TCM SDD extra extraction (2026-12-23)](TCM-SDD-EXTRA-2026-12-23.md) — L319_201200 MDX and MY10 11-bit TCM addressing check.
- [CAN cascade frame decode (2026-12-23)](CAN-CASCADE-FRAME-DECODE-2026-12-23.md) — 071C0AA0/0979BAB0 byte patterns and fault-window comparison.
- [Valve calibration map block (2026-12-23)](VALVE-CALIBRATION-MAP-BLOCK-2026-12-23.md) — VCV/PCV descriptor addresses, pointers and 50-cycle override candidate.
- [L319 SDD available systems (2026-12-24)](L319-SDD-AVAILABLE-SYSTEMS-2026-12-24.md) — complete MY05 EXML module target/rate table, ATCM vs TCCM correction, and read methods.
- [P0087 reaction-mask investigation (2026-12-26)](P0087-REACTION-MASK-INVESTIGATION-2026-12-26.md) - candidate calibration mask separating DTC/monitor from master reaction flag.
- [PCM valve pulse test via UDS 0x2F (2026-12-28)](PCM-VALVE-PULSE-IOCTL-2026-12-28.md) - VCV/PCV override DIDs, 0x7FBBED gate, and pcm_valve_pulse.py.
- [PCM 0x2F gate bypass options (2026-12-29)](PCM-2F-GATE-BYPASS-OPTIONS-20261229.md) - ranked UDS/firmware routes, gate access evidence, candidate bench-only patch, and unresolved 0x2E/RID traces.
- [PCM UDS 0x27 security path (2026-12-28)](PCM-27-SECURITY-UNLOCK-PATH-20261228.md) - static level-1 seed/key path, missing low-memory secret, security gates, and programming-session limits.
- [PCM full flash read methods (2026-12-28)](PCM-FLASH-READ-METHODS-20261228.md) - compares UDS, SDD upload, aftermarket OBD tools, BDM, external flash, and calibration-file evidence.
- [Fresh calibration identity analysis (2026-12-28)](FRESH-CALIBRATION-IDENTITY-ANALYSIS-20261228.md) - F124 descriptor/callback, block-5 source, bench/image mismatch, and next applicability steps.

## Latest PCM P0087 and rail-pressure findings (2026-12-21)

- [PCM rail-pressure monitor and reaction trace (2026-12-20)](FMEM-P0087-REACTION-TRACE-2026-12-20.md) - full offline trace: P0087 event `0x2B`, hidden internal target `0x7FA4AA`, normalized pressure scale from OBD PID `0x23` (~0-2000 bar), target map families, DTC queue/reporting path, and fuel-temperature verdict.
- [Fuel temperature derate output (2026-12-21)](FUELTEMP-DERATE-OUTPUT-2026-12-21.md) - hot-fuel torque cap, unplugged sensor behavior, and fuel-temperature vs P0087 boundaries.
- [Fuel temperature derate trace (2026-12-20)](FMEM-FUELTEMP-DERATE-TRACE-2026-12-20.md) - upstream FMEM and temperature path evidence.
- [Unplug limp causality (2026-12-21)](UNPLUG-LIMP-CAUSALITY-2026-12-21.md) - open-sensor behavior and resulting torque/fuel limits.
- [P0087 torque reaction (2026-12-21)](P0087-TORQUE-REACTION-2026-12-21.md) - P0087/P2290 reaction candidates and limits.
- [Fuel temperature unplug limp mechanism (2026-12-21)](FUELTEMP-UNPLUG-LIMP-MECHANISM-2026-12-21.md) - temperature-window gate and open-sensor caveats.
- [P0087 / limp-mode external documentation review (2026-12-22)](P0087-LIMP-MODE-EXTERNAL-EVIDENCE-2026-12-22.md) - JLR handbook/workshop-manual statements on fuel derate, rail-pressure deviation and limp behavior, compared against firmware.
- [CAN/ECU invalid-data and no-bus upskill (2026-12-22)](CAN-ECU-INVALID-NO-BUS-UPSKILL-2026-12-22.md) - industry mechanisms for invalid CAN data versus silence: E2E, error counters/bus-off, power/reset, diagnostics checklist.
- [ZF 6HP26 inputs and map availability (2026-12-22)](ZF6HP26-INPUTS-AND-MAPS-2026-12-22.md) - TCM sensors, CAN inputs and monitors (P0725/P1719/P1797), and what TCM map/CAN definitions exist for Discovery/other vehicles.
- [PCM curiosity exploration (2026-12-22)](PCM-CURIOSITY-EXPLORATION-2026-12-22.md) - survey of diagnostic/service surface, calibration maps/limits, and fault-monitor/reaction families beyond P0087.
- [PCM car-access checklist (2026-12-22)](PCM-CAR-ACCESS-CHECKLIST-2026-12-22.md) - stationary read-only steps: identity, 0x23 target-RAM probe, DID support, live comparison, and F/U2023 capture.
- [UDS read-only access to TCM and ABS (2026-12-23)](UDS-MODULE-READ-TCM-ABS-2026-12-23.md) - SDD address evidence, candidate TCM/ABS 29-bit IDs, and the read-only `uds/uds_module.py` reader.
- [PCM OBD read attempt (2026-12-21)](PCM-OBD-READ-ATTEMPT-2026-12-21.md) - memory-read rejection results (`0x23` NRC `0x13`, `0x35` NRC `0x11`).
- [PCM OBD read runbook (2026-12-21)](PCM-OBD-READ-RUNBOOK-2026-12-21.md) - safe read-only logging setup.
- [PCM SDD read protocol (2026-12-21)](PCM-SDD-READ-PROTOCOL-2026-12-21.md) - SDD/VBF/DID research notes.
- [Luna evidence reports (2026-12-21)](pcm-evidence-2026-12-21/) - source reports for target maps, sensor scale, fuel-temperature checks, `0x7FBE92`, and PID `0x23` verification.

### Key current findings

- Hidden rail-pressure target: internal RAM `0x7FA4AA` (prefilter `0x7FA4A8`), compared directly with normalized sensor `0x7FA4AE`.
- OBD PID `0x23` path proves the scale: normalized `0..65535` maps to approximately `0..2000 bar` through converter `out = (in * 625) >> 11` and standard `0.1 bar/bit` scaling.
- Target map candidates: state-2/idle-like path uses D564 (RPM-like x temperature-like axis, values ~244-444 bar); state-8/driving path uses the `FUN_00459D70` torque/RPM map family (~244-1945 bar normalized). State 4 holds the current target.
- P0087 reaction cascade now closes to final torque request `0x7FA920` and requested quantity `0x7FA506`: event `0x2B` → `0x7FBD5C` → 4100-rpm candidate `0x7FA6CA` and fault curve `0x40D90C` (`0x7FA928`) → `FUN_0043FE7C` → `0x7FA956/954/958` → `FUN_0043F08C`. Injector output/delivered fuel remains unproven.
- Fuel temperature has no direct input to P0087 event `0x2B`; `0x7FBE92` is a separate temperature-like QADC input and feeds event `0x31`. Indirect torque-cap influence remains caveated.
- Fuel-supply side: valve request/override mapping (`0x7FA472` VCV/PWM7, `0x7FA486` PCV/PWM5; overrides `0x7F8A46/48` VCV, `0x7F8A42/44` PCV); requested injection quantity `0x7FA506` from six `FUN_00432910` components with zero gate `0x7FA7EC`; low-pressure pump relay circuit identified at SDD PCM086 J4, firmware command path unresolved.
- Torque monitoring: requested-chain DIDs `0x12BF` (driver request, `0x7FA93C`), `0x12C0` (post-transient request, `0x7F9DA2`), `0x12C1` (indicated setpoint, `0x7FA920`); no proven delivered-torque variable or mismatch DTC. `FUN_004655C0` is an unresolved candidate comparator.
- CAN outputs: only DBC-assigned PCM frame `0x108CF1F0` Engine_Data (RPM candidate bytes 5:6, unverified load byte 4); no proven MIL/fault/torque-limit bit; P0087 capture is diagnostic-only; `0x17E80420`/`0x17D5FFF0` lack PCM-origin proof and firmware TX descriptors were not located.
- U2023 invalid-torque message: no confirmed PCM torque CAN signal/validity flag or firmware TX descriptor; `0x108CF1F0` is the strongest engine-data candidate. Need a passive full-bus capture synchronized with DIDs `0x12BF/12C0/12C1` and `F`/U2023 status.
- Offline target simulators are in [`tools/pcm_target_sim/`](../tools/pcm_target_sim/): `pcm_target_select.py` (D564 base/selector structure) and `pcm_target_driving.py` (eight 16x16 driving map component lookups). Both self-test with `PCM_IMAGE=path\to\NNV505100.bin`; unresolved runtime state is reported as `UNKNOWN`.

## Earlier PCM analysis

- [PCM Lane A control routine (2026-12-20)](PCM-LANE-A-CONTROL-ROUTINE-2026-12-20.md) - static analysis of `FUN_0043c93c`.
- [PCM Lane A offline round (2026-12-21)](PCM-LANE-A-OFFLINE-ROUND-2026-12-21.md)
- [PCM Lane B offline round (2026-12-21)](PCM-LANE-B-OFFLINE-ROUND-2026-12-21.md)
- [PCM fuel live-data DIDs (2026-12-19)](PCM-FUEL-LIVE-DIDS-2026-12-19.md) - verified DID mappings and live values.
- [PCM calibration image search (2026-12-20)](PCM-CALIBRATION-IMAGE-SEARCH-2026-12-20.md) - local VBF identity and block verification.
- [TDV8 3.6 ECU research (2026-12-20)](TDV8-3.6-ECU-RESEARCH-2026-12-20.md)
- [Fuel temperature sensor read (2026-12-19)](FUEL-TEMP-SENSOR-READ-2026-12-19.md)
- [PCM flash reimplementation plan (2026-12-20)](PCM-FLASH-REIMPLEMENTATION-PLAN-2026-12-20.md)
- [P0087 car diagnostic runbook (2026-12-19)](P0087-CAR-DIAGNOSTIC-RUNBOOK-2026-12-19.md)
- [P0087 drive capture analysis (2026-12-19)](P0087-DRIVE-CAPTURE-ANALYSIS-2026-12-19.md)

## Other vehicle systems

- [SDD exposed capabilities (2026-12-18)](SDD-EXPOSED-CAPABILITIES-2026-12-18.md)
- [SDD security analysis (2026-12-19)](SDD-SECURITY-ANALYSIS-2026-12-19.md)
- [SDD configurable values (2026-12-19)](SDD-CONFIGURABLE-VALUES-2026-12-19.md)
- [SDD runtime and flash recovery (2026-12-19)](SDD-RUNTIME-AND-FLASH-RECOVERY-2026-12-19.md)
- [PCM flash reimplementation plan (2026-12-20)](PCM-FLASH-REIMPLEMENTATION-PLAN-2026-12-20.md)
- [PSA SID201 rail lead (2026-12-19)](PSA-SID201-RAIL-LEAD-2026-12-19.md)
- [NNS505550 calibration extracted + patched candidates (2026-12-29)](NNS505550-CALIBRATION-EXTRACT-AND-PATCH-20261229.md) - SDD VMDK VBF, cal diff, P0087-mask and leniency patched CAL VBFs.

## Research scope
These notes record bench-only reverse engineering of a spare L319 PCM. They are not instructions for making a vehicle road-legal or for defeating safety or emissions systems; several sections describe hypothetical experiments that should only be considered on an isolated bench unit after a full backup. Vehicle identifiers (VIN, serial) and SDD security constant values have been withheld from this public copy.
- [xLifter-type EAS functionality in the TUI - design (2026-12-30)](EAS-TUI-XLIFTER-PLAN-2026-12-30.md) - RLM UDS surface, SDD calibration flows, TUI tab/lift-control plan.

