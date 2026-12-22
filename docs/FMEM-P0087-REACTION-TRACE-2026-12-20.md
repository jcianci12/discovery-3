# PCM rail-pressure monitor and reaction trace (2026-12-20)

## Lane B checkpoint

Offline static analysis only. Target image: `NNV505100.bin`, PowerPC big-endian, load base `0x00080000`. No vehicle, network, or write operation used.

### Verified output-selection chain

- `FUN_00461ec0` is a periodic orchestration function. It calls `FUN_00457648`, `FUN_00457d24`, and `FUN_00458fa8` in sequence, then calls `FUN_0045710c`. This establishes a useful candidate cluster, not semantic identification of each task.
- `FUN_0045710c` writes request variables at RAM `0x7FB238` and `0x7FB23A` from selection logic and conditions. These are the known PCV/VCV output request inputs.
- It selects override values from `0x7F8A46` and `0x7F8A42` when flags `0x7F8A48` and `0x7F8A44` are set, then transfers selected values to the PCV/VCV duty state and PWM channels.
- Direct destination mapping is already confirmed: PCV duty RAM `0x7FA454` -> PWM channel 5; VCV duty RAM `0x7FA452` -> PWM channel 7. The final path scales each selected 16-bit value (`>>3`, then `<<2`) before `FUN_00426c9c`.
- Raw PPC instruction scan confirms writes to `0x7FB238` at `0x4574E8`, `0x457508`, and `0x457538`; writes to `0x7FB23A` at `0x457520`; override reads at `0x457530` and `0x45754C`. This confirms `FUN_0045710c` contains both request construction and final selection.

### New candidate state-machine evidence

- Decompiled `FUN_00457648` at `0x457648`, called by `FUN_00461ec0` before the output stage. It reads calibration tables through `PTR_DAT_0040d42c` and `PTR_DAT_0040d434`, plus RAM values at `r13-0x5fd0`, `r13-0x5aea`, `r13-0x5646`, `r13-0x415e`, and `r13-0x414d`.
- The function combines comparisons into Boolean states at RAM `r13-0x2f37`, `-0x2f2e`, `-0x2f35`, `-0x42c5`, and `-0x2f34`. It updates counters at `r13-0x4dac`, `-0x4da6`, `-0x4db0`, `-0x4dae`, `-0x4daa`, and `-0x4da8`, and a phase/state byte at `r13-0x2f38` with values 0, 1, 2, 4, and 8.
- State transitions depend on calibration operands and flags, including `r2-0x438e`, `r2-0x43c4`, `r2-0x41c2`, `r2-0x41c4`, `r2-0x41da`, `r2-0x3ed2`, `r2-0x3ed3`, and `r2-0x3e94`. The countdown/increment behavior is proven in decompile. Its relation to rail-pressure DTCs is **not proven**.
- One gate compares `r13-0x414d` with calibration byte `r2-0x4157`. Since `r13-0x414d` is known post-FMEM fuel temperature, this function has a temperature-dependent condition. It does not establish an 85 C threshold, P0087/P2290 identity, or a fuel/torque reaction.
- Evidence file: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneB\dec_457648.c`, especially lines 18-80 and 81-152 for state inputs/counter calculations; lines 154-263 for state transitions.
- `FUN_00461ec0` decompile: `...\laneB\dec_controller.c`. `FUN_0045710c` decompile: `...\laneB\dec_writer.c`.

### Limits and next question

No direct rail-pressure actual/setpoint RAM address, pressure scaling, P0087/P2290 monitor threshold, debounce time, DTC-enable flag, or confirmed torque/fuel intervention has been found in this round. Do not label the `FUN_00457648` state machine as a rail-pressure monitor without tracing its inputs and DTC/reporting outputs.

Next: inspect callers/consumers of `r13-0x2f31`, `r13-0x2f32`, `r13-0x2f38`, `r13-0x42c5`, and outputs from `FUN_00457648`; resolve both lookup-table pointers and calibrations. In parallel, trace upstream writes to candidate sensor/setpoint RAM through `FUN_00457d24` and `FUN_00458fa8`. Tie any monitor to a DTC storage/report routine before assigning P0087/P2290 meaning.

## 2026-12-20 Lane B round 5: candidate-control cluster review

- Reviewed the saved decompiles for `FUN_00458fa8` (`dec_458fa8.c`) and `FUN_00456c4c` (`dec_456c4c.c`). Neither function contains an explicit P0087/P2290 identity or diagnostic-code literal. Their semantic roles remain unassigned.
- `FUN_00458fa8` reads post-FMEM fuel temperature at `r13-0x414d` in its lookup path, and uses `r13-0x5b46` as another lookup input. It writes many intermediate values, including `r13-0x5b68`, `r13-0x4d4c`, `r13-0x4d4a`, and state bytes `r13-0x42b5`/`r13-0x42b6`. This is evidence of a calibration-heavy state/control calculation, not enough to identify rail pressure or a fault reaction.
- `FUN_00456c4c` gates state logic on `r13-0x5646`, `r13-0x43e5`, `r13-0x4130`, and related flags. It updates boolean/state bytes around `r13-0x43e5..0x43ec`, `r13-0x2f46..0x2f4c`, plus counters `r13-0x4dda` and `r13-0x4ddc`. No established path ties these values to pressure or DTC storage.
- `FUN_00457648` and `FUN_00457d24` share calibration inputs and several state/RAM inputs with adjacent functions. This makes the `FUN_00461ec0` call cluster a plausible coordinated control subsystem, but proximity/call order alone does not establish a rail-pressure-monitor chain.
- No new pressure scaling, actual/setpoint variable, P0087/P2290 threshold/debounce, DTC index, or confirmed torque/fuel intervention is proven in this pass. Keep all nearby state machines semantically unlabelled until a writer/reader chain and diagnostic-report endpoint agree.
- Evidence paths: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneB\dec_458fa8.c`, `dec_456c4c.c`, `dec_457648.c`, `dec_457d24.c`. Static source image hash remains `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- Next concrete question: identify sensor-derived pressure RAM through descriptor/DID rows or raw writers, then trace that value into a function that reaches the PCM diagnostic storage/report API. Separately scan writers of `0x7FB238`/`0x7FB23A` and confirm whether any upstream value derives from that pressure RAM.

## 2026-12-20 Lane B round 7: request writer boundary

- Re-read `dec_457340.c` (decompile target `0x00457340`, function `FUN_0045710c`) and ran the existing raw PPC reference scan against `NNV505100.bin`. Image SHA-256 remains `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- The scan finds writes to request RAM `0x7FB238` at `0x004574E8`, `0x00457508`, and `0x00457538`; it finds a write to `0x7FB23A` at `0x00457520`. Reads of override values `0x7F8A46` and `0x7F8A42` occur at `0x00457530` and `0x0045754C`. This matches the decompile’s selection/override flow.
- In the decompile, both request values are selected from state/calibration branches, then stored to PCV/VCV output state (`r13-0x5B9C` / `r13-0x5B9E`) and sent to PWM channels 5 and 7. No variable in this function is proven to represent measured rail pressure or desired rail pressure.
- Scan caveat: raw instruction matching is not a complete cross-reference analysis; it only confirms matching indexed loads/stores in the scanned image. No upstream pressure source or diagnostic-report endpoint was established.
- No P0087/P2290 identity, pressure scaling, monitor threshold, debounce, confirmed fault reaction, torque/fuel intervention, or engine-stop path was found. Do not assign the request values pressure units or interpret the overrides as fault handling.
- Next: trace producers of source operands used by `FUN_0045710c` (notably `r13-0x5B7E`, `r13-0x5B6A`, and `r13-0x416D`) and connect any pressure-derived value to the DTC storage/report API. Keep the current semantic labels provisional.

