# Target-chain round 6 — 2026-12-21
- Offline/read-only; image SHA-256 verified unchanged: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- Driving producer confirmed: `FUN_00459D70` stores `FUN_00416EFC(...)` output directly to `0x7FA4A0` (`r13-0x5B50`); `FUN_0045A114` consumes it and writes `0x7FA4A4` (`r13-0x5B4C`), later selected into `0x7FA4AA` when `0x7FBBEE=0`.
- `FUN_00459D70` indexes 16×16 lookup families by engine-speed input `0x7FA9AA`/DID `0x128C` (axis 250..4500) and selected torque-setpoint input (`0x7FA920` or alternate `0x7FA94C`, each offset by `0x8000`; axis encoded 32768..50368).
- Raw map cells at descriptors `0x40BFF4..0x40C048` span about 8010..63716 (~244..1945 bar under proven normalized scale); pressure-target interpretation is strong, but `FUN_00416EFC` composition and 0x7FA4A0 engineering units are not independently calibrated.
- `FUN_0045A114` is a gated accumulator/ramp, not a direct copy: it compares A4A0 with calibrations, calls `FUN_00408E50`, updates counters/accumulators, then writes A4A4; common target clamp/slew follows.
- State2 sets `0x7FBBEE=1` and selects A4A6 (D564 temp-like × RPM map); state4 sets `0x7FBBEF=1`, so `FUN_0045A3A4` skips update and holds current target; state8 sets `0x7FBBEE=0` and selects driving A4A4 path.
- Raw PPC writer scan (`a22_scan_writers.py`) found only `0x45A778/790/7A0/7AC` runtime stores to A4AA plus startup init; no alternate state4 writer found. State4 hold is supported by sole runtime selector/update path.
- State2↔4/8 transitions depend on RPM thresholds and demand-versus-threshold branches in `dec_42a0e4.c`; exact real-driving state still needs runtime state/flag snapshot.
- Evidence/scripts: `dec_459d70.c`, `dec_45a114.c`, `dec_45a3a4.c`, `dec_42a0e4.c`, `luna6_mapstats.py`, `luna6_calprobe.py`; units and final combiner remain caveated.
