# EGR P0402 monitor and LTB00124 comparison — 2026-12-23

## Scope and image

Offline, static/dataset review only. No PCM, vehicle, network, or email writes. Target `NNV505100.bin`, base `0x80000`, expected SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`. Post-review SHA-256 matched.

Reviewed prior laneB fault/map reports, `docs/FMEM-P0087-REACTION-TRACE-2026-12-20.md`, `docs/ECU-WRITE-PATH-REVERSE-ENGINEERING-2026-12-19.md`, and `docs/ECU-FLASH-P0087-SUSCEPTIBILITY-RESEARCH-2026-12-19.md`.

## Verified event-table evidence

The event table is at `0x40FAB4 + event_id*0x14`; fields are handler, status pointer, DTC-data pointer, state pointer, and flags. DTC payload data commonly contains alternate code selections and is not, by itself, proof of an implemented monitor.

| Event | Record | Handler | Status | DTC data | State | Observed data |
|---|---:|---:|---:|---:|---:|---|
| `0xEA` | `0x410CFC` | `0x000876FC` | `0x7FBD01` | `0x008697D4` | `0x007FA40C` | begins `02 3D ...`; later includes selector/table bytes |
| `0xEB` | `0x410D10` | `0x00086FB4` | `0x7FBD02` | `0x008697EE` | `0x007FA410` | begins `04 01 ...`; includes later `04 02` |
| `0xEC` | `0x410D24` | `0x00086FB4` | `0x7FBD03` | `0x00869808` | `0x007FA414` | begins `04 02 ...`; includes later `01 01` |

Raw big-endian `0x0401` and `0x0402` occur in the DTC-data areas, with other occurrences in descriptors/calibration/code. This supports event-table presence of P0401/P0402 code candidates, not a one-to-one event meaning. The two adjacent records `0xEB/0xEC` share generic handler `FUN_00086FB4`; `0xEA` uses `FUN_000876FC`. Existing call-edge inventory shows `FUN_00091958` calls both handlers at `0x91AE4/0x91AE8`. This identifies an execution/call cluster only; it does not establish those calls as EGR-flow monitor logic.

The previous event inventory only called out airflow family events `0x68/0x69` with P0100/P0104 payloads. It explicitly left EGR/DPF family callers and reactions untraced. No report found here supplies a verified P0402 monitor function, event-to-DTC selector interpretation, thresholds, debounce, or reaction chain.

## P0402 / airflow estimator status

**Verified:** Event/DTC data contains `0x0402` as above. Firmware has airflow-family DTC candidates `P0100/P0104` in events `0x68/0x69`. Prior analysis found no verified EGR-flow map and no EGR/DPF calibration semantics.

**Not verified:** A P0402 monitor's actual inputs; measured fresh-air signal(s); MAP/IAT/cylinder charge estimate; EGR command/position feedback; target-vs-measured flow equation; enable conditions; thresholds; persistence/debounce; event status writes; and torque/fuel reaction. Thus no defensible claim can be made that the P0402 path in this particular image uses a specific MAF/MAP/IAT estimator or that a given sensor/configuration caused a mismatch.

JLR's reported general mechanism from the supplied email context—compare expected cylinder gas flow with measured fresh air to infer EGR flow—is consistent with an air-mass residual strategy, but remains external/context evidence, not a recovered NNV505100 code path. A P0100/P0104 code candidate is not enough to prove MAF is used by P0402.

## LTB00124 torque-validity comparison

The local TSB summary identifies LTB00124 (28 Feb 2008) as EU4 TDV6; P0401 low EGR flow occurs in cold ambient after deceleration, with an 88 C thermostat. The bulletin says EGR closes and ECM stores P0401 when engine temperature reaches 97 C for 10 seconds; “the engine torque calculation is prevented causing multiple warning lamps.” Remedy is 82 C thermostat LR009562, not a PCM reflash. Scope is P0401 and the bulletin's stated vehicle/VIN ranges, not P0402 or P0087.

No matching static trace was found for an EGR-close/high-coolant condition invalidating torque, a torque-validity status bit, or an associated CAN/T​​CM warning cascade. The current NNV505100 evidence instead proves a separate P0087-family reaction: event `0x2B` -> `0x7FBB00/01` -> `0x7FBD9B` -> master reaction `0x7FBD5C`; it selects torque/RPM candidates that reach final torque request `0x7FA920` and requested quantity calculation. That is an internal derate/limit path, not evidence of torque-invalid status. No direct edge links EGR events `0xEA..0xEC` to this P0087 chain or to U2023.

Therefore LTB00124 and P0087 are materially different mechanisms in available evidence:

- LTB00124: documented torque calculation prevented during a specific P0401/high-temperature condition, followed by multiple warnings/suspension lowering.
- P0087: image-backed event reaction constrains torque request; no proven invalid-torque marker or warning/CAN cascade.
- P0402: code-table candidate found, but monitor and reaction remain unresolved.

The bulletin is evidence of a JLR-documented failure mode for its applicability range. It does not prove NNV505100 contains the same branch or that this vehicle is in that range.

## Vehicle/calibration applicability

Local notes say a 2007 AU brochure describes EU4, but engine/emissions variant and actual installed calibration are not verified. LTB00124 itself names EU4 and has VIN ranges recorded in `ECU-WRITE-PATH-REVERSE-ENGINEERING-2026-12-19.md`; that does not identify this vehicle.

No conclusive VIN/build-sheet evidence was recovered here for EU3 vs EU4, DPF fitment, or inlet-port deactivation hardware. Existing local electrical-document notes say inlet-port deactivation hardware distinguishes EU3/EU4, but this analysis did not verify the vehicle hardware. Need VIN/build sheet and physical/harness confirmation to settle applicability. The binary identity/F188 `NNV505100` alone was not shown to encode a human-readable emissions class.

## Blockers and next steps

1. Recover/identify `FUN_00086FB4` and `FUN_000876FC` data flow to determine whether their generic call cluster implements EGR, and decode DTC-data selector format.
2. Trace status writers for `0x7FBD01..03`, state `0x7FA40C/10/14`, and callers around `0x91958`; connect to any monitor inputs and `FUN_00468CBC`-style event qualification.
3. Search all writes/reads of MAF/MAP/IAT, EGR command/position, and relevant air-charge RAM; require a connected path from estimator to event `0xEB/0xEC` before naming an equation or threshold.
4. Identify torque validity/status and CAN output validity semantics separately. Current scan/report evidence does not establish either.
5. Confirm vehicle VIN/build configuration, PCM F188/calibration, EU class, DPF and inlet-port hardware before applying LTB00124.

## Evidence classification

- **Verified:** Event records and pointers above; `0x0401/0x0402` code bytes in adjacent DTC data; image hash; distinct proven P0087 torque-request reaction; contents/scope summary of LTB00124 in local docs.
- **Inferred/context only:** `0xEB/0xEC` may be P0401/P0402-related events; JLR's general MAF residual explanation may describe this calibration; P0401/torque-validity branch may exist in a matching EU4 calibration.
- **Unresolved:** Event semantic assignment; monitor/estimator implementation; debounce/reaction; torque-validity/CAN cascade; this vehicle's exact emissions configuration and LTB applicability.

