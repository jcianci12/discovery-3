# FMEM fuel-temperature derate trace (2026-12-20)

## 2026-12-20 relay A1 checkpoint

Lane doc did not exist at start. Established it from shared CONTEXT.md facts and existing decompilation; complete threshold/derate trace remains open.

### Verified chain so far

- FUN_0047da78 @ 0x47DA78 loads mapped fuel-temp table through FUN_00406c80(&PTR_DAT_0040E0D8).
- It writes pre-FMEM byte to `r13-0x414e` = 0x7FBEA2.
- It checks FMEM flag `r13-0x4476` = 0x7FBB7A. Zero selects measured/table-derived byte; nonzero selects DAT_00867F62 = 0xBD.
- It writes final byte to `r13-0x414d` = 0x7FBEA3.
- Shared verified scaling for DID 0x168E: degC = raw*1.111111 - 144. Thus raw 0x5D ≈ -41 C, and FMEM 0xBD = 66 C. Live unplugged observation is -41 C; loaded 3 h unplugged produced no limp.
- Table begins at 0x86745A; pointer datum is at 0x40E0D8. Full bytes and downstream threshold consumers still require resolution.

### Evidence / limits

`C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\dec_47DAA4.c` lines 10-20 shows exact branch and stores. `CONTEXT.md` lines 23-27 records RAM mapping, scaling, reader list, and table prefix. This proves substitution and value conversion, not why 0xBD was selected or whether any downstream derate uses it.

### Next

Inspect readers of 0x7FBEA3 around 0x43CCDC/0x43CDD8 and remaining consumers; resolve r2-relative calibration operands and table bytes; trace gated output before claiming derate behavior. Explain unplugged bypass and FMEM value only from direct branch/threshold evidence. Mark inference separately.

## 2026-12-20 relay A4 checkpoint

### New consumer evidence

- `FUN_0043ab5c` @ `0x0043AB5C` consumes post-FMEM fuel temp (`r13-0x414D` = `0x7FBEA3`). Entry gate at lines 23-27 evaluates `(DAT_0085B227 == 0 && *(r13-0x43FA) != 0) || DAT_0085B09B < fuel_temp || FUN_00407B44(fuel_temp-0x32, other_temp-0x32) > DAT_0085B09D`. On true, it sets `r13-0x2E73=0` and `r13-0x4A90=0x4000` (or calls `FUN_00092618` when enable flag `r13-0x4129` is zero). On false with that enable flag set, it sets `r13-0x2E73=1` and derives `r13-0x4A90` from `r13-0x4A74` / `0x4000..0xFF00`.
- The following path uses `r13-0x4A90` as a 0x4000-normalized multiplier for a family of map outputs (`PTR_DAT_0040CDC8`, `PTR_DAT_0040CDD4`, `PTR_DAT_0040CD94`), storing results at `r13-0x4A7C`, `-0x4A7A`, `-0x4A7E`, `-0x4A78`, `-0x4A76`, and `-0x4A80`. This is a candidate temperature-dependent limit path, not yet identified as fuel/torque derate.
- Raw bytes at `0x85B09B..0x85B09F` are `37 32 0A 82 26`; `DAT_0085B09B` is therefore byte `0x37` (55), and `DAT_0085B09D` is word `0x0A82` if accessed as a word. The temperature scaling makes byte 55 equal about -83 C, not an 85 C threshold. This comparison may be a low-temperature boundary; semantics remain unresolved.
- `FUN_0043c93c` @ `0x0043C93C` also reads fuel-temp-related state via `r13-0x40EB` / `-0x40CC`, but this excerpt does not directly read `0x7FBEA3`; it is not yet evidence of a direct derate.

### Conclusion and limits

Direct evidence does not yet prove an 85 C threshold or explain the `0xBD` FMEM choice. The `0x43AB5C` branch proves a fuel-temperature byte participates in a gate which selects a normalized factor used by downstream calibration maps. The raw `0x37` comparison is inconsistent with a high-temperature 85 C threshold under the known DID scaling. Do not label these outputs torque limits until their consumers and map units are traced. Unplugged raw `0x5D` is above `0x37`; it would satisfy that one comparison, but the OR/lookup condition and branch direction prevent concluding it bypasses derate.

### Evidence

