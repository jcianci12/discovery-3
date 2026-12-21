# Target selector and scale — third round (2026-12-21)

Offline/static only. Image `NNV505100.bin`, base `0x80000`; no PCM write/vehicle/email. `luna_target3_scan.py` records exact r13-relative memory ops (PPC `sth=0x2C`; `lhz=0x28`).

## Verified facts
- Selector flag `0x7FBBEE` (`r13-0x4402`) is dynamic: stores at `0x42A190/214/258/2D0/394` plus init store `0x88D44`. In `FUN_0042A0E4`, this byte is state-machine output: branches set it to 1 for state transition and 0 on alternate transitions; the same routine sets paired `0x7FBBED` (`r13-0x4403`) to 0 in one transition. Evidence: `dec_42a0e4.c`, scan script.
- Therefore candidate `0x7FA4A6` is conditional/state-selected, not proved default or active in normal idle. `FUN_0045A3A4` uses `0x7FA4A4` only when `0x7FBBEE=0`, `0x7FBE3A=0`, and forced mode `0x7FBD3E=0`; calibration image alone does not reveal runtime state.
- `0x7FBE3A` has only two exact r13-relative reads (`0x45A3CC`, `0x45A658`), no matching store. It may be pointer/non-r13-written or constant-by-init not caught by this displacement scan; its runtime value remains unknown.
- `0x7FBD3E` has a genuine `stb` at `0x459D68` and selector read `0x45A3C0`. `FUN_00459CF4` sets source value `0x7FA49E` (`r13-0x5B52`) from zero, `0x7FA6D6` (`r13-0x591A`), `0x7FA8A8` (`r13-0x5748`), or calibration `0x85AE74`, then sets `0x7FBD3E` accordingly. Thus this is a conditional forced-value mode, not evidence of a normal target map.
- `0x7FBD3D` has only init `stb` at `0x8E3E0`, then selector read. `0x7FBD8D/8B/8E` have init stores at `0x912EC/F0/F4` and runtime stores in `0x45ECxx`; clamp selectors can change dynamically. Their semantic trigger producer is unresolved.
- `0x7FA49C` has only init write previously found; `0x7FA49E` is produced as above. No `0x7FA6D8` writer found; only selector load at `0x45A3D8` and another load at `0x45A658` in scan evidence.
- Numeric scale check: no conversion edge found that maps target or sensor normalization to bar. Clamp words remain `9102` and `60075`; these correspond arithmetically to 13.9%/91.7% of 65535 only. No basis to claim bar, 0.1-bar counts, or an actual normal-running pressure range.

## Inference / unresolved
Most parsimonious role remains a requested-pressure-like quantity in a representation comparable to normalized sensor `0x7FA4AE`, because their difference feeds P0087 qualification. State flag `0x7FBBEE` is clearly dynamic, so A22 path selector cannot be presumed default during all normal operation. Warm/idle flag values and active mode are unknown; no static snapshot proves them.

Next: decompile callers/state producers around `FUN_0042A0E4`, `0x45EC0C..0x45F864`, and startup writers to identify run-state conditions; inspect initialized RAM defaults and any pointers/indirect stores for `0x7FBE3A`/`0x7FA6D8`. For scale, locate a target/sensor consumer that emits a labeled engineering-unit value or known DID conversion; avoid interpreting clamp numerics alone.

Evidence: `dec_42a0e4.c`, `dec_459cf4.c`, `dec_45a3a4.c`, prior target/fuel-temp reports, `luna_target3_scan.py`.
