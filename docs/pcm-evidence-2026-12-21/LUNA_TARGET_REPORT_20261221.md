# Hidden rail-pressure target chain — Luna report (2026-12-21)

Scope: offline static analysis only. No PCM communication, flash/write, vehicle contact, or source-doc edits.

## Verified facts
- Image `NNV505100.bin` was analyzed as base `0x80000`; expected SHA-256: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- `FUN_0045A3A4` writes target candidate RAM `0x7FA4AA` after selection, clamp/floor/min-limit logic, and slew. It selects `0x7FA4A4` by default, `0x7FA4A6` under flag `0x7FBBEE`, or `0x7FA6D8` under `0x7FBE3A`; forced `0x7FA49E` under `0x7FBD3E`. Evidence: `rail_45a7d8.c`.
- `FUN_0045A114` writes `0x7FA4A4` from `0x7FB2CA` (`r13-0x4D26`). It updates counters/state and compares against `0x7FA4B0` (`r13-0x5B50`); calibration operands include `r2-0x462A`, `-0x4624`, `-0x4200`, `-0x4670`, and `-0x41BC`. No producer/map/units for `0x7FB2CA` established. Evidence: `dec_45a114.c`, `rail_target_map_A23.txt`.
- `FUN_0045A2C0` writes `0x7FA4A6` only when flags `0x7FBBED`/`0x7FBBEE`-adjacent state bytes (`r13-0x4403/-0x4402`) are nonzero. It combines signed terms from `0x7FB2D0` and `0x7FB2D2` with a `FUN_00407040` result into `FUN_00408C04`; inputs include `0x7FA9AA` (`r13-0x5646`), `0x7FBE92` (`r13-0x415E`), `0x7FA76A` (`r13-0x58C6`), and `0x7FBC0D` (`r13-0x43E3`). Evidence: `dec_45a2c0.c`.
- Pointer-table words at `0x40D564/570/578/580/58C/5B0/5D0/5DC` point into ROM, but pointer contents alone do not reveal descriptor type, axes, units, or map semantics. Values are catalogued in `rail_target_map_A23.txt`.
- `0x7FA4AE` is normalized QADC channel `0x17` data, mapped through axis `0x8414A6` and table `0x843002` to `0..65535`, not direct pressure counts. The earlier `0x842002` pressure-scale interpretation is invalid; its blocks belong to maps used by `FUN_004721A8`. Evidence: primary trace doc, A22 lines 128–130.
- `FUN_00457648` computes `0x7FA46C = sat_sub(0x7FA4AA, 0x7FA4AE)`. `FUN_0044E630` consumes this shortfall in P0087/P117D/P2290 qualification and event `0x2B` reporting. Thus target-minus-sensor and diagnostic use are proven; physical identity/scale of target remains unproven. Evidence: primary trace doc lines 74–107 and 132–140.
- Clamp values `9102..60075` are raw 16-bit bounds. Calling them 13.9–91.7% full-scale is only arithmetic; no evidence establishes normalized encoding or bar conversion.

## Assessment (inference, not proof)
`0x7FA4AA` is a strong requested-rail-pressure candidate because it is subtracted from sensor-derived `0x7FA4AE` and feeds P0087 qualification. Static evidence reviewed does not establish bar units, torque/fuel proxy status, or setpoint-map axes. Sensor value is normalized; target may share that representation, but this is unverified.

## Unresolved
- Producer/source and calibration axes for `0x7FB2CA` and `0x7FA6D8`.
- Descriptor formats and actual axes/value arrays behind the pointer lists; whether any are pressure, torque, fuel, or corrections.
- Physical scale/conversion of `0x7FA4AA` and exact relationship to the normalized sensor channel.
- Whether an explicit RPM/torque/fuel-quantity rail setpoint map exists or target derives indirectly from other control state.

## Next concrete step
Use complete Ghidra xrefs or validated raw PPC store scans to find every writer of `0x7FB2CA` and `0x7FA6D8`, decompile those producers, then resolve descriptor format from the lookup helper implementations (`FUN_00407040`, `FUN_00405804`, `FUN_00406C80`, `FUN_00406B40`) and correlate their pointer slots to actual outputs. Preserve evidence for each axis/value pair; do not assign physical units until a conversion or labeled diagnostic path proves them.

Evidence consulted: `rail_target_map_A22.txt`, `rail_target_map_A23.txt`, `rail_45a7d8.c`, `rail_457648_full.c`, `dec_45a2c0.c`, `dec_45a114.c`, and `FMEM-P0087-REACTION-TRACE-2026-12-20.md`.