- Decompile: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\dec_43AB88.c`, lines 23-79 and 95-160.
- Decompile: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\dec_43CCDC.c`, lines 30-100; same function body also appears in `dec_43CDD8.c`.
- Raw data read from `NNV505100.bin` using base `0x80000`: `0x85B09B` starts `37 32 0A 82 26 2D 39 03 ...`; pointer-table bytes at `0x40CD94`, `0x40CDC8`, and `0x40CDD4` are big-endian pointers into calibration data near `0x85xxxx`.

### Next

Resolve `PTR_DAT_0040CDAC` table and lookup `FUN_00406C80` use at `0x43AB88:180`; identify what input/output `r13-0x4A90` scales and trace downstream consumers. Establish actual units and whether another fuel-temp consumer has a high-temperature threshold before claiming derate. Continue seeking why FMEM chooses `0xBD`.

## 2026-12-20 relay A4 follow-up: direct temperature window

- `FUN_0043c93c` @ `0x43C93C` contains another direct post-FMEM temperature gate. At lines 168-179, it clears status byte `r13-0x40C7` when fuel temp `r13-0x414D` is below calibration byte `r2-0x415B` or above calibration byte `r2-0x415C`, among several other veto conditions.
- With `r2=0x848230`, those operands resolve to `0x8440D5` and `0x8440D4`. Raw image bytes at `0x8440D4..D5` are `AA 5A`, so interpreted bounds are lower `0x5A` and upper `0xAA`. Known DID scaling maps these to about -44 C and +44 C.
- Observed unplugged value raw `0x5D` (-41 C) is inside this window, so it does not fail this temperature-window clause. This supports a plausible bypass of this specific veto, but does not prove overall derate bypass: the status also depends on other conditions at lines 168-179.
- FMEM substitute `0xBD` (66 C) exceeds upper byte `0xAA`, so it fails this window and can clear `r13-0x40C7` when the other branch prerequisites apply. This links FMEM substitution to a temperature-gated control status, not yet to a named torque/rail limit.
- `FUN_0043ab5c` remains a separate path: its entry compares fuel temp against byte `0x85B09B=0x37` and a lookup-derived condition. Do not interpret `0x37` as 85 C; under DID scaling it is about -83 C.

### Evidence and limits

- Decompile: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\dec_43CCDC.c`, lines 168-180.
- Binary: `NNV505100.bin`, base `0x80000`, bytes `0x8440D4..D5 = AA 5A`; `0x867F62 = BD`.
- Calibration bounds are confirmed byte operands and address resolution. Their engineering-unit interpretation uses the established DID scale. Meaning of `r13-0x40C7`, downstream consequence, and complete derate behavior remain unresolved.

### Next

Trace writers and consumers of `r13-0x40C7` (`0x7FBF29`) and resolve `PTR_DAT_0040CDAC` data/units. Keep all claims limited to static evidence.

## 2026-12-20 relay A5 checkpoint: status fanout

- Re-decompiled `FUN_0043C93C` at `0x43C93C`; lines 168-185 confirm `r13-0x40C7` (`0x7FBF29`) is assigned 0 if any veto is true, otherwise 1. One veto is post-FMEM fuel temperature below `r2-0x415B` or above `r2-0x415C`.
- Existing evidence resolves bounds to lower `0x5A` and upper `0xAA`. Raw unplugged `0x5D` passes this clause; FMEM `0xBD` fails it. Other veto clauses remain active, so byte 0 does not establish that temperature alone caused rejection.
- Immediately after this gate, `cVar18` is loaded from `r2-0x3F1C` on rejection; on acceptance it can become 1 only if additional state checks pass (lines 181-193). It is stored to `r13-0x40CC` (`0x7FBF24`) at line 194. The routine also updates selector/index state `r13-0x40EB` (`0x7FBF05`) and map-derived outputs later in the function. This is a gated control/status path, not a named torque or rail derate.
- Attempted Ghidra immediate scan for `r13-0x40C7` displacement encoding `0xBF39`; scan returned no matches. It did not establish absence of readers because compiler access forms may differ.

### Evidence and limits

- Decompile: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\dec_43C93C.c`, lines 168-194, 197-219.
- `FindImmediateRefs.java bf39` output `laneA\refs_40c7.txt` was empty. Treat scan as inconclusive; use instruction-level references or search the relevant function region next.
- No named derate, torque limit, or rail-pressure consequence proven. Continue only fuel-temperature path.

### Next

Resolve exact machine-code accesses to `0x7FBF29` and find consumers of status `0x7FBF24`; trace whether either gates a fuel-temperature-dependent map output. Then resolve `PTR_DAT_0040CDAC` separately only if still on this fuel-temperature path. Avoid labeling a derate without output-unit and consumer evidence.

