# Fuel temperature contribution to P0087 generation — 2026-12-21

## Scope and verdict

Offline, read-only static review of `NNV505100.bin` (base `0x80000`; expected SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`). No PCM write, vehicle access, or live test.

**Verdict: no proven direct fuel-temperature input to the P0087 event qualifier; indirect fuel-temperature contribution remains possible through target generation.** Do not claim “fuel temperature cannot affect P0087.” Exact unresolved edge is whether fuel-temp-derived torque limit, through `0x7FA920 -> 0x7FA4A0 -> target candidates -> 0x7FA4AA`, changes the target-minus-sensor error enough to satisfy event `0x2B` qualification.

## Verified direct monitor inputs

- `FUN_00457648` computes signed saturated error `0x7FA46C = 0x7FA4AA - 0x7FA4AE`; `FUN_0044E630` consumes it as `r13-0x5B84`. Event `0x2B` codes include P0087/P117D/P2290, then generic debounce/queue/report path. Evidence: `FMEM-P0087-REACTION-TRACE-2026-12-20.md` §Lane B round 9; `laneB\B5_P0087_EVENT_TO_REPORT_TRACE.md`.
- Inspected full saved monitor decompile `laneB\p2_dec_44ed00.c`. The P0087/P2290 code selection block uses error magnitude/sign, counters, state bytes, and `r13-0x5AEA`; it has no read of fuel-temp RAM `0x7FBEA3` (`r13-0x414D`) or `0x7FBEA2` (`r13-0x414E`).
- Monitor does perform a temperature-indexed lookup at `0x44E9xx`: `FUN_00406DC0(&PTR_DAT_0040D3B4, *(u8 *)(r13-0x415E))`, i.e. RAM `0x7FBE92`, then compares result to `r13-0x5B3E`. This input is distinct from fuel-temp bytes `0x7FBEA2/A3`. Its physical sensor identity is **unresolved** in evidence reviewed. This is not evidence of a fuel-temp gate.
- `r13-0x5646` is engine speed (DID `0x128C`), not temperature. Other monitor qualifiers include normalized error and state/counter variables. Exact physical meanings for every qualifier are not established.

## Fuel temperature acquisition and target/sensor paths

- Fuel-temperature path is proven: raw QADC count `0x7FAA5A` -> `FUN_000922EC` and descriptor `0x40E0D8` -> pre-FMEM `0x7FBEA2`; FMEM selects post-FMEM `0x7FBEA3`. Fuel-temp map `0x867BB4` reads post-FMEM `0x7FBEA3` and produces torque ceiling `0x7FA520`, then min-selects through `0x7FA4F8 -> 0x7FA938 -> 0x7FA920`. Evidence: fuel-temp doc §§Lane B rounds 2–7 (especially 736–989, 999 onward).
- Sensor candidate `0x7FA4AE` is sampled from QADC channel index `0x17` and converted in `FUN_0008E4B8` using axis `0x8414A6` (keys 6554/58930) and values `0x843002` (`0`, `0xFFFF`). This is a normalized two-point conversion, not a temperature-indexed compensation lookup. Evidence: `FMEM-P0087-REACTION-TRACE-2026-12-20.md` §A22, lines 126–130; `laneB\a22_dis8e4b8.py`.
- Target candidate `0x7FA4AA` is selected/slewed in `FUN_0045A3A4`; its upstream `0x7FA4A4` and `0x7FA4A6` producers differ. `FUN_0045A2C0` visibly indexes tables with `r13-0x415E` (`0x7FBE92`), not fuel-temp RAM. `FUN_0045A3A4` does read fuel temp `r13-0x414D` for `0x40D5B0` / `0x40D5D0` lookups. But the `0x40D5B0` output bytes are all zero, and `0x40D5D0` columns are identical across fuel-temperature axis; hence those specific target-limit terms do not vary with fuel temp in this calibration. Evidence: `laneB\dec_45a3a4.c`; fuel-temp doc lines 84–98 and 146–150.
- `FUN_0045A114` has no direct fuel-temp read in saved decompile `laneB\dec_45a114.c`; it computes from state/accumulator inputs. Target producer ancestry is not fully resolved, so absence of direct read in these three functions does not prove no upstream indirect effect.

## Causal interpretation

**Proven:** fuel temp can change torque setpoint `0x7FA920`; `0x7FA920` feeds torque/fuel conversion and documented downstream inputs to target-production chain. Thus an indirect target-side effect on `0x7FA4AA` is plausible and has an upstream dataflow path, but the exact numeric/sign path from temperature cap to `0x7FA4AA` is not yet proven.

**Not proven:** that the cap changes the monitor error in a direction that causes P0087, that it crosses monitor gates, or that it causes the event `0x2B` DTC selection. Fuel temp does not appear as a direct qualifier in `FUN_0044E630`; no direct threshold on `0x7FBEA3` found in that function. The separate `0x7FBE92` temperature-table input must not be mislabeled fuel temperature without resolving its producer/descriptor.

## Missing edge / next static work

1. Resolve producer, conversion/table, and DID identity of `0x7FBE92` (and `0x7FA72A` / `r13-0x58C6` if needed); determine whether either aliases a distinct engine temperature sensor.
2. Complete numeric provenance from `0x7FA920` into `0x7FA4A4`/`0x7FA4A6` and the active selector path to `0x7FA4AA`, including calibration and mode flags.
3. Test whether fuel-temp-only changes can alter `0x7FA4AA - 0x7FA4AE` and whether resulting error meets the event-`0x2B` gates. Current static evidence supports possibility, not causality.

## Evidence limitations

No claim of global absence from entire firmware: this review covers saved decompiles and documented dataflow. No live values, scheduler timing, or operational event trace. Existing fuel-temp document claims that P0087 trigger is not directly caused by the torque map remain valid as “no direct edge proven,” not as proof that indirect influence is impossible.
