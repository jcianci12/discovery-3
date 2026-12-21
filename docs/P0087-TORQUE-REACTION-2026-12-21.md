# P0087 torque-path investigation

## Scope and source

Offline, read-only static analysis only. No vehicle, network, or PCM write used.
Image: `NNV505100.bin`, PowerPC BE, load base `0x00080000`.
SHA-256: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
RAM base: `r13 = 0x007FFFF0`.

## 2026-12-21 Lane B round: torque-path candidates

### Evidence

- `FUN_00461ec0` calls `FUN_0045A2C0`, `FUN_00459CF4`, `FUN_00459D70`,
  `FUN_0045A114`, and `FUN_0045A3A4` as one scheduled group. It later calls
  `FUN_00457648`, `FUN_00457D24`, and `FUN_00458FA8`, then the known output
  selector `FUN_0045710C`. Call proximity establishes execution grouping only.
- `FUN_0045A3A4` reads `r13-0x587A` (RAM `0x007FA776`) and compares it with
  calibration `DAT_0085AF26` at `0x0045A3B8`. The resulting Boolean at
  `r13-0x2F18` (`0x007FD0D8`) combines with calibration flag `DAT_0085B1FE`
  to enter a branch that computes a rate/step and updates `r13-0x5B46`
  (`0x007FA4AA`). The function also selects and clamps candidate values using
  `r13-0x5B4C`, `-0x5B4A`, `-0x5918`, `-0x5B54`, and calibration pairs at
  `0x0085AE76..0x0085AE80`, finally storing `r13-0x5B48`
  (`0x007FA4A8`). This proves arbitration-like calculations, not torque units.
- `FUN_0045A114` compares `r13-0x5B50` (`0x007FA4A0`) with calibration
  `r2-0x462A`, and compares a derived accumulator with `r2-0x4200`. It updates
  `r13-0x4D26` (`0x007FB1CA`), counters `r13-0x4D24` / `r13-0x6414`, state
  byte `r13-0x2F1B`, then writes `r13-0x5B4C` (`0x007FA4A4`) from `r13-0x4D26`.
  This confirms threshold/counter logic. No diagnostic identifier is present
  in this decompile.
- `FUN_0045A2C0` combines calibration lookups and writes intermediate values
  `r13-0x4D20`, `-0x4D1E`, `-0x6410`, then `r13-0x5B4A` (`0x007FA4A6`).
  Its caller grouping does not prove that these values are requested or
  indicated engine torque.
- Descriptor anchor `DID 0x1246 -> RAM 0x7FA776` identifies the byte as an
  exposed parameter, but available evidence does not establish its label,
  scaling, or physical meaning. Other descriptor candidates in the shared
  context likewise remain unlabeled absent verified scaling and data flow.
- Known rail-pressure descriptor is `DID 0x1671 -> RAM 0x7FA7DA` (2 bytes).
  This round did not establish a reference from that variable to the
  `0x45Axxx` group or to a diagnostic-report routine.
- Known final PCV/VCV output path remains `FUN_0045710C`: requests at
  `0x7FB238` / `0x7FB23A`, override inputs at `0x7F8A46` / `0x7F8A42`,
  duty outputs at `0x7FA454` / `0x7FA452`. No proven link connects the
  `0x45Axxx` group to these overrides or to a P0087 flag.

### Assessment and limits

The `FUN_0045A2C0` / `FUN_0045A114` / `FUN_0045A3A4` group is a useful
candidate for calibrated limit or rate arbitration. Calling it a torque-demand
versus calculated-torque path is **unproven**: no units, DID labels, or
calibration axes were decoded. A fault-triggered fuel/torque cut is also
**unproven**. Do not infer P0087 ownership from call order, nearby state bytes,
or calibration comparisons.

No P0087/P2290 threshold, debounce identity, fault-active flag, fuel quantity
zero/cap, engine-stop action, or causal rail-pressure-to-torque edge was
confirmed in this round. No protection-disable recommendation is made.

### Evidence files and next static step

Decompiles: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneB\dec_45a2c0.c`,
`dec_45a114.c`, `dec_45a3a4.c`, and `dec_controller.c`.
Next: resolve descriptor labels/scales for the torque candidates; trace
readers/writers of `0x7FA776`, `0x7FA744`, `0x7FA78C`, `0x7FA93C`,
`0x7FA962`, `0x7FBF88`, and `0x7FBF89`; then test for a complete static edge
from `0x7FA7DA` or a fault flag to an injection/fuel limiter and DTC reporter.
Do not assign semantic names until scaling and data flow agree.

## 2026-12-21 Lane B round: descriptor-anchor reference scan

- Re-scanned aligned PPC instructions in the exact image using `r13=0x7FFFF0`
  and load base `0x80000`. This was an indexed-displacement scan, not a complete
  Ghidra xref or semantic analysis.
- `DID 0x1671 -> RAM 0x7FA7DA` has only three matching references in this scan:
  halfword store at `0x42B30C`, halfword load at `0x439B78`, and halfword load
  at `0x479640`. This narrows the pressure-variable trace, but does not identify
  the storing routine or establish whether this is raw sensor pressure,
  converted pressure, or another value. The previously reported DID scaling
  remains unverified by this static scan.
- `DID 0x1246 -> 0x7FA776` has many references, including load at `0x45A5D0`,
  load/store at `0x462E18`/`0x462E70`, and a dense cluster from `0x463AC8` to
  `0x464FAC`. This confirms the byte is broadly consumed; it does not validate
  torque semantics or units.
- Other descriptor anchors also have references: `0x7FA744` (12), `0x7FA78C`
  (3), `0x7FA93C` (7), `0x7FA962` (10), `0x7FBF88` (8), and `0x7FBF89` (4).
  The raw scan alone cannot label them as demand, indicated torque, limits, or
  fault state. No semantic identity was assigned.
- No existing lane-B decompile contains the corresponding small-data offsets
  for these anchors, except `0x7FA776` in `dec_45a3a4.c`. No explicit
  demand-versus-calculated torque compare, min-selection limit chain,
  injection quantity zero/cap, P0087/P2290 diagnostic identity, or confirmed
  pressure-to-fuel reaction was established.

### Evidence and next step

- Source: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin`,
  SHA-256 unchanged from this document's source section.
- Candidate exact reference sites: `0x42B30C`, `0x439B78`, `0x479640` for
  `0x7FA7DA`; `0x45A5D0`, `0x462E18`, `0x462E70`, `0x463AC8..0x464FAC` for
  `0x7FA776`.
- Next useful static step: decompile the functions containing the pressure
  reference sites, then follow the pressure value into a diagnostic-report
  call or a proven fuel/torque limiter. The current scan does not prove that
  edge; retain all candidate labels as unresolved.