## 2026-12-20 relay A6 checkpoint: exact status references

- Raw big-endian PowerPC D-form scan (base `0x80000`, r13=`0x7FFFF0`) found all direct r13-relative byte accesses to `0x7FBF29`: `lbz` at `0x43192C`; `stb` at `0x43CDF8` and `0x43CE6C`. The two stores are `FUN_0043C93C` status writes; the load is `FUN_00431564`.
- `FUN_00431564` @ `0x431564` tests `0x7FBF29 != 0` together with `0x7FBF30 != 0` and other flags, then sets `0x7FD023` (`r13-0x2fcd`) and related array bits. This proves a downstream control/status gate, not fuel-temp map output or derate.
- Direct accesses to `0x7FBF24` found: initialization store `0x417458` (`FUN_00417454`); load `0x42C430` (`FUN_0042C2D8`); load `0x43B580` (`FUN_0043B580`); load/store/load sites in `FUN_0043C93C` at `0x43C988`, `0x43CE74`, `0x43D30C`, `0x43D3D4`, `0x43DDF4`.
- Consumers: `FUN_0042C2D8` includes `0x7FBF24 == 0` in the condition that sets `0x7FBAC9` (`r13-0x4527`); `FUN_0043B580` combines it with `0x7FBF41` to form `0x7FBEC9` (`r13-0x4127`) and controls state-array copies. Within `FUN_0043C93C`, it affects index/map calculations and later branches. No calibrated fuel-temp map output or named derate has been established.
- Evidence files: `laneA\scan_refs.py` (raw scan); `laneA\list_full_43C93C.txt`; `laneA\dec_43192C.c`, `dec_417458.c`, `dec_42C430.c`, `dec_43B580.c`, `dec_43C93C.c`. Ghidra data-reference queries found no refs because RAM was not mapped; raw scan result is limited to D-form r13-relative accesses, not indexed or computed-address accesses.
- Next: inspect full relevant paths in `FUN_00431564`, `FUN_0042C2D8`, `FUN_0043B580`, and consumers of outputs from `FUN_0043C93C`; determine if they reach a temperature-dependent calibration output. Preserve static-only scope. No named derate proven.

## 2026-12-20 relay A7 checkpoint: status-to-map consumers

- Confirmed `FUN_0042C2D8` @ `0x42C2D8` consumes `0x7FBF24` as a zero/nonzero prerequisite when setting `0x7FBAC8`/`0x7FBAC9` flags. It then evaluates separate status and calibration conditions; no fuel-temperature value or map output appears in this routine.
- `FUN_0043B580` @ `0x43B580` combines `0x7FBF24` with `0x7FBF41` to form mode byte `0x7FBEC9` (`r13-0x4127`). It selects/copies six-entry state arrays according to that mode. This establishes state propagation, not derate semantics.
- `FUN_0043A3A4` (consumer around `0x43AB30`) reads `0x7FBEC9` and uses it to choose between state/map calculation branches. It writes intermediate values around `r13-0x4A60..-0x4A50`; units and final control effect remain unknown.
- Separate routine `FUN_0043AB5C` @ `0x43AB5C` directly reads post-FMEM fuel temperature and calculates temperature-dependent lookup outputs. The trace still does not prove that the `0x7FBF24` mode selects a torque limit or derate, or that these map outputs reach an actuator.
- Raw r13-relative byte scan found `0x7FBEC9` accesses at `0x403C34`, `0x432A00`, `0x432B3C`, `0x439334`, `0x43954C`, `0x43A5A0`, `0x43A8D0`, `0x43AA14`, `0x43AB30`, `0x43B0BC`, `0x43B1CC`, `0x43B590`, `0x43B684`, `0x43B6B8`. These addresses require type-aware xref confirmation; several callers share function bodies.

### Evidence and limits