## 2026-12-20 Lane B round 8: upstream request operands

- Scope remained offline and read-only. Source image `NNV505100.bin` SHA-256 remains `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- `r13` is `0x007FFFF0`; therefore `r13-0x5B7E` = RAM `0x007FA472`, `r13-0x5B6A` = `0x007FA486`, and `r13-0x416D` = `0x007FBE83`.
- In `FUN_00457d24` (`laneB\dec_457d24.c`, lines 711-733), code reads `r13-0x5B7C`, `r13-0x5B80`, and `r13-0x3FBB`, applies `FUN_00407988` and a calibration lookup through `PTR_DAT_0040D468`, then clamps/assigns a 16-bit result to `r13-0x5B7E`. This proves an upstream calculated value, but not its physical meaning or units.
- In `FUN_00458fa8` (`laneB\dec_458fa8.c`, lines 463-485), code combines intermediate values with calibration at `r2-0x432E` and a temperature-indexed lookup (`PTR_DAT_0040D4FC`, input `r13-0x414D` or `r13-0x413E`) before writing `r13-0x5B6A`. It then compares the result with the calibration value and sets a state byte at `r13-0x42B4`. This confirms temperature-dependent calculation, not a pressure or fault interpretation.
- Raw PPC scan confirmed writers to `0x7FA472` at `0x00458EFC`, `0x00458F14`, and `0x00458F24`; writers to `0x7FA486` at `0x00459BE4` and `0x00459BE8`. Scan is an indexed-displacement match, not a full semantic xref.
- The `0x7FBE83` byte has many raw matches across the image, so this scan does not isolate its producer. The source remains unidentified.
- No source operand in this pass was tied to measured rail pressure, target pressure, P0087/P2290 diagnostic storage, or a confirmed reaction. Request-path semantics remain unresolved.
- Evidence artifacts: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneB\dec_457d24.c`, `dec_458fa8.c`, and raw scan output from `scan_inputs.py` plus the round-8 operand scan.
- Next: resolve descriptor `PTR_DAT_0040D468` and table `PTR_DAT_0040D4FC`; identify the producer of `0x7FBE83` from complete Ghidra references; continue to seek pressure source and DTC-report data-flow edges.

## 2026-12-21 Lane B round 9: PCV/VCV requests and pressure-error candidate

