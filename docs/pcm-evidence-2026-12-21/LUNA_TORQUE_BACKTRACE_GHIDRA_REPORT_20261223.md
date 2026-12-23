# Torque monitor backward trace — 2026-12-23

## Scope and evidence

- Offline static review only. No PCM, vehicle, network, email, or repository writes.
- Target `NNV505100.bin`, base `0x80000`, `r13=0x7FFFF0`, `r2=0x848230`.
- SHA-256 verified after review: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- Primary function body reviewed from existing Ghidra decompile artifact `laneB/torq_465668.c`. Its header identifies `FUN_004655c0 @ 004655c0`; other `torq_465*.c` files repeat same full function body from interior target addresses.
- Evidence base also includes `LUNA_FOLLOWUP_EVENT_6E_TORQUE_REPORT_20261223.md`, torque variable/monitor reports and P0087 cascade report. Full native xref export for this pass was not available; references below are the documented displacement-scan references, not a fresh complete Ghidra xref census.

## `FUN_004655C0`: verified behavior

The body reads signed halfwords at `r13-0x624E` (`0x7F9DA2`), `r13-0x56DA` (`0x7FA916`) and `r13-0x48B0` (`0x7FB740`). Directional comparisons are explicit:

- `cVar10` becomes true when its enable gates pass, the associated byte gate at `r13-0x2DEE` is set, and `0x7F9DA2 >= 0x7FB740`.
- `cVar12` becomes true when its separate gates pass, the associated byte gate at `r13-0x2DED` is set, and `0x7FB740 > 0x7F9DA2`.
- When a pair of high-level condition bytes at `r13-0x4272` and `r13-0x2DE8` are clear, it copies `0x7FA916` into `0x7FB740`. Therefore `0x7FB740` is a stateful/selectable comparison value, not established as an independent sensor measurement.
- It forms status bytes and counters from those comparisons. The `cVar10` persistence counter at `r13-0x2DF9` saturates at calibration byte `r2-0x4225`; the `cVar12` counter at `r13-0x48AE` saturates at calibration halfword `r2-0x41D2`. The corresponding reached-limit flags are set on saturation.
- It derives a difference magnitude via `FUN_00407a0c(0x7FA916, 0x7F9DA2)`, converts/scales it through `FUN_00408af8`, `FUN_004078f8`, and `FUN_00408ed0`, then compares the result to calibration `r2-0x411C`. Exact units and calibration interpretation are unresolved.
- Additional lookup/interpolation calls `FUN_004077f8` select a replacement for `0x7FB740` from calibration/table inputs `r13-0x56D8` or `r13-0x56D6` indexed by `r13-0x48B2`. A final conversion writes `r13-0x56D2`.
- Final state bytes at `r13-0x4080`, `-0x407F`, `-0x407E`, and `-0x4081` classify comparison/transition outcomes. `r13-0x56D4` receives either comparison operand; `r13-0x56D2` receives a transformed result.

Thus the body is a gated, directional comparison/state machine with counters, calibrated tolerance and table-based state adjustment. It does not identify either operand as actual/delivered torque. Names, units, engineering scale, and physical meaning are not proven by this decompile.

## Operand producer and consumers

- Direct documented stores: `0x4655B8` stores halfword to `0x7FA916`; `0x465618` stores halfword to `0x7FB740`. Documented reads: `0x465614`, `0x46580C` for `0x7FA916`; `0x465664`, `0x4656EC`, `0x465A10` for `0x7FB740`.
- The function body establishes the **internal** `0x7FA916 -> 0x7FB740` copy under the described gates and later table-adjusted writes to `0x7FB740`. It does not reveal the upstream source feeding the `0x7FA916` store at `0x4655B8`; that assignment is outside the body start and requires incoming instruction/call-context trace.
- No resolved upstream edge from either store to an actual-torque estimator, fuel/air/load calculation, or named fault/limit producer is established in available evidence.
- DID evidence labels `0x7FA93C` driver request, `0x7F9DA2` post-transient request, and `0x7FA920` indicated torque setpoint. `FUN_004481C4` produces request-conditioned `0x7F9DA2` from `0x7FA93C` plus slew/hysteresis/calibrated bounds. This confirms request-side provenance for `0x7F9DA2`, not for the two comparison operands.

## Outputs and validity

The function writes many state bytes, but none maps directly to `0x7FBB70..73` in its decompiled body. Documented scan references for those bytes are separate: `0x7FBB71` stores at `0x087E0C`, `0x087EC8`, `0x47960C` and accesses near `0x479964/970`; `0x7FBB72` read at `0x45D770`; `0x7FBB73` stores at `0x087E08`, `0x087EC4`, `0x479290` and accesses near `0x4795EC/F8`. A limited opcode scan had no direct `0x7FBB70` reference. These do not establish a full reader/writer graph.

No evidenced path from `0x7FBB70..73` reaches final torque `0x7FA920`, requested quantity `0x7FA506`, CAN TX, diagnostic state, limp, or a validity/sentinel field. No invalid marker is identified. This is “not established,” not proof of absence.

## P0087 relationship

- **Direct, previously established edge:** P0087 event reaction selects fault torque/RPM candidates; `0x7FA928` and `0x7FA6CA` flow through `FUN_0043FE7C`, `0x7FA956`, `0x7FA954/58`, and final arbitration in `FUN_0043F08C` to commanded `0x7FA920`. `0x7FA920` also feeds requested-quantity computation at `0x7FA506`.
- **Not established:** P0087 reaction or pressure-sensor fault writes `0x7FA916`, `0x7FB740`, or `0x7FBB70..73`, or marks a delivered-torque estimate invalid. No direct edge links the torque comparison state machine to event maturation `FUN_00468CBC`.
- `0x7FA920`/`0x7FA506` belong to the request/arbitration side. They cannot be substituted for physical delivered torque.

## Findings and next static step

**Strongest result:** `FUN_004655C0` compares request-conditioned `0x7F9DA2` against stateful internal values `0x7FA916` and `0x7FB740`, then updates directional persistence/tolerance/lookup state. Available evidence does not prove an actual/delivered torque source or an invalid marker. P0087 demonstrably constrains commanded torque and quantity requests, but no direct path into this comparison network is proven.

**Unresolved:** identity and units for `0x7FA916`/`0x7FB740`; complete writer/reader references for `0x7FBB70..73`; whether status leaves this function via a downstream limit, diagnostic, or transmit path.

**Next bounded step:** In a dedicated Ghidra project copy, run a native reference export for all four byte addresses and the halfword globals; inspect disassembly and function boundaries around `0x4655B8/0x465618`, including callers and producer-side operands. Then follow each resolved output byte to its terminal consumers. Preserve request-vs-delivered distinction until producer dataflow proves otherwise.