- Decompiles: `laneA\dec_42C430.c`, `laneA\dec_43B580.c`, `laneA\dec_43AB30.c`, `laneA\dec_43B0BC.c`; image SHA-256 remains `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- `laneA\scan_roundA7.py` performed raw PowerPC D-form `r13`-relative scan. It does not include indexed/computed addresses and cannot prove absence.
- Current evidence connects temperature gating to control/status state and identifies temperature-dependent maps, but no demonstrated end-to-end derate/torque/rail-pressure effect. Keep functional labels provisional.

### Next

Trace the selected `FUN_0043C93C` output arrays through their consumers and identify units or actuator-facing destination. Only merge the temperature status branch into the separate temperature-dependent lookup path if an explicit dataflow edge exists.



## 2026-12-20 relay A7 checkpoint: consumer paths

- `FUN_00431564` @ `0x431564` loads `0x7FBF29` (D-form `lbz` at `0x43192C`) only as one status gate with `0x7FBF30` and other flags. It then updates `0x7FD023` and related status/array state; no calibrated fuel-temp map output shown in this path (`laneA\dec_43192C.c:26-45`, remainder follows state-machine logic).
- `FUN_0042C2D8` @ `0x42C2D8` uses `0x7FBF24` as one condition to produce `0x7FBAC9` (`r13-0x4527`), after unrelated map/threshold logic; it is a state result, not evidence of fuel-temp-dependent map output (`laneA\dec_42C430.c:34-60`).
- `FUN_0043B580` @ `0x43B580` combines `0x7FBF24` with `0x7FBF41` into mode byte `0x7FBEC9` (`r13-0x4127`), then selects/copies state arrays; no fuel-temp calibration lookup in shown path (`laneA\dec_43B580.c:19-76`).
- Together with A6, these consumers support status/state gating only. `FUN_0043C93C` contains calibrated lookups and map-derived outputs, but static evidence traced here does not establish that outputs represent torque, fueling, or rail-pressure derate. No named derate proven.

### Next

Continue static-only: map selected `FUN_0043C93C` outputs and determine their downstream consumers/units; only connect them to fuel-temperature reaction if dataflow proves it. Do not touch car, network, writes, repo, SKILL.md, or CAN scripts.

## 2026-12-20 relay A8 checkpoint: selected output trace

- Static D-form scan in `laneA\scan_a8_outputs.py` mapped selected `FUN_0043C93C` stores/reads. Candidate `r13-0x40B2` = `0x7FBF3E` is written at `0x43DFC4`; same function `FUN_0043DEF8` computes it at `0x43DF94-0x43DFC4` using post-FMEM fuel temp `0x7FBEA3` at `0x43DF94`, plus intermediate `r13-0x40B3` and calibration/lookups. Direct reader also exists at `0x43E008`. Static dependency is proven; output units and effect are not.
- Other selected outputs are mostly internal state/map values: `r13-0x49C4` (`0x7FB62C`) assigned from six indexed calibration-table pairs (`0x43CF8C-0x43D204`) and compared at `0x43D764/0x43D868`; `r13-0x498C` (`0x7FB664`) assigned at `0x43D220`, compared at `0x43D74C`; `r13-0x497E` (`0x7FB672`) is updated through the state machine and used in arithmetic/history arrays. These are 16-bit values; units/semantic names remain unproven.
- Evidence: `laneA\scan_a8_outputs.py` raw BE D-form scan; `laneA\dec_43DFE0.c:17-40`; `laneA\list_full_43C93C.txt:373-378, 400-570, 866-895, 1290-1348, 1408-1420`. Scan only detects direct r13-relative D-form accesses; indexed/computed accesses can be missed.
- No downstream use of these outputs has yet established torque, fuel quantity, rail-pressure limit, or named derate. Next: inspect `0x43E008` reader and trace `0x7FBF3E` through consumers, resolving scaling/map output units only from code/data evidence. Preserve offline-only scope.

## 2026-12-20 relay A9 checkpoint: 0x7FBF3E consumer boundary

- Confirmed raw PPC D-form references to `0x7FBF3E` from `scan_a8_outputs.py`: only `stb` at `0x43DFC4` and `lbz` at `0x43E008`. Thus this byte has one direct write and one direct read in the scanned image; indexed/computed-address aliases remain outside scan coverage.
- `FUN_0043DEF8` computes byte `r13-0x40B2` (`0x7FBF3E`) at `0x43DF94-0x43DFC4`. Its conditional calculation uses post-FMEM byte `0x7FBEA3`, passes it with intermediate byte `0x7FBF3D` to `FUN_00407B7C`, then `FUN_00408AE0`; alternate branch copies calibration byte `0x867F64`. This is a proven input dependency, not a direct copy of temperature.
- Reader `0x43E008` is `lbz` (primary opcode 34), so consumer reads the output as unsigned byte. Current listing excerpt does not include its consuming arithmetic/store; cannot assign units, semantic name, or control effect yet.
- No evidence here connects output to torque, fuel quantity, rail pressure, or a named derate. Established DID temperature scaling applies to `0x7FBEA3`, not automatically to `0x7FBF3E`.

### Next

Inspect instructions around `0x43E008` and downstream uses of its loaded value; identify calibration conversion and final destinations. Keep offline/static-only; do not infer output units from input temperature scaling.

## 2026-12-20 relay A10 checkpoint: converted byte and output pair

- Decoded raw PPC instructions from `0x43DFE8..0x43E11C` in the supplied image. At `0x43E008`, `lbz r11,-0x40B2(r13)` loads unsigned `0x7FBF3E`; code subtracts `0x32`, sign-extends, and calls `FUN_00407DC8` with the 16-bit calibration value at `0x867EA2`.
- The other operand is the fuel-temperature byte at `0x7FBEA3`, also offset by `0x32`, passed to `FUN_00407DC8` with `0xFFFF - *(u16*)0x867EA2`. The returned values are added, `0x32` is restored, and `FUN_00408CAC` converts/clamps the result into byte `0x7FBF3D` (`0x43E028..0x43E038`). This is explicit byte-domain arithmetic, but engineering units are not established.
- Later in the same routine, calibration lookup and `FUN_00408024(..., 0x11)` feed divisions by `0x9C4` or `0x2710`; `FUN_00408B10` results are stored as halfwords at `0x7FA8A4` and `0x7FA8A6` (`r13-0x574C/-0x574A`, `0x43E0BC..0x43E108`). These are final stores in this routine, not proven system-level destinations. No unit can be assigned from these constants alone.
- Evidence: `NNV505100.bin` (base `0x80000`) decoded with PPC BE instruction mode; temporary `laneA\decode_e000.py`. The provided `list_full_43C93C.txt` ends at `0x43DFE4`, so it does not contain this reader's body. Decompile `laneA\dec_43DFE0.c:30-60` corroborates the output chain but not instruction-level addresses.
- No downstream consumer, torque/fuel/rail effect, or named derate is established. Continue by finding readers of `0x7FA8A4`, `0x7FA8A6`, and `0x7FBF3D`, then trace only proven dataflow.

## 2026-12-20 relay A11 checkpoint: downstream readers

- Raw PPC BE D-form scan (image base `0x80000`, `r13=0x7FFFF0`) found halfword loads of `0x7FA8A4` at `0x417588`, `0x41762C`, `0x4176C8`, and `0x7FA8A6` at `0x417534`, `0x417644`, `0x4177A0`. All are inside the calculation routine beginning near `0x4174xx`; no other direct D-form references found.
- Those loaded halfwords feed multiplies/divisions, calibration-index arithmetic, and later state/map calculations in the same routine. Constants `0x17D`, `0x131`, `0x9C4`, `0x2710`, and `0x20000` alone do not establish physical units. No actuator-facing or named torque/fuel/rail destination proved.
- Direct D-form accesses to `0x7FBF3D` are `stb` at `0x43DF80` and `lbz` at `0x43DF98` within `FUN_0043DEF8`. The loaded byte then enters `FUN_00407B7C` at `0x43DF98..0x43DFA0`; downstream meaning and units remain unknown. No other direct D-form access found.
- Evidence: `laneA\scan_a11.py` (raw reference scan), `laneA\decode_a11.py` (instruction windows), `NNV505100.bin` PPC BE. Scan detects direct r13-relative D-form accesses only; indexed/computed aliases are not excluded. No units assigned from the fuel-temperature input scale.
- Conclusion: downstream readers identified, but no defensible engineering units or named derate established. Continue mapping the `0x4174xx` routine's final outputs and the `FUN_00407B7C` result only where explicit dataflow exists. Offline-only.

## 2026-12-20 relay A12 checkpoint: computation boundary

- Re-decompiled `FUN_004174D4` (`laneA\\dec_4174D4_a12.c`). It reads `0x7FA8A4/A6` (r13-0x574c/-0x574a) as unsigned halfwords in scaled arithmetic, map/index calculations, then returns a signed 16-bit `iVar15`. Internal lookups use `PTR_DAT_0040ACB8`, `PTR_DAT_0040ACB0`, and `PTR_DAT_0040ACA4/ACCC/ACC0/ACD8/ACE4`; calibration words include `0x857B78..0x857B86`. Function return itself is not yet traced to a caller/store, so no physical unit or actuator destination is proven.
- `FUN_0043DEF8` decompile (`laneA\\dec_43DEF8_a12.c`) confirms writers of those operands: `0x7FA8A4` receives `FUN_00408B10(uVar1 / 0x9C4)` in one branch or `/10000` in alternate branch; `0x7FA8A6` receives `FUN_00408B10(uVar2 / uVar1)`. Inputs are calibration/lookups, with `0x7FBF3D` and fuel-temperature-derived `0x7FBF3E` feeding `0x7FBF3D`-adjacent path. This gives computational origin, not engineering units.
- `0x7FBF3D` is only directly read in this function (A11 machine scan) and is passed with post-FMEM temp to `FUN_00407B7C`; result flows through `FUN_00408AE0` into `0x7FBF3E`. No external consumer or unit found.
- Evidence: `laneA\\dec_4174D4_a12.c`, `laneA\\dec_43DEF8_a12.c`; raw decode `laneA\\window_a12.py`; image SHA-256 unchanged. Negative result from initial call scan is inconclusive because scan did not resolve call targets reliably.

### Next

Resolve xrefs/callers of `FUN_004174D4` using Ghidra call references or correct PPC relative-branch decoding; trace returned signed halfword to final destination. Separately inspect `FUN_00407B7C` implementation and explicit consumers of `0x7FBF3E`. Stay offline/static-only. Do not infer units or derate.

## 2026-12-20 relay A13 checkpoint: caller and helper boundary

- Ghidra `getReferencesTo(0x4174D4)` resolves code references inside `FUN_00435B9C` @ `0x435B9C` (reference `0x4362BC`). Its decompile calls `FUN_004174D4` repeatedly; returned signed halfwords are combined, then stored at `r13-0x4C2A + 2*param_1` (`0x7FB3C6 + 2*param_1`) and `r13-0x4C1E + 2*param_1` (`0x7FB3D2 + 2*param_1`). Other return values are passed through `FUN_004077F8` and `FUN_00408CF8` before the latter store. This establishes array destinations, not their semantic names or units.
- `FUN_00407B7C` @ `0x407B7C` is exactly a saturating positive difference: `max(0, (uint16)param_1 - (uint16)param_2)`, capped at `0xFFFF`. In `FUN_0043DEF8`, its arguments are post-FMEM temperature byte `0x7FBEA3` and intermediate byte `0x7FBF3D`, each offset by `0x32`; therefore its return is a nonnegative byte-domain difference (saturates at `0xFFFF`, though byte operands cap actual difference at 255). It is consumed by `FUN_00408AE0`, then stored as byte `0x7FBF3E`.
- Evidence: `laneA\callers_4174D4_a13.txt` (Ghidra xref + caller decompile); `laneA\dec_407B7C_a13.c`; existing `dec_4174D4_a12.c` and `dec_43DEF8_a12.c`. Image SHA unchanged. No physical units, named derate, or actuator destination proven.

### Next

Trace consumers of `0x7FB3C6 + 2*param_1` and `0x7FB3D2 + 2*param_1` only if they expose explicit destinations or units. Keep offline/static-only and avoid Lane B rail-pressure work.

## 2026-12-20 relay A14 checkpoint: caller context

- Confirmed `FUN_00435B9C` has a Ghidra caller reference from `FUN_0043AB5C` at `0x43B34C`. The caller invokes it with byte indices from `r13-0x4164` or `r13-0x3FDA`; this establishes execution in the previously traced fuel-temperature-dependent routine, but does not name the indexed arrays or assign units.
- Caller decompile: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\callers_435B9C_a14.txt`. Its pre-existing temperature gate and map-factor path remain as documented in A4; no explicit dataflow from either new array output to those map stores is shown.
- `FindDataRefs.java` against `0x7FB3C6` returned no refs because Ghidra RAM is unmapped; this negative result is inconclusive for computed/indexed accesses. No new unit, actuator destination, or derate claim.

