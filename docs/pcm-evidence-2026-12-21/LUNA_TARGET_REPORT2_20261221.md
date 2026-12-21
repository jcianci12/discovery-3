# Target-chain continuation — 2026-12-21

Scope: offline/static, read-only. Image base `0x80000`; no PCM/vehicle/email action. Scan script: `luna_target_scan.py` (exact r13-displacement matches; `sth=0x2C`, `lhz=0x28`).

## Verified
- Raw scan finds genuine `sth` writes to `0x7FB2CA` only at `0x45A194`, `0x45A1C0`, `0x45A1F0`, all inside `FUN_0045A114`; `0x45A28C` is an `lhz`, not a write. Thus `FUN_0045A114` itself produces this intermediate from calibration/state branches; there is no separate writer in the scan. Decompile: `dec_45a114.c`.
- That producer builds the value from state/accumulator (`r13-0x641C`, `-0x6418`, counter `-0x4D24`) and calibration `r2-0x4200/-0x462A/-0x4624`; it also compares against `0x7FA4A0` (`r13-0x5B50`). Source physical units remain unknown.
- `0x7FA6D8` has no matching r13-relative store in image; scan finds only `lhz` at `0x45A3D8` (load in target selector). It may be written through another base/pointer or non-standard path; producer not found.
- `0x7FA49E` has four genuine `sth` matches at `0x459D18/34/50/60`, all in forced-value path `FUN_00459CF4` (known from prior evidence). `0x7FA49C` has one `sth` at startup/init `0x8E3D8`; runtime consumer at `0x45A408` is `lhz`. No runtime producer found.
- Helper decompiles establish descriptor behavior: `FUN_00407040` bilinearly interpolates 16-bit outputs over two encoded axes; `FUN_00405804`, `FUN_00405530`, `FUN_0040608C` interpolate byte outputs over two axes; `FUN_00406C80` and `FUN_00406B40` interpolate byte outputs over one axis. They consume descriptor slots `[data, axis1, axis2, ...]`; axis headers contain count/offset metadata. Evidence: `dec_407040.c`, `dec_405804.c`, `dec_405530.c`, `dec_40608c.c`, `dec_406c80.c`, `dec_406b40.c`.
- `FUN_0045A2C0` calls those helpers on D564/D580/D570/D58C/D578, producing an unsigned 16-bit base term plus signed byte-centered (`value - 0x80`) correction products, then saturates result to `0x7FA4A6`. Thus these are 2-D lookup/correction structures, not one simple rail setpoint map. Axis physical units are not established.
- `FUN_0045A3A4` uses `0x7FA920` (`r13-0x56D0`) as a lookup input in D5DC/D5B8/D5C4 paths; it applies minimum/clamp/rate limiting before writing `0x7FA4AA`. So torque-setpoint state has a proven input edge into target limiting, but not a proven numerical effect on selected candidate or output for any operating point. Fuel-temp report indicates D5B0 outputs zero and D5D0 columns identical for this calibration; those specific limit terms do not vary with fuel temperature.
- Descriptor pointer/data bytes were dumped by the scan, but no labeled axes/units could be decoded safely. Some correction data contain repeated `0x80`-centered bytes; this indicates zero correction at those cells, not a physical scale. The pointer lists are in `rail_target_map_A23.txt`.

## Inference / unresolved
- `0x7FA4AA` remains a strong requested-rail-pressure candidate because target-minus-sensor feeds P0087 qualification, but neither bar units nor normalized scale are proven. No target map axes can yet be called RPM/torque/fuel quantity.
- No complete numeric path from `0x7FA920` or `0x7FA4A0` to `0x7FA4A4/0x7FA4A6` is established; `0x7FA4A0` is a gate/comparison input to `FUN_0045A114`. Fuel temperature can affect the torque ceiling upstream, but its propagation into the active candidate and P0087 error remains unproven.
- Next step: decode encoded axis-header and descriptor layouts using known-good maps plus helper callers, then identify labels/known scale through actual consumer conversion; separately locate non-r13 or pointer-based writers of `0x7FA6D8` and inspect `0x45A114` callers/producers of its accumulator inputs.

Evidence: `LUNA_TARGET_REPORT_20261221.md`, `LUNA_FUELTEMP_REPORT_20261221.md`, `dec_45a114.c`, `dec_45a2c0.c`, `dec_45a3a4.c`, helper decompiles above, `rail_target_map_A23.txt`, `luna_target_scan.py`.
