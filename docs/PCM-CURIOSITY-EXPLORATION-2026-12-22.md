# PCM curiosity exploration — 2026-12-22

Offline, read-only survey of NNV505100 (2.7 TDV6). Three focused passes:
calibration maps/limits, diagnostic/service surface, and fault monitors/reactions.
Source reports in `docs/pcm-evidence-2026-12-21/` (`LUNA_ECU_EXPLORE_*`).

## Diagnostic/service surface

- UDS `0x22` DID handler `0xA8328` -> lookup/format `0xA8000`; 88x12-byte
  descriptors at `0xAE020` (copy `0xAE5D8`), plus separate 30-entry table
  `0xAEE24-0xAEF8B` and a compact DID/index table near `0xAEC04`.
- Interesting candidate DID clusters (meaning not yet proven): `12B5-12BA`
  (16-bit RAM values `0x7F9E1A-0x7F9E24`), `1300-1305` (spread across
  `0x7F9ED4-0x7F9FEE`), `12BF/12C0/12C1/12C2`, `091F/096E/099F/09D2`, `1412`,
  `1671`, `4962/4965/4926`, `9928`. Known live DIDs remain `1297/1298/168E/1294`
  plus `12BF` per prior runbook.
- Service dispatch table `0xADDEC-0xADEF3` has 22 entries. Handlers found for
  `10`/`3E` outside table and `01-09`, `11`, `14`, `19`, `22`, `23`, `27`, `2A`,
  `2C`, `2E`, `2F`, `31`, legacy `BA/BB`. Risky state-changing services:
  `11` reset, `14` clear DTC, `27` security, `2A` periodic reporting, `2E`
  write, `2F` output control, `31` routine control — do not probe casually.
- **ReadMemoryByAddress `0x23` does exist** with handler `0xA991C`. Its expected
  format is `23 44 <BE32 address> <BE32 size>` (size 1-254) and an allowlist at
  `0xAEB90` covering `0x00150000-0x0015FFFF`, `0x007F8000-0x007FE4D4`, and
  `0x007FE55C-0x007FFFFF`. Earlier car probes did not use the `0x44` ALFID
  format, so this is an untested read-only possibility, not a proven path.
- RoutineControl RIDs at `0xAEF8C`: `0409` (security-gated, purpose unknown),
  `F000` (security+extended, calls `FUN_00098840`), `4003` (SDD: vehicle speed
  limit), `400C` (SDD: lift-pump reset), `400F` (unresolved). Control routines
  are not generic reads; do not send `31` without a plan.
- Identity strings in image: `ERCOSEK V4.1.16 MPC555 (c)ETAS Nov 21 2001`,
  `LP1404400`, `10102304AA`, `10095458AA`, `LP144010`. No VIN/serial block
  proven in this pass.

## Calibration/map survey

- Speed/RPM/torque limits, fuel-temperature derate, valve compensations, target/
  quantity map families already covered in other docs. Key reference maps:
  hot-fuel torque ceiling `0x867BB4` (16x16, RPM 500-4700, fuel-temp byte axis;
  outputs around 140-331 Nm at hot end); P0087 fault curve `0x40D90C`
  (300,300,200,120...,105,86,80,83,85,105,0 Nm at RPM keys 16-4200).
- Conditional RPM candidate `0x7FA774=4100` under P0087 reaction (normal default
  `5500`); separate aggregate `0x7FBD5F` produces a `2000` rpm candidate in
  `FUN_0047D434`, not attributed to P0087. These are candidates, not proven
  delivered governors.
- Normal torque path `0x7FA920` -> `FUN_00459D70` -> `0x7FA4A0` -> `FUN_0045A114`
  -> target `0x7FA4A4/0x7FA4AA`; injection-quantity components
  `0x7FA4FA..0x7FA504` sum to `0x7FA506`, zero gate `0x7FA7EC` 0/0x40.
- Dead/flat calibration cases in this image: `0x40D478` hot-fuel rail-target
  adder all zero; `0x40D5B0` bytes zero; `0x40D5D0` columns identical across
  fuel-temp axis.
- Survey did not find verified labels/axes for a vehicle-speed limiter, idle
  target, glow timing, fan, turbo/boost, EGR/DPF, pilot timing, or launch/sport
  map in reviewed artifacts. Absence is not firmware-wide proof.

## Fault monitors/reactions

- Event/DTC table at `0x40FAB4 + event*0x14`; sequential records `0x00..0xF2`
  (243 records). Fields: handler/status/data/state/flags at +0/+4/+8/+C/+10.
  Status pointers `0x7FBC17..0x7FBD09`, state pointers `0x7FA064..0x7FA42C`.
- Fuel/rail-related events: `2B` P0087/P117D/P2290 (state `0x7FA110`, data
  `0x86846E`); `2C` P0088; `2D` P117E; `2E` P0089/P116F; `2F` P000E; `30` P0089;
  `31` P0191; `6E` P0087; `6F` P0088; `71` P0092/P0091/P0090; `72` P0091;
  `73/74` P0004/P0003/P0001. Fuel-temperature candidates `3A` P0183/P0182,
  `3B` P0184, `D5` P0181; airflow `68/69` P0100/P0104; glow `6A/6B/6C`
  P0384/P0383/P0670/P0380; other event payloads need authoritative name
  validation.
- P0087 reaction path still only reaches torque/RPM-limit candidates and final
  torque request `0x7FA920`; no verified fault-triggered engine stop, injector
  disable, relay cutoff, or generic severe-fault fuel cut found. `0x7FA7EC`
  zero-quantity writer has no direct P0087 input.
- 2000-rpm candidate belongs to a separate aggregate `0x7FBD5F`; not P0087.
- Fault-table DTC bytes alone do not prove monitor implementation or reaction;
  many monitor callers/debounces remain untraced.