### Next

Use raw PPC/Ghidra instruction references to follow indexed array bases `r13-0x4C2A` and `r13-0x4C1E` beyond `FUN_00435B9C`; identify concrete consumers and any named destination. Preserve offline-only scope and uncertainty.

## 2026-12-20 relay A15 checkpoint: indexed store semantics bounded

- Re-read caller evidence in `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\callers_435B9C_a14.txt`. `FUN_0043AB5C` invokes `FUN_00435B9C` at `0x43B34C` and `0x43B3B0` with index bytes from `r13-0x4164` or `r13-0x3FDA`; both call sites are in the same caller.
- The two indexed halfword destinations resolve from `r13=0x7FFFF0` to bases `0x7FB3C6` and `0x7FB3D2`, each addressed as base + `2*param_1`. These are separate arrays with 16-bit elements. No symbol/name, unit, or consumer is proven by caller context alone.
- The caller also has unrelated temperature-dependent calculations and map stores; proximity does not establish dataflow from either array to those stores. Keep separate until an explicit read/use edge is found.
- Evidence: `laneA\callers_435B9C_a14.txt`; shared image/hash/base and PPC details in `relay\CONTEXT.md`. Prior Ghidra RAM-reference miss remains inconclusive for indexed/computed accesses.

### Next

Find indexed reads/writes of both bases in PPC code, including address-register construction and X-form accesses; determine whether any consumer maps values to an explicit destination. Do not assign names/units or claim derate without direct evidence. Offline-only.

