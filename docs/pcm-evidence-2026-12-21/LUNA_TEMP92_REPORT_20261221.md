# RAM `0x7FBE92` / P0087 fuel-temperature check

- **Verified:** `FUN_000828C8` samples QADC logical index 7, converts through descriptor `0x40E128`, and stores byte at `0x7FBE93`; DID descriptor rows at `0xAE044` and `0xAE5FC` map DID `0x4926` to that byte.
- `FUN_00092174` copies `0x7FBE93` to `0x7FBE92` when `0x7FA7BA` is within calibration bounds; otherwise it substitutes calibration byte `0x844072`. So `0x7FBE92` is a guarded temperature-like sample, not fuel-temp RAM.
- Fuel temp is separate: raw count `0x7FAA5A` -> `0x7FBEA2` (DID `0x168E`) -> post-FMEM `0x7FBEA3`; no alias to `0x7FBE92` found. QADC index 7 plus temperature conversion make coolant a plausible identity, **not proven**; DID `0x4926` label and physical channel remain unresolved.
- `FUN_00406DC0` is a 1-D piecewise-linear lookup. `0x40D3B4` points to 16-bit outputs `0x842FF2`, indexed by byte axis descriptor `0x840F4A`; input is raw temperature-byte domain. Engineering units of outputs are undocumented.
- In `FUN_0044E630`, lookup output is compared against `0x7FA4B2` (`r13-0x5B3E`), normalized QADC rail-sensor value. This sets `bVar18`, later submitted to event `0x31`; it is not the event-`0x2B` P0087 selector.
- **P0087 conclusion:** no direct fuel-temperature input to event `0x2B` generation was found. `0x7FBE92` is a separate temperature-like plausibility input; fuel-temp indirect effect via torque/target path remains possible but unproven.
- **Unresolved:** physical identity of channel 7/DID `0x4926`; exact `0x7FA7BA` validity-bound meaning; full calibrated meaning/units of `0x40D3B4` outputs; whether fuel-temp torque cap changes P0087 target-minus-sensor enough to pass event gates.
- Integrity: source image SHA-256 rechecked as `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`. Read-only analysis; report and `temp92_check.py` saved only under `laneB`.
