# P0087: can DTC stay while fault torque map is bypassed? (2026-12-26)

Offline static investigation only. Image `NNV505100.bin`, base `0x80000`, r2 `0x848230`, r13 `0x7FFFF0`, SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`. No vehicle/PCM writes.

## Answer

There is a **candidate calibration mask** that separates the P0087 DTC/monitor from the master reaction flag, without editing the fault torque curve `0x40D90C`.

## Evidence

`FUN_0044E630` (P0087 monitor):
- Takes the pressure-error qualification and chooses DTC type `bVar14` (`0x10`/`0x11`/`0x12`/`0x14`; P0087 is `0x11`).
- Calls `FUN_00468CBC(0x2b, bVar14, cal count=2, cal threshold=10, 1)` for event `0x2B` maturation/reporting.
- Separately sets fault-active bits in `0x7FBB00/01`: P0087 sets `0x7FBB00 |= 0x10`.

`FUN_0045F414`:
- Sets aggregate `0x7FBD9B` (`r13-0x4255`) from many flags, including `0x7FBB00 & 0x10` (P0087), gated by the calibration word at `r2-0x3f7a` (`0x8442B6 = 0xFFFF`).

`FUN_0045B43C`:
- Builds `cVar15` from several OR terms.
- One term is `(0x7FBD9B != 0) && (*(ushort*)(r2-0x44dc) & 0x0002)`.
- `r2-0x44dc = 0x843D54 = 0x077B`; bit `0x0002` is set.
- `0x7FBD5C` (`r13-0x4294`) = `cVar15` (unless an override flag `r2-0x3eb8 = 0` at `0x844378` is set, which it is not).
- `0x7FBD5C` is the master reaction flag consumed by `FUN_00465B10` (selects fault torque curve `0x40D90C`) and `FUN_0047D434` (4100 rpm candidate).
- `0x7FBD9B` direct reader inventory in reviewed evidence: only `FUN_0045B43C`.

## Candidate experiment (bench/spare PCM only; not for road PCM)

Option A — clear bit 1 in calibration mask `0x843D54`:
- `0x843D54: 0x077B -> 0x0779`.
- Expected: P0087 event qualification, `0x7FBB00` fault-active bits and `FUN_00468CBC(0x2B,...)` DTC maturation remain active; `0x7FBD9B` may still set but its term into `cVar15` is masked, so `0x7FBD5C` stays 0 if no other fault source is active; fault torque curve `0x40D90C` and RPM candidate are not selected.
- Untouched: fault torque map `0x40D90C`, P0087 monitor thresholds, DTC data block `0x86846E`.

Option B — clear bit 0x10 in `0x8442B6` (`0xFFFF -> 0xFFEF`):
- Gates P0087 `0x7FBB00|0x10` out of `0x7FBD9B` aggregate. Wider/unknown side effects than Option A; inspect consumers first.

## Caveats

- Static inference; `cVar15` has other OR terms (other fault families). Must prove on bench that P0087-only does not set `0x7FBD5C` via another term.
- DTC/MIL reporting path is separate at function level but not yet tested with a modified image.
- This bypasses the protection reaction; rail pressure can still collapse and damage/stall the engine. Research only.