## 2026-12-20 relay A16 checkpoint: indexed caller body

- Re-decompiled `FUN_00435B9C` at `0x435B9C` from the lane A Ghidra project. It confirms two signed halfword outputs stored at `0x7FB3C6 + 2*param_1` (`0x43B?` within function; decompile line 222) and `0x7FB3D2 + 2*param_1` (line 287). These are derived from repeated `FUN_004174D4` calls, bounded arithmetic, and calibration/state inputs. No units or semantic names follow from this calculation alone.
- Same routine has further index-dependent state/output arrays, including byte gate at `r13-0x2EB6+param_1`, halfwords at `r13-0x4C42+2*param_1`, `r13-0x4C36+2*param_1`, `r13-0x4C12+2*param_1`, and several more. These are distinct addresses; do not conflate with the two A15 arrays.
- This decompile confirms stores, not external consumers. A Ghidra RAM data-reference miss remains inconclusive. Need enumerate raw PPC indexed loads/stores and address construction across image, then resolve any candidate consumer's function/output.
- Evidence: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\dec_435B9C_a15.c` lines 215-223, 271-288; caller xref file `laneA\callers_435B9C_a14.txt` lines 241-260, 506-525; image details in `relay\CONTEXT.md`.
- No explicit map-to-actuator or named derate link proven. No units assigned. Offline-only.

### Next

Scan PPC BE for indexed accesses to address expressions rooted at r13-0x4C2A and r13-0x4C1E (and register-based aliases), across all code. Separate writes from reads; follow candidate readers to data destinations. Append only new evidence. If chain conclusion reached, write `relay\stop_A.txt`; otherwise append checkpoint, write <5500-byte successor prompt, launch/verify it, maintain heartbeat and confirm lane B watchdog.

## 2026-12-20 relay A16 follow-up: exact base constructions

- Scanned PPC BE words across the image for `addi rD,r13,disp` with displacements `-0x4C2A` / `-0x4C1E`, then inspected indexed memory instructions in those exact address-register constructions.
- `0x436314: addi r12,r13,-0x4C2A` constructs `0x7FB3C6`; `0x43631C: sthx r14,r12,r11` is an indexed halfword store. The register index was prepared earlier in this function; this access is consistent with a write to the first A15 array, not a read.
- `0x4365E0: addi r12,r13,-0x4C1E` constructs `0x7FB3D2`; `0x4365E8: sthx r25,r12,r11` is an indexed halfword store, consistent with a write to the second A15 array.
- This exact-displacement scan found no other base constructions in the image. It does not exclude aliases constructed by other instruction sequences, pointers, copied base registers, or different displacement-plus-index forms. No consumer/read or downstream destination was established.
- Evidence: `laneA\focus_a16.py`, raw BE image decode; output at `0x436314..0x436328` and `0x4365E0..0x4365F4`. Array identities and index sources remain bounded by A15 caller evidence. No units, names, or derate claims.

### Next

Resolve register/dataflow aliases around array bases beyond exact `addi r13,disp` forms. Use instruction windows and function boundaries to test whether any `lhzx/lhax` consumer reads either array, then trace outputs only on explicit edges. Stay Lane A and offline-only; append only new evidence. Follow relay protocol.

## 2026-12-20 relay A17 checkpoint: indexed-halfword instruction inventory

- Added `laneA\scan_a17.py` and `laneA\indexed_halfword_a17.txt`: raw PPC BE sweep over image for op31 indexed halfword forms (`lhzx` XO 279, `lhax` XO 343, `sthx` XO 407).
- Decoded array construction windows with Capstone in `laneA\decode_a17.py`. At `0x436314`, r12 becomes r13-0x4C2A, r11 becomes 2*r31, and `sthx` at `0x43631C` stores r14. At `0x4365E0`, r12 becomes r13-0x4C1E, r11 becomes 2*r31, and `sthx` at `0x4365E8` stores r25. Following instructions use the just-computed value/registers, not a load from either array.
- Whole-image indexed-halfword inventory contains many unrelated X-form operations, including nearby `0x436xxx` stores. No `lhzx`/`lhax` was tied to either target base by the exact constructions or nearby instruction windows. This is not proof of no aliases: inventory does not perform interprocedural register/pointer dataflow, and an alias may be copied, loaded, or formed by another sequence.
- Evidence narrows A16: confirmed two indexed writes; no direct indexed read observed at those sites. Array consumers, units, names, and downstream effects remain unresolved. No derate claim.

### Next

Perform bounded register/pointer dataflow for target bases across PPC code: constructor aliases/copies and candidate `lhzx`/`lhax` RA registers; inspect only candidates where the address base can be explicitly derived from 0x7FB3C6 or 0x7FB3D2. Trace loaded values only through explicit dataflow. Keep Lane A, offline-only, no repo/SKILL/CAN edits. If unresolved, append nonduplicate checkpoint and relay successor per `relay\CONTEXT.md`.

## 2026-12-20 relay A18 checkpoint: local alias sweep

- Added `laneA\alias_a18.py`: linear PPC BE decode with bounded symbolic tracking for direct `addi` constructions and `mr` copies of target bases, cleared at branch instructions. It checks `lhzx`/`lhax`/`sthx` RA operands against exact bases `0x7FB3C6` and `0x7FB3D2`.
- Sweep emitted no candidate indexed halfword access. This only excludes aliases visible to this intentionally limited straight-line tracker; it does not cover control-flow merges, pointer loads, stack spills, alternate arithmetic constructors, or interprocedural propagation.
- A17's two direct indexed writes remain the only proven accesses: `sthx` at `0x43631C` and `0x4365E8`. No read/consumer, units, named derate, or downstream actuator effect established.
- Offline-only; source image and SHA remain those in `relay\CONTEXT.md`.

### Next

Improve conservative dataflow around candidate functions and track address values across basic-block branches/copies or memory spills. Seek explicit `lhzx`/`lhax` reads of the two indexed arrays; do not promote inventory proximity to alias proof. Preserve Lane A/offline-only boundaries and relay protocol.

## 2026-12-20 relay A19 checkpoint: alias sweep revalidation

- Re-ran `laneA\alias_a18.py` against the shared image at base `0x80000`; it completed with no output. Thus its bounded straight-line `addi`/`mr` tracker still finds no indexed halfword access whose tracked RA equals `0x7FB3C6` or `0x7FB3D2`.
- This is validation of the A18 result only, not broader alias coverage. It does not analyze pointer loads, stack spills/reloads, control-flow merges, alternate arithmetic constructors, or interprocedural aliases. No new read/consumer evidence.
- Proven accesses remain only `sthx` at `0x43631C` and `0x4365E8`. No named derate or downstream effect established. Offline-only.

### Next

Broaden bounded intraprocedural dataflow for target array bases, starting with function containing `0x43631C`/`0x4365E8` and plausible address-register constructors/stack spill-reload patterns. Require explicit provenance before labeling any candidate read. Preserve uncertainty and relay protocol.

## 2026-12-20 relay A20 checkpoint: writer-function dataflow window

- Disassembled PPC BE instructions in `FUN_00435B9C` around both indexed stores (`0x436200..0x436754`) from the shared image. At `0x436314..0x43631C`, code constructs base `r13-0x4C2A`, doubles `r31`, then performs `sthx r14`; at `0x4365E0..0x4365E8`, it constructs `r13-0x4C1E`, doubles `r31`, then performs `sthx r25`.
- Follow-on instructions consume the stored source values (`r14`/`r25`) and calibration/state values; no load from either base follows either store in this decoded window. The function window contains other indexed halfword stores, but no evidenced construction of either target base for a read.
- This bounds only local direct dataflow in the writer function. It does not resolve cross-function aliases, pointer loads, spill/reload aliases outside the local trace, or alternate base constructions elsewhere. Proven accesses remain writes only at `0x43631C` and `0x4365E8`; no consumer, units, named derate, or actuator effect proven.
- Evidence: `laneA\\a20_window.py` disassembles image bytes at base `0x80000`; window output covers `0x436200..0x436754`. Static/offline-only.

### Next

Broaden conservative candidate search for stack spill/reload and alternate address constructors around references to `r31`-indexed halfword accesses; require explicit register provenance before calling any candidate a read. Preserve uncertainty and relay protocol.