- Offline/read-only; image SHA-256 unchanged:
  `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- Final outputs remain confirmed: PCV `0x7FA454` to PWM channel 5;
  VCV `0x7FA452` to PWM channel 7. `FUN_0045710C` (`0x45710C`) selects
  request inputs and applies override flags before PWM scaling.
- In this image, selector bytes at calibration addresses `0x8441C6` and
  `0x843F0A` equal 1. Normal branch therefore selects calibration words
  `0x028F` (655) and `0x0000`, rather than the temperature-dependent
  intermediates `0x7FA472` and `0x7FA486`. Further state, rate, and override
  logic transforms these intermediate values; they are not the final duty
  percentages. Existing exact details are in `FUELTEMP-DERATE-OUTPUT`.
- New pressure-error lead: `FUN_00457648` writes
  `0x7FA46C = sat_sub(0x7FA4AA, 0x7FA4AE)`, where
  `FUN_00407A70(a,b)` is signed saturating subtraction. `0x7FA46C` feeds
  P0087 monitor `FUN_0044E630`.
- Dataflow now strongly indicates a requested-versus-measured pressure pair:
  `0x7FA4AA` is produced by `FUN_0045A3A4` in the periodic torque/fuel-demand
  path and is built from speed/torque-indexed calibration and state terms.
  `0x7FA4AE` is produced in the recurring sensor-acquisition sequence:
  `FUN_00091958` calls `FUN_0008E4B8`, which samples QADC channel index
  `0x17` via `FUN_0041C6AC`, then converts through the calibration array at
  `0x842002` using `FUN_004064D0`, and stores the result at `0x7FA4AE`.
  Together, these facts make `0x7FA4AA` a strong requested-pressure candidate
  and `0x7FA4AE` a strong measured-pressure candidate. Exact signal identity,
  channel name, units, conversion direction, and table axes remain unverified.
- Calibration words at `0x842002` include an increasing pressure-like series
  from `16` through `17600`. That range aligns with Mode 01 PID `0x23`
  (`0.1 bar/bit`, up to 1760 bar), and overlaps the known 248-bar idle value
  (`2480` counts). This is strong scale evidence for `0x7FA4AE` as actual rail
  pressure in PID-0x23-like units; the calibration's exact interpolation/index
  structure still needs validation.
- The subtraction direction is now explicit in `FUN_00457648`:
  `0x7FA4AA` (`r13-0x5B46`) minus `0x7FA4AE` (`r13-0x5B42`) is stored as
  `0x7FA46C` (`r13-0x5B84`). A parallel value at `r13-0x5B82` is
  `r13-0x5B48 - r13-0x5B42`. This confirms `0x7FA46C` is target-minus-sensor,
  not merely an unspecified error candidate.
- `FUN_0044E630` consumes `0x7FA46C` as `r13-0x5B84`. It forms magnitude and
  normalized values, then applies RPM/load/temperature and state gates,
  counters, and debounce/state transitions before publishing monitor status.
  The initial magnitude gate compares against calibration `r2-0x4762`
  (`0x843ACE`, value `0x0036`); further gating includes `r2-0x41D8`
  (`0x844058`, value `0x0064`) and other calibrations. These raw values are
  not yet identified as physical units or time durations. Thus static dataflow
  confirms the pressure shortfall signal and diagnostic qualification path,
  but does not yet justify a simple one-threshold P0087 rule.
- SDD DID inventory has no confirmed desired-rail-pressure DID for this
  PCM. Global/unqualified snapshot candidate DID `0x03DC` (“Fuel rail pressure
  - Desired”) is not confirmed for L319 MY05; it was not in the applicable
  diesel MDX DID list. This does not rule out an internal, non-exposed RAM
  setpoint.
- New evidence: `laneB\rail_41c6ac.c`, `rail_8e4b8.c`,
  `rail_8e500.c`, `rail_4064d0.c`, `rail_91958.c`,
  `rail_45a758.c`, `rail_45a7d8.c`,
  `rail_44e630.c`, and `refs_press2.py`.
- Next: decode the `0x7FA4AA` source-map axes and `0x842002` conversion
  structure; compare target and sensor values against a future simultaneous
  PID `0x23` capture. Decode monitor calibration units and connect state
  transitions to DTC reporting.

## 2026-12-21 Lane A runner A22: rail target path, writer-scan correction, scales

Offline/read-only. Image SHA-256 unchanged (`7f1d6400...e42a2b1d`). Evidence: `laneB\rail_target_map_A22.txt` plus `laneB\a22_*.py` and `laneB\a22_dec_472240.c`.

- Corrected writer scan: previous `writers_railreq.py` treated PPC opcode `0x28` as `sth`, but `0x28` is `lhz` (load); `sth` is `0x2c`. Re-scan with true store opcodes shows `0x7FA4AA` has only init writes (`0x8E480`, `0x8E49C` in `FUN_0008E144`) and runtime writes inside `FUN_0045A3A4` (`0x45A778..0x45A7AC`). `0x7FA4A8` has only init plus `0x45A5C0`/`0x45A7B0` in the same function. The earlier "other writers exist" list was a decode false positive.
- `FUN_0045A3A4` chain (decompile `rail_45a7d8.c`): candidate selected from `0x7FA4A4` (from `FUN_0045A114`) by default, `0x7FA4A6` (from `FUN_0045A2C0`) if flag `0x7FBBEE` set, or `0x7FA6D8` if flag `0x7FBE3A` set; if flag `0x7FBD3E` set, target/prefilter forced to `0x7FA49E` (`FUN_00459CF4`). Optional floor `0x7FA49C`; flags `0x7FBD8D/8B/8E` clamp to calibration `0x85AE7C/7E/80=0x238E`..`0x85AE76/78/7A=0xEAAB` (9102..60075); `DAT_0085B1FD=1` enables a computed min limit (tables `PTR_DAT_0040D5B0/D5DC/D5D0`). Result is written to `0x7FA4A8`, then slewed to `0x7FA4AA` via `FUN_00408D48`/`FUN_00408D78` (up/down rate; `DAT_0085ADCC=0x2E`, bases `PTR_DAT_0040D598/D5A0`), with bypass when `0x7FBBEE` set or `DAT_0085B1FE` clear (it is 1). `0x7FA4AC` = signed `(0x7FA4AA - previous)/8`; previous stored at `0x7FB2DC`.
- Sensor conversion correction: `FUN_0008E4B8` raw instructions (`0x8E4E4..0x8E500`) use axis descriptor `r2-0x6D8A = 0x8414A6` (count=2, keys 6554/58930) and value table `r2-0x522E = 0x843002` (0x0000, 0xFFFF), so `0x7FA4AE`/`0x7FA4B2` are a normalized 0..65535 QADC channel-0x17 value, not directly 0.1 bar/bit counts. `R2=0x848230` verified from startup `0x416D98/0x416D9C`.
- The table at `0x842002` is not the sensor conversion: `0x842004` (count 16) + `0x842006..0x842024` (320..11520) and `0x842026` block (0..17600) are axis blocks in 2D map descriptors (`0x40DDBC`, `0x40DDC8`, `0x40DDD4`, `0x40DDF8`); they are consumed by `FUN_004721A8` (`a22_dec_472240.c`), not `FUN_0008E4B8`. The prior PID-0x23 scale inference from this table is therefore unsupported and must not be used.
- Next: trace `0x7FA4A4`/`0x7FA4A6` map inputs and the `0x7FA6D8` producer; find where the normalized `0x7FA4AE`/`0x7FA4AA` values are scaled to physical pressure (or confirm they are fractions of full scale). Live validation if static proof stalls: simultaneous Mode 01 PID 0x23, PID 0x0C and a proxy capture of `0x7FA4AA` across idle/load/fault to fit scale and sign of `0x7FA46C`.

## 2026-12-21 Lane B5: P0087 qualification to DTC queue and OBD report

- Offline/read-only; image SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`. Full evidence: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneB\B5_P0087_EVENT_TO_REPORT_TRACE.md` plus `b5_*.c` decompiles and `b5_scan_refs.py`.
- Pressure error `0x7FA46C` -> `FUN_0044E630` -> event id `0x2B` record at ROM `0x40FE10` (status ptr `0x7FBC42`, DTC table ptr `0x86846E`, state ptr `0x7FA110`). `FUN_0044E630` packs event code: high nibble `0x10` active, low nibble 1/2/4 selects P0087/P117D/P2290. It writes high bit to state byte `0x7FA111` and calls `FUN_00468cbc(0x2B, code, 2, 10, 1)`.
- Qualification counters: `FUN_00468cbc` state struct `0x7FA110`: byte+0 flags (bit0 confirmed/active, bit1 pending-clear, bit2 notifier), byte+1 status selection (low nibble DTC bits, bit5 aged, bit7 queued), byte+2 maturation counter, byte+3 heal counter. Active calls increment byte+2 by calibration `r2-0x4931` (`0x8438FF`)=2 up to threshold `r2-0x48CD` (`0x843963`)=10 (5 active calls); reaching 10 sets status bit0 + byte1 bit5 and returns event_code 2. Inactive calls decrement heal counter by 1. Status bit0 is mirrored to `0x7FBC42`.
- Event/DTC storage: `FUN_00469958(0x2B,2)` -> `FUN_004697d8` inserts/updates a 16-byte entry in DTC queue at `0x7FD558` (20 entries, count `0x7FD698`). `FUN_0008c7b8` selects the DTC word from `0x86846E` using state byte1 low nibble: bit0 (`code 0x11`) -> word 0 `0x0087` P0087; bit1 (`0x12`) -> word 1 `0x117D` P117D; bit2 (`0x14`) -> word 2 `0x2290` P2290. Entry gets DTC at +0, event id `0x2B` at +2, occurrence count +6, status nibble at +4 bits3-6; `FUN_0008c8f4` writes a 45-byte snapshot (base `0x7FD69D`) and calls `FUN_0008d784` -> `FUN_00098af8` -> `FUN_000986a8` using the same selected DTC word.
- Reporting API: `FUN_00096378` handles OBD modes 1/3/4/7. Mode 03 response `0x43` -> `FUN_00095a70` -> `FUN_0008b438(mask 0x440,1,...)`; Mode 07 response `0x47` -> `FUN_00095b64` -> `FUN_0008b438(mask 0x410,1,...)`. `FUN_0008b438` iterates queue entries at `0x7FD558`, filters by status mask via `FUN_0008ad34`, and calls `FUN_004693c8(entry,0,1,1)` to read/convert the DTC from the event data table. So DTC set/report is distinct from monitor status flags: monitor state `0x7FA110/0x7FA111` and mirror `0x7FBC42` vs queue entry/snapshot and OBD report path.
- Scheduler: `FUN_0044E630` only direct caller is `FUN_00461ec0` (periodic orchestrator; call site after `FUN_0044efe8`); reference to `FUN_00461ec0` at `0x41635c` lies outside a recognized Ghidra function, so scheduler period/entry unresolved. Other gates in `FUN_0044E630`: `r2-0x4762`=54, `r2-0x41D8`=100, `r2-0x4478`=750; internal counters `0x7FAEFC` to 100, `0x7FCF87` to 20, `0x7FCF86` to 15. Mirror status bytes `0x7FBC42..0x7FBC45` gate reaction flags `0x7FBB00/0x7FBB01` at end of `FUN_0044E630`.
- Uncertainties: physical units/timebase of monitor thresholds and 2/10 event qualification counts unknown; scheduler wrapper at `0x41635c` unidentified; `FUN_004693c8`/`FUN_0046930c` exact OBD frame formatting and part of `FUN_0008c8f4` snapshot/`FUN_000986a8` log layout not fully decoded. No live vehicle action or PCM write.
- Next action: resolve scheduler wrapper around `0x41635c` (find task table/tick divider) and decode `FUN_0046930c` + `FUN_000986a8` destination log; optionally validate `0x7FBC42`/queue status with a later read-only captures, but do not claim timing units until the task period is proven.


## 2026-12-21 Lane A runner A23: target-producer pointer audit

Offline/static only; image SHA-256 unchanged. Re-read A22 evidence first. `FUN_0045A114` writes `0x7FA4A4` from `0x7FB2CA` with counters and calibration-dependent state. `FUN_0045A2C0` writes `0x7FA4A6` from a limited sum of three intermediates. These observations do not establish physical meaning or units.

Audited big-endian pointer words in descriptors at `0x40D564`, `0x40D570`, `0x40D578`, `0x40D580`, `0x40D58C`, `0x40D5B0`, `0x40D5D0`, and `0x40D5DC`. Pointer values and raw pointed bytes are recorded in `laneB\rail_target_map_A23.txt`. Descriptor formats, axes, and outputs remain unresolved; no table is labeled as a pressure or torque map.

No new evidence identifies the producer of `0x7FA6D8` or the meanings of `0x7FA49C`/`0x7FA49E`. No new basis supports a physical scale for `0x7FA4AA` or `0x7FA4AE`. A22's sensor-conversion correction remains authoritative and supersedes the earlier PID-0x23 scale conjecture.

Next: decode pointer descriptor structure and trace only outputs with data-flow evidence to `0x7FA4A4`/`0x7FA4A6`; keep all work offline/read-only.

## 2026-12-21 Scale breakthrough: OBD PID 0x23 converter proves 0..~2000 bar normalized scale

Offline/read-only; image SHA-256 unchanged (`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`).

- OBD Mode 01 PID `0x23` case in `FUN_00096378` calls `FUN_000957c0(9)`. In `FUN_000957c0` the descriptor table at `0x40e138` has entry 9 pointer `0x7FA450` with converter byte `0x20`; converter record `0x20` at `0x409700` is a pass-through 16-bit converter (type 2, multiplier 1, shift 0). So PID `0x23` returns the 16-bit value at RAM `0x7FA450`. Evidence: `laneB\luna3_96378.c`, `luna3_957c0.c`.
- `FUN_0047BADc` (`0x47badc`) writes `0x7FA450` by calling `FUN_00096f84(..., 4)` with input `0x7FA4B2` (the normalized QADC sensor value that is also copied to `0x7FA4AE`). Raw listing at `0x47bbc4`: `lhz r9,-0x5b3e(r13)`; `li r5,0x4`; `bl 0x00096f84`; `sth r12,-0x5ba0(r13)` (= `0x7FA450`). Evidence: `laneB\luna3_listing_47bb.txt`, `luna3_47bbc4.c`.
- `FUN_00096f84` converter record 4 at `0x4095B0`: type 2 (unsigned 16-bit input), multiplier `625`, offset `0`, right shift `11`, output type 2 (clamp `0xFFFF`). Formula: `out = (in * 625) >> 11`. Evidence: `laneB\luna3_96f84.c`, `luna3_convtable.py`.
- OBD PID `0x23` standard scaling is 10 kPa/bit (0.1 bar/bit). Therefore normalized `65535` maps to `19999` counts -> `199,990 kPa` = `~2000 bar`. Normalized scale is `2000/65535` = `0.0305176 bar/bit` (~`32.768` normalized counts per bar). The known live idle `248 bar` corresponds to normalized `~8127` and PID counts `2480`, consistent with this path. Evidence: `PCM-FUEL-LIVE-DIDS-2026-12-19.md` line 69; converter arithmetic above.
- `FUN_00457648` subtracts sensor `0x7FA4AE` from target `0x7FA4AA` directly in this normalized domain, so target `0x7FA4AA` shares the same normalized representation by construction. Target physical scale is therefore inferred as 0..~2000 bar; target clamp `9102..60075` corresponds arithmetically to `~278..1833 bar` (conditional on the active selector/flags). No target map axes or normal-running selector value proven yet.
- Luna reports recorded: no direct fuel-temp read in P0087 qualifier `FUN_0044E630`; indirect fuel-temp route through torque-setpoint `0x7FA920` into target limiting remains possible but unproven; monitor's `0x7FBE92` temperature-indexed input is distinct and unresolved (`laneB\LUNA_FUELTEMP_REPORT_20261221.md`). Target selector flag `0x7FBBEE` is dynamic (`FUN_0042A0E4`), so warm-idle active branch remains unknown; `0x7FA6D8` writer unresolved (`laneB\LUNA_TARGET_REPORT3_20261221.md`).
- Corrections carried forward: `0x7FA4AE` is normalized, not direct PID-count raw; `0x842002` is not the sensor conversion table; `0x7FA450` is the OBD PID `0x23` output, not adjacent PCV/VCV data.
- New evidence: `laneB\luna3_96378.c`, `luna3_957c0.c`, `luna3_96f84.c`, `luna3_47bbc4.c`, `luna3_listing_47bb.txt`, `luna3_scan_450.py`, `luna3_convtable.py`, `luna3_cal_sensor.py`.
- Next: verify `FUN_0047BADc` call scheduling and PID `0x23` response byte order; determine active `0x7FA4AA` selector state in warm idle; resolve `0x7FBE92` identity and any remaining fuel-temp edge.

## 2026-12-21 Luna scale verification and pressure-plausible target map

Offline/read-only; image SHA-256 unchanged. Independent verification report: `laneB\LUNA_SCALE_VERIFY_20261221.md`.

- PID `0x23` path rechecked from raw bytes: descriptor entry 9 -> `0x7FA450`, converter `0x20` pass-through, and exactly one real store to `0x7FA450` at `0x47BBE8` (`sth r12,-0x5BA0(r13)`) inside `FUN_0047BADC`. Converter record 4 arithmetic is `floor((norm * 625) / 2048)` -> 0.1 bar/bit: norm `65535` -> `1999.9 bar`, norm `9102` -> `277.7 bar`, norm `60075` -> `1833.3 bar`, idle `248 bar` -> norm `8127/8128` -> PID count `2480`. Effective slope `0.030517578125 bar/normalized count` (approximately `32.768` counts/bar).
- Target/sensor shared representation is established by direct subtraction `FUN_00457648`, not by a direct target-to-PID writer. Target physical identity remains an inference; PID wire-byte order was not independently verified.
- Monitor correction: `r2-0x4762=54` gates target-history delta `abs(0x7FA4AA - previous 0x50EE)` (smoothed by `FUN_00408FB8`), not the pressure-error magnitude. `r2-0x41D8=100` increments counter `0x50F4`; `r2-0x4478=750` bounds/checks `0x5AEA`. None is proven as a bar threshold; exact filter coefficients and scheduler period remain unresolved.
- Target map lead (`laneB\LUNA_TARGET_REPORT4_20261221.md`): `PTR_DAT_0040D564` resolves to data `0x84A480` with axes `0x840A06`/`0x840F53`; 84 big-endian 16-bit cells span `8010..14563` normalized = `~244..444 bar` over a 7x12 grid. First axis header has 7 points with visible values `250..1000` (speed/RPM-like but unproven). This is pressure-plausible for the `0x7FA4A6` candidate path; exact argument linkage and second-axis units remain unproven.
- Active target selector still requires runtime values: `0x7FBBEE` changes in `FUN_0042A0E4`; `0x7FBE3A`, `0x7FBD3E`, and clamp flags `0x7FBD8D/8B/8E` are unresolved dynamically.
- Next: confirm D564 argument ordering / axis units and linkage to `0x7FA4A6`; resolve selector state at warm idle; keep fuel-temp causality caveated as indirect/unproven.

## 2026-12-21 Round 5: D564 map confirmed and state-machine selector mapping

- `FUN_0045A2C0` calls `FUN_00407040(&PTR_DAT_0040D564, r13-0x5646, r13-0x415E)`, result to `r13-0x4D22`, then adds two signed corrections, saturates, and stores to `0x7FA4A6`. D564 descriptor `[data 0x84A480, axis1 0x840A06, axis2 0x840F53]`; `FUN_00407040` bilinearly interpolates 16-bit cells, axis1-major with axis2 contiguous.
- Axis 1 decoded `[250,300,400,600,800,900,1000]`, input `0x7FA9AA` (engine-speed/RPM variable, DID `0x128C`; numeric scaling not established). Axis 2 decoded `[20,25,30,35,40,45,50,55,60,70,90,130]`, input `0x7FBE92`.
- D564 84 BE16 cells span `8010..14563` normalized = `~244.4..444.4 bar` (with proven PID scale). D580/D58C/D578 are correction factors (0x80-centered bytes); D564 alone is not final `0x7FA4A6`.
- `0x7FBE92` is a separate guarded temperature-like sample: `FUN_000828C8` QADC logical index 7 -> descriptor `0x40E128` -> `0x7FBE93` (DID `0x4926` rows at `0xAE044`/`0xAE5FC`); `FUN_00092174` copies to `0x7FBE92` when `0x7FA7BA` within bounds else calibration byte `0x844072`. It is not fuel temperature (fuel temp path is `0x7FAA5A` -> `0x7FBEA2`/`0x7FBEA3`). Coolant is plausible but unproven. In `FUN_0044E630`, the `FUN_00406DC0(&PTR_DAT_0040D3B4, 0x7FBE92)` lookup compares with `0x7FA4B2` and feeds event `0x31`, not P0087 event `0x2B`. `laneB\LUNA_TEMP92_REPORT_20261221.md`.
- Selector/state-machine mapping: `FUN_0042A0E4` state 1->2 (rpm >= 30) sets `0x7FBBEE=1`; state 2->4 sets `0x7FBBEF=1, 0x7FBBEE=0`; state 2->8 sets `0x7FBBF0=1, 0x7FBBEE=0`; states 4/8->2 at rpm<200 set `0x7FBBEE=1`. `FUN_0045A3A4` selects `0x7FA4A6` when `0x7FBBEE=1` (state 2/idle-like), `0x7FA4A4` when `0x7FBBEE=0` (state 8 driving-like), and skips updates when `0x7FBBEF=1` (state 4); forced path if `0x7FBD3E`. This maps selector flags to normal state machine, though exact runtime state at any moment still needs live capture.
- `0x7FBE92` also feeds the temperature-axis input of the D564 map and the gate threshold table in `FUN_0042A0E4`; it is not fuel temperature, and its lookup in P0087 monitor is routed to event `0x31` (not event `0x2B` P0087).
- Next: resolve driving-mode candidate `0x7FA4A0 -> FUN_0045A114 -> 0x7FA4A4` scale/maps (Luna round 6 running); close residual fuel-temp indirect path; live idle capture of `0x7FBBEE`, `0x7FBE3A`, `0x7FBD3E`, `0x7FA4AA`, PID `0x23`, `0x7FBE92`.

## 2026-12-21 Round 6: driving target map family resolved

- `FUN_00459D70` stores its map-combination result (`FUN_00416EFC`) directly to `0x7FA4A0` (`r13-0x5B50`); `FUN_0045A114` consumes it, applies gated ramp/accumulator logic (`FUN_00408E50`, counters `0x6414`/`0x4D24`, calibration thresholds), and writes `0x7FA4A4` (`r13-0x5B4C`), selected into `0x7FA4AA` when `0x7FBBEE=0`.
- `FUN_00459D70` indexes 16x16 lookup families by engine-speed input `0x7FA9AA` (DID `0x128C`; axis 250..4500) and selected torque-setpoint input (`0x7FA920` or alternate `0x7FA94C`, offset `0x8000`, axis encoded 32768..50368). Map cells at descriptors `0x40BFF4..0x40C048` span `8010..63716` normalized = `~244..1945 bar` under the proven scale.
- State mapping now coherent: state 2 (`0x7FBBEE=1`) selects `0x7FA4A6` from D564 temp-like x RPM map (~244-444 bar); state 8 (`0x7FBBEE=0`) selects driving `0x7FA4A4` from the `FUN_00459D70` map family; state 4 (`0x7FBBEF=1`) skips the update and holds target. Runtime state still requires live snapshot.
- Evidence/scripts: `laneB\LUNA_TARGET_REPORT6_20261221.md`, `dec_459d70.c`, `dec_45a114.c`, `luna6_mapstats.py`, `luna6_calprobe.py`.
- Remaining caveats: `FUN_00416EFC` composition / exact final combiner units inferred from range, not independently calibrated; `0x7FBE92` physical identity unresolved; no direct fuel-temp input to P0087 event `0x2B`; live capture still needed to confirm actual state flags and target value.

## 2026-12-21 Fuel-supply side: valve control, quantity, low-pressure supply

Offline/read-only. Evidence reports: `laneB\LUNA_FUELSUPPLY_VALVES_REPORT*.md`, `laneB\LUNA_FUELSUPPLY_DELIVERY_REPORT*.md`, `laneB\LUNA_FUELSUPPLY_LOWPRESSURE_REPORT*.md`.

- Periodic `FUN_00461EC0` calls `FUN_00457648`, `FUN_00457D24`, `FUN_00458FA8`, then `FUN_0045710C`. Pressure error `0x7FA46C = sat_sub(0x7FA4AA target, 0x7FA4AE sensor)` is read by both `FUN_00457D24` and `FUN_00458FA8`; both contain calibration lookups, hysteresis/state, bounds, and slew logic, so error is not a simple direct duty mapping. Low rail (target > actual) makes `0x7FA46C` positive; physical valve movement polarity is not proven.
- Request/output mapping: `0x7FA472` is the VCV path -> final `0x7FA452` -> PWM channel 7; `0x7FA486` is the PCV path -> final `0x7FA454` -> PWM channel 5. Overrides: flag `0x7F8A48` selects `0x7F8A46` into VCV `0x7FA452`; flag `0x7F8A44` selects `0x7F8A42` into PCV `0x7FA454` (this corrects the earlier reversed assignment). No direct in-image writers for the override RAM/flags were found. Normal selector bytes `0x8441C6=1` and `0x843F0A=1` choose calibration words `0x028F`/`0x0000` as pre-state/rate inputs, not proven final duty percentages.
- `0x7FBD26..2A` equal `r13-0x42CA..0x42C6`, controller-local state bytes with stores in init and `FUN_00457D24`; they are not demonstrated P0087/P2290 status. `FUN_0044E630` writes reaction bits `0x7FBB00/01`, but these are not directly read by the valve functions. No proven event `0x2B`/P0087-to-override/final-PWM edge.
- Requested injection quantity: `FUN_00432910` computes six components at `0x7FA4FA..0x7FA504` and saturates their sum to `0x7FA506`. State `0x7FA7EC` values `0`/`0x40` force `0x7FA506=0`; only runtime writer found is `FUN_00417394`, setting `0x40` under conditions including `0x7FBEC7==0`, `0x7FBBED!=0`, `0x7FBC05!=0`, or compound `0x7F8940 && 0x7FD181 && !0x7FBC04`. No direct P0087/hot-fuel edge to this zero gate is proven. `0x7FA506` feeds rate/consumption logic and fuel-indexed maps in `FUN_00457D24`/`FUN_00458FA8`, which compute rail-valve requests; injector pulse-width conversion/output channel remains unresolved.
- DID `0x1412` descriptors at `0xAE1B8`/`0xAE770` map 2 raw bytes to `0x7FBE38`; no direct code reference/store found (indirect access possible), so units/consumers remain unresolved and it is not equated with `0x7FA506`. SDD unqualified snapshot DID `0x041F` is named "Fuel pump control b (low pressure) - Desired" but no `04 1F` descriptor was found in known DID tables; applicability is unproven.
- SDD PCM086 identifies a fuel-pump-relay circuit: PCM connector A pin J4 to engine-compartment-fusebox pin 19, with ECM relay/open-circuit faults. This supports a PCM relay-signal circuit but not its software command logic. Generic output dispatch reaches more than PWM5/7 (`FUN_0041AFB0` -> `FUN_00426C9C`/`00426EEC`/`00426A84`; `FUN_000884F8` invokes channels 3, 10, `0x12`, `0x13`, `0x10`), but no label links a channel to the fuel pump relay, lift pump, or filter heater. No proven ignition/run, stall, crash, or P0087 pump-cutoff branch.
- Next: resolve `0x7FBE38` indirect access and `0x041F`/low-pressure DID applicability; decode output-channel table `0x40BC38/0x40BC3A` and PCM086 J4 driver/state gates; resolve `0x7FA7EC` gate-input producers and injector on-time consumer; validate valve driver polarity from circuit documentation.

## 2026-12-21 P0087 cascade closure: final torque request and requested quantity

Offline/read-only; image SHA-256 unchanged. Evidence reports: `laneB\LUNA_P0087_CASCADE_REPORT_20261221.md`, `LUNA_P0087_CASCADE_REPORT2_20261221.md`, `LUNA_P0087_CASCADE_REPORT2B_20261221.md`, `LUNA_P0087_REACTION_REACH_REPORT_20261221.md`.

- Proven reaction entry: P0087/P2290 event `0x2B` -> fault bits `0x7FBB00/01` -> `0x7FBD9B` -> master reaction flag `0x7FBD5C`. P0087 selects two limit candidates:
  - 4100-rpm candidate: `FUN_0047D434` stores `0x7FA774=4100`; `FUN_00460B0C` converts speed-limit state to candidate `0x7FA6CA`.
  - Fault torque curve: `FUN_00465B10` sets `0x7FBF74` and selects curve `0x40D90C` -> candidate `0x7FA928` (decoded keys 16..4200 rpm; values `(word-0x8000)/32` = 300,300,200,120,120,120,120,120,120,105,86,80,83,85,105,0).
- Proven arbitration/final-torque path: `0x7FA928` and `0x7FA6CA` enter `FUN_0043FE7C` and min-select into `0x7FA956` -> min with `0x7FA910` -> `0x7FA954` -> nonnegative limiter `0x7FA958` -> `FUN_0043F08C` final min/store `0x7FA920`. `FUN_0043F08C` candidates include `max(0, 0x7FA958 + 0x7FB744)`, `d024(rpm)-0x8000 + 0x7FA938`, and `d024(rpm)-0x8000 + 0x7FA910`; calibration enables the latter branches and `d024-0x8000=0` at checked keys. This supersedes the earlier statement that the P0087 curve never reaches final torque.
- Fuel-demand edge: `0x7FA920` is read by `FUN_00432910` in torque-indexed map branches; that routine builds the six components and sums requested quantity `0x7FA506`. `FUN_00459D70` also consumes `0x7FA920` for the torque/rail-target map family. Thus P0087 reaction can constrain final torque request and requested quantity calculation.
- Corrections/boundaries: `0x7FA95C` is a separate tracking intermediate (`0x7FA954 + 0x7FA92C` saturated) consumed by `FUN_004481C4`, not the P0087-to-final-torque bridge. `FUN_0047317C` passes filter state `0x7F99B8`/filtered `0x7FB198` into threshold/map/monitor state; report-2 found the earlier claim that it passes `0x7FA954 - 0x7FA920` delta is unsupported by that decompile. `0x7F9DF2/4/6` and `0x7F9DA2/4/6`/`0x7FAE04/06` are state/monitor/tracking outputs, not proven actuator commands.
- Verdict: static evidence now connects P0087 reaction to final torque request `0x7FA920` and requested injection quantity `0x7FA506`. It does **not** prove injector pulse-width/output, delivered fuel, measured delivered torque, a hard 4100-rpm ceiling, direct P0087 zeroing of `0x7FA506`, or direct PCV/VCV override. The 80-120 Nm curve is a calibrated limit candidate, not measured output; whether the 4100-rpm candidate clamps actual speed under load needs runtime evidence.
- Next: trace `0x7FA506` into injector timing/output channel; validate runtime arbitration and whether 4100-rpm/fault curve binds final torque under load.

## 2026-12-21 Torque request vs delivered-torque monitoring

Offline/read-only; image SHA-256 unchanged. Evidence reports: `laneB\LUNA_TORQUE_VARIABLES_REPORT_20261221.md`, `laneB\LUNA_TORQUE_MONITOR_REPORT_20261221.md`.

- Torque DIDs confirmed in firmware descriptor blocks: `0x12BF -> 0x7FA93C` "Driver requested torque", `0x12C0 -> 0x7F9DA2` "Torque request after load transient corrections", `0x12C1 -> 0x7FA920` "Indicated engine torque set point". Scale from SDD converter is `Nm = (raw - 0x8000)/32`. SDD snapshot names `0x041A/B/C` and `0x1FE0` did not appear as firmware RAM descriptors in scanned blocks; snapshot names alone are not PCM mappings.
- `FUN_004481C4` conditions `0x7FA93C` into `0x7F9DA2` with slew/hysteresis/calibrated bounds; this is request conditioning, not measured or delivered torque. `0x7F9DA2/4/6` are request-tracking/monitor values. Additional descriptor hits `0x1440 -> 0x7FA744`, `0x12AE -> 0x7FA78C`, `0x099F -> 0x7FA962`, `0x1257 -> 0x7FBF88`, `0x091F -> 0x7FBF89` have no proven torque semantics.
- Potential comparison logic: `FUN_004655C0` compares `0x7F9DA2` against `0x7FA916` and `0x7FB740` with directional branches and saturating persistence counters; outputs flags `0x7FBB70..73`. No `FUN_00468CBC` call, DTC queue edge, or torque-cut action was proven from this comparison. The meanings/thresholds/timebase of `0x7FA916`/`0x7FB740` and the flags remain unresolved; do not call it a requested-versus-delivered torque fault monitor yet.
- No proven calculated/delivered torque variable exists in static evidence so far. `0x7FA920` is a commanded setpoint; `0x7FA954/56/58` are limiter intermediates; `0x7FA506` is requested quantity; injector pulse-width/output and physical delivered torque remain unproven.
- Next: resolve `0x7FA916`/`0x7FB740` and flags `0x7FBB70..73`, identify any delivered-torque producer outside scanned descriptor blocks, and trace `0x7FA506` into injector scheduling/output.

## 2026-12-21 CAN-bus outputs and fault indications

Offline review of repo captures/DBC and firmware scan. Reports: `laneB\LUNA_CAN_OUTPUTS_REPORT_20261221.md`, `laneB\LUNA_CAN_FIRMWARE_REPORT_20261221.md`.

- Only DBC message explicitly assigned to PCM: `0x108CF1F0` Engine_Data, DLC 8 (PCM TX). Payload bytes 5:6 read `0xC821` at idle -> `/64` = 800.52 rpm, consistent with OBD PID 0x0C idle 752-770 rpm but not independently paired. Byte 4 is DBC `Load_raw` (unscaled; ~0x66-0x6C idle), meaning/scale/fault response unverified. README's `0x108DD070` reference lacks capture evidence; captures contain `0x108CF1F0`.
- Other engine-related candidates in captures: `0x17E80420` (gradual byte 3, coolant candidate only) and `0x17D5FFF0` (unclassified engine/load-like); neither has DBC transmitter assignment or validated PCM-origin proof. `0x17B452B0` is TCM and `0x1544F9F0` is ABS per DBC.
- P0087 event capture `captures\p0087-event-2026-12-19.csv.gz` contains only 0x18DAF110 diagnostic responses (no passive broadcast traffic), so it cannot show PCM CAN frame changes, MIL/lamp requests, torque reduction, DTC broadcast, or timeout behavior. Polled UDS/OBD timeline only shows rail collapse + engine stop/restart.
- No CAN payload bit proven for MIL/lamp, DTC, explicit limp/fault, accelerator, torque request/delivered torque, or PCM alive counter. Other ECUs could infer abnormal operation from zero/reduced RPM or missing periodic Engine_Data, but receiver timeout rules are unproven.
- Firmware scan for exact 32-bit BE/LE ID constants (`108CF1F0`, `17E80420`, `17D5FFF0`, `17B452B0`, `1544F9F0`) found no occurrences; no TX descriptor table, cycle period, payload builder, or CAN-controller send path recovered. PCM ownership of 0x108CF1F0 remains capture/DBC evidence only.
- Next decisive evidence: passive full-bus capture synchronized with read-only OBD/UDS RPM, load/torque, and DTC status across a fault; correlate all 0x108CF1F0 bytes and candidate IDs, or obtain OEM/SDD message definitions. No receiver timeout/MIL semantics should be assumed until then.

## 2026-12-22 U2023 invalid-torque-message investigation

Offline review of CAN captures and firmware. Reports: `laneB\LUNA_CAN_TORQUE_INVALID_REPORT_20261222.md`, `laneB\LUNA_CAN_TORQUE_FW_REPORT_20261222.md`.

- Workshop-manual context: ECM supplies TCM with engine speed and torque messages on CAN; engine speed/torque signal failure makes TCM adopt electrical limp home/fixed gear. User symptom: transmission `F` plus near-zero throttle.
- No CAN ID/field carrying the torque signal to TCM was confirmed from available captures. Strongest candidate is PCM-assigned `0x108CF1F0` Engine_Data (bytes 5:6 RPM `/64`, byte 4 unscaled load/load-like candidate); byte 4 is not proven engine torque and no validity bit, alive counter, checksum, or sentinel was found. `0x17A9FFE0` has some RPM correlation but no verified owner/meaning; `0x0979BAB0` is a community gearbox/gear-display candidate with no verified `F` mapping; `0x17D5FFF0`/`0x17B1FFF0` remain unknown.
- Firmware scan found no direct ID constants, CAN message-object/TX descriptor table, payload builder, torque-validity flag, or `0xFFFF/0x8000/0x7FFF` sentinel. 69 direct references to torque setpoint `0x7FA920` etc. exist but none established as CAN payload packing. P0087 event `0x2B`/reaction flags reach internal torque/quantity limits, not yet a CAN TX frame.
- U2023 could be caused by: expected message timeout/missing periodic frame (e.g., PCM stops/resets or engine stops during P0087 reaction), malformed/out-of-range torque value, an undiscovered internal torque-valid status bit, or invalid engine-speed+torque pair. Available captures cannot distinguish these; no synchronized full-bus capture across a `F`/U2023 event exists.
- Next evidence: passive full-bus capture synchronized with PCM DID `0x12BF/0x12C0/0x12C1`, RPM, DTC statuses, and TCM/`F` state, plus OEM/TOPIx message definitions; check whether the torque frame disappears, freezes, or changes at the fault.

## 2026-12-22 idle-only audit and rail calculation audit

- Idle-only audit (`laneB\LUNA_IDLE_ONLY_REPORT_20261222.md`): no P0087-linked idle-only mode, pedal-ignore state, or fixed-idle quantity/RPM branch proven. P0087 reaction still constrains torque request (`0x7FA920`) via 0x40D90C/4100rpm candidates; 80-120 Nm at load feels severely derated but is not idle-only control. Other APP/throttle FMEM fixed-speed modes remain a separate, unresolved class.
- Rail calculation audit (`laneB\LUNA_RAIL_CALC_BUG_REPORT_20261222.md`): the only promising sign-extension candidate is ruled out by raw instructions at `0x457670..0x4576ac`; both target `0x7FA4AA` and sensor `0x7FA4AE` are loaded with `lhz` (unsigned zero-extension), not `lha`, before `FUN_00407A70`. Subtraction saturates to +/-32767/32768 without wrap; sensor and target share the normalized domain; arithmetic is integer/fixed-point, no floating point on this path.
- Remaining calculation-side suspects if actual rail pressure stays healthy but reads out of target: target map/selector/ramp state, temperature-like axis input, sensor calibration/bias, or P0087 monitor filter/threshold logic. Need live actual rail pressure plus internal target proxy to distinguish.

## 2026-12-22 static follow-ups: P0087 relative deviation, 0x23 gates, CAN TX deep search

- P0087 monitor detail (`laneB\LUNA_P0087_MONITOR_DETAIL_REPORT_20261222.md`): `0x7FA46C` = target - sensor; `0x5100` is filtered absolute error (coefficient `6554/65536 ≈ 0.10`); `0x50FE` filters error sign; `0x306B = min(255, (abs(error)<<10)/target)` (Q10 relative deviation). P0087 event 0x2B requires `0x306B >= 51` (~4.98% of target) plus counters `0x3069>=20`, `0x306A>15`, direction/state counters `0x3067/0x3068`, then event maturation 2 to 10 (five qualifying calls after gates). The `728/3641` normalized thresholds (~22.2/~111.1 bar) drive event `0x2E`, not P0087. No P0087 deviation map found; `PTR_DAT_0040D3AC` is a speed-indexed sign-filter-rate lookup.
- `0x23` gate verification (`laneB\LUNA_0X23_GATE_REPORT_20261222.md`): handler `0xA991C` accepts exact length 10, parameter byte `0x44`, BE32 address/size; no explicit session/security/ignition check inside handler. Dispatcher table entry at `0xADE34` exists but flag semantics/outer state gate are undecoded; default-session acceptance remains unproven. Handler-local NRCs: wrong length -> `0x13`, bad format/size/range -> `0x31`; generic outer NRC `0x11` possible if undispatched. Test only as bounded static-approved singleton; no live requests sent.
- CAN TX deep search (`laneB\LUNA_CAN_TX_DEEP_REPORT_20261222.md`): no CAN-specific message table, scheduler, or 8-byte torque payload builder found. New clues: startup/low-level code accesses register blocks `0x70000000`, `0x70006000`, `0xFF000000`; purpose/ownership unresolved. Next static step: identify processor/peripheral memory map and classify those blocks before searching CAN peripheral init/ISR.
