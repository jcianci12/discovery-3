# Fuel-temperature unplug to limp causality trace (2026-12-21, Lane A)

## Scope and source

Offline static analysis only. No vehicle, COM port, network, or PCM write.
Image: `NNV505100.bin`, base `0x00080000`, PowerPC BE 32; SHA-256
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
RAM base `r13 = 0x007FFFF0`; calibration base `r2 = 0x00848230`.
Ghidra project: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\ghidra_proj`.
Temp scripts/decompiles: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\*_a21.c`, `scan_a2*.py`.

## Direct answer

- **Proven actuator-reaching chain exists, but it is a fuel-quantity / rail-pressure-setpoint control chain, not a full-limp path.**
  Fuel-temp veto status `0x7FBF29` -> permission state `0x7FBF24` -> mode byte
  `0x7FBEC9` -> `FUN_00432910` injection-quantity components -> total fuel
  quantity `0x7FA506` -> rail-pressure target maps in `FUN_00457D24` ->
  VCV request `0x7FA472` -> `FUN_0045710C` -> VCV duty `0x7FA452` -> PWM
  channel 7. A parallel branch reaches PCV request `0x7FA486` through
  `FUN_00458FA8`.
- **Refuted as a "full limp" cause on static evidence:** no edge from
  `0x7FBF29`/`0x7FBF24`/`0x7FBEC9` to a fuel cut, torque cap, engine stop, or
  PCV/VCV override was found. The only explicit zero-fuel gate on the
  `0x7FA506` path is state variable `0x7FA7EC == 0x00 or 0x40`, written by
  `FUN_00417394` (`0x417420`), not by the fuel-temperature status chain.
- **Direction is opposite to an unplug-avoids-limp hypothesis** for the
  `0x7FBEC9 == 2` branch: the temperature-window-accepted state (`0x7FBF24 = 1`)
  can enable mode 2, which replaces one fuel component with constant `25` and
  subtracts a signed map from another. It reduces (or at most changes by a
  near-zero amount), not increases, the requested fuel quantity. Hot/outside-
  window status `0x7FBF24 = 0` never selects mode 2.
- **Separate diagnostic branch also points the other way:** `FUN_00431564`
  raises DTC events `0x7e`/`0x7f` only when `0x7FBF29 != 0` (temperature inside
  the `0x5A..0xAA` window). These handlers store/debounce diagnostic entries;
  they do not drive a fuel/torque actuator.

## Proven dataflow, hop by hop

### 1. Fuel-temperature window -> status and permission

- `FUN_0043C93C` `@ 0x43C93C`: post-FMEM temp `0x7FBEA3` (`r13-0x414D`) is
  compared against cal `r2-0x415B` = `0x8440D5 = 0x5A` and `r2-0x415C` =
  `0x8440D4 = 0xAA`. Veto writes `0x7FBF29 = 0` at `0x43CDF8` / `0x43CE6C`;
  no-veto writes `1`. Permission `0x7FBF24` (`r13-0x40CC`) is stored at
  `0x43CE74`.
- Consequence: `0x7FBF29 = 0` whenever raw temp is outside `[0x5A, 0xAA]`
  (for example `0xBD` FMEM substitute, `66 C`). Raw `0x5D` (`-40.7 C` on the
  linear scale) passes this clause, but `0x7FBF24` still needs the other state
  conditions. No temperature-only proof of limp exists here.

### 2. Status -> mode byte

- `FUN_0043B580` `@ 0x43B580`: `0x7FBEC9` (`r13-0x4127`) =
  `*(u8*)0x7FBF41 + 2 * *(u8*)0x7FBF24` (decompile line 19, store `0x43B590`).
  Modes: `0` = both 0; `1` = `0x7FBF41 = 1`, status 0; `2` = `0x7FBF41 = 0`,
  status 1; `3` = both 1 (falls into default/zero branch).
- `0x7FBF41` (`r13-0x40AF`) is written by `FUN_00463544` at `0x463A98` from a
  complex operating-state condition; it is not a pure temperature bit.

### 3. Status -> fuel input scaling (second branch)

- `FUN_0042C2D8` `@ 0x42C2D8` sets `0x7FBAC9` (`r13-0x4527`, store `0x42C464`)
  to `1` only when `0x7FBF24 == 0` plus other state flags (`0x42C430` load,
  decompile lines 51-59). Thus `0x7FBF24 = 1` forces `0x7FBAC9 = 0`.
- `FUN_0042C47C` `@ 0x42C47C` writes six halfwords at `0x7F9E1A..0x7F9E24`
  (DID block `0x12B5..0x12BA`; store loop lines 211-233, first effective store
  `r13-0x61D6 = 0x7F9E1A`). When `0x7FBAC9 == 0` and the speed-derived factor
  `r13-0x5174 != -1`, each value is moved toward `0x8000`; when
  `0x7FBAC9 != 0`, raw values at `r13-0x518C` are copied. Direction of this
  scaling depends on the individual input value; it is a six-channel fuel
  quantity trim, not a limp flag.

### 4. Mode -> injection-quantity components -> `0x7FA506`

- `FUN_00432910` `@ 0x432910` is called twice per task cycle by `FUN_004398EC`
  at `0x439A60` and `0x439A74` (with byte index from `r13-0x3FDA`/`-0x4164`).
  It reads mode `0x7FBEC9` at `0x432A00` and `0x432B3C`.
- Component stores (all in `FUN_00432910`):
  - `0x7FA4FA` (`r13-0x5AF6`) from map `PTR_DAT_0040C0DC` x byte input
    `0x7F9E1A[param]`; unaffected by mode.
  - `0x7FA4FC` (`r13-0x5AF4`): if `mode == 2 && 0x7FBECA == param_1 &&
    0x7FBF2A[param_1] != 0`, replaced by 2-D map `PTR_PTR_0040C0EC`
    (`0x432A20`-area branch, decompile lines 31-35). Else computed from
    `0x7FA562`, `PTR_DAT_0040C0E4(-0x415E)` and
    `max(0x7F9E1A[param] - 0x8000, 0)` (lines 37-41).
  - `0x7FA4FE` (`r13-0x5AF2`): in the same mode-2 condition, first computed
    from `0x7FA564 * 0x7F9E1A[param] >> 15`, then added to signed map
    `PTR_DAT_0040C0F8/104/110/11C` result through saturating
    `FUN_004078C0` (lines 57-82). Else no subtraction.
  - `0x7FA500`, `0x7FA502`, `0x7FA504` (`-0x5AF0`, `-0x5AEE`, `-0x5AEC`) from
    `0x7FA566/0x7FA568/0x7FA56A` and `0x7F9E1A[param]`; unaffected by mode.
  - `0x7FA506` (`r13-0x5AEA`, final `sth` at `0x432EA8`): if
    `*(short*)0x7FA7EC == 0` or `0x40`, result is `0`; otherwise
    `FUN_00407930` (sum of first four) + `FUN_0040790C` (sum with last two)
    = sum of all six components, saturated `0xFFFF` (decompile lines 147-156).
- `PTR_PTR_0040C0EC` at `0x40C0EC` -> value table `0x852020`, axes
  `0x840AC8` / `0x841366`. Bytes at `0x852020` are `0x0019` (25) throughout the
  sampled value table. Mode 2 therefore replaces the dynamic `-0x5AF4`
  component with constant 25 and additionally subtracts from `-0x5AF2`.
  `PTR_DAT_0040C0F8/104/110/11C` sampled tables at `0x84EA20/EC20/E920/E9A0`
  consist mostly of `0x8000` and values above it (negative as signed 16-bit),
  so the mode-2 subtraction pulls `-0x5AF2` toward zero, not upward.
- Therefore mode 2 cannot produce a large fuel-quantity increase. A hot/FMEM
  status (`0x7FBF24 = 0`, mode 0 or 1) leaves the normal, generally larger
  components active. If unplugging really produced `0x7FBF24 = 1`, it would
  enable a quantity-reducing mode, not bypass one.

### 5. `0x7FA506` is requested fuel quantity and feeds rail-pressure control

- Fuel-quantity domain evidence:
  - `FUN_0042FAD4` `@ 0x42FAD4` (`lhz` at `0x42FB04`, `0x42FB40`) computes
    `sVar2 = (0x7FA506 - previous) * 100 / time` for a rate/consumption value.
  - `FUN_00431D00` `@ 0x431D00` sets `0x7FBBF1 = (0x7FA506 == 0)`.
  - `FUN_00440328` `@ 0x440328` (`lhz` at `0x440350`) multiplies `0x7FA506`
    by calibration and accumulates into `0x7FA96C` (`r13-0x5684`).
  - `FUN_00461A20` `@ 0x461A20` (`lhz` at `0x461A6C`) uses
    `(0x7FA506 + 12) / 25` to drive a timer/threshold comparator.
- Rail-pressure / output-valve path:
  - `FUN_00457D24` `@ 0x457D24` reads `0x7FA506` at lines 65, 78, 88, 92,
    96, 100, 447, 453, 458, 463, 667. Line 65 uses 2-D map
    `PTR_DAT_0040D4C4` with `0x7FA506` and engine-speed variable `0x7FA9AA`;
    result is min-combined at line 73 into `0x7FB270` (`r13-0x4D80`).
    Lines 711-733 combine and clamp `0x7FB270` with trims into
    `0x7FA472` (`r13-0x5B7E`), the VCV request input to `FUN_0045710C`.
  - `FUN_0045710C` `@ 0x45710C` reads `0x7FA472` (`r13-0x5B7E`, decompile
    line 23) and `0x7FA486` (`r13-0x5B6A`, line 40), then writes VCV duty
    `0x7FA452` (channel 7) and PCV duty `0x7FA454` (channel 5) and sends them
    to `FUN_00426C9C(7/5, ...)` (lines 178-200). This is the known final PWM
    output stage.
  - `FUN_00458FA8` `@ 0x458FA8` also reads `0x7FA506` at lines 287 and 293
    via `PTR_DAT_0040D544/D550` and writes `0x7FA486` (PCV request path).
  - `FUN_00457648` `@ 0x457648` reads `0x7FA506` at lines 48 and 66 in its
    threshold/state logic; it is in the same rail-pressure controller call
    cluster (`FUN_00461EC0`).

### 6. Diagnostic branch: `0x7FBF29` -> `0x7FD023` -> DTC events `0x7E`/`0x7F`

- `FUN_00431564` `@ 0x431564` is the only direct reader of `0x7FBF29` (`lbz`
  at `0x43192C`). It sets `0x7FD023` (`r13-0x2FCD`, stores `0x431950` /
  `0x43197C`) to `1` only when `0x7FBF29 != 0` (plus `-0x40C9 != 0`,
  `-0x435F == 0`, state `-0x2FCB != 0`). Thus the temperature-window accepted
  state enables this path; temperature-window rejection suppresses it.
- `0x7FD023` feeds counter `0x7FD020` (`r13-0x2FD0`, lines 219-224); the
  counter is reset by `0x7FBBA7` state and compared with cal `r2-0x433E` to
  produce `0x7FD024` (`r13-0x2FCC`, lines 225-230). `0x7FD023` has no reader
  outside `FUN_00431564` in direct D-form scan; it is not an actuator flag.
- Event calls at `0x431A?` call `FUN_00468CBC(0x7E, ...)` and
  `FUN_00468CBC(0x7F, ...)` when the corresponding bits are set (decompile
  lines 232-243; event IDs `0x7E`/`0x7F` are the first argument).
- Event table at `0x40FAB4`, stride `0x14`:
  - event `0x7E` record `0x41048C`: `+4` status ptr `0x7FBC95`, `+8` data ptr
    `0x868CDC`, `+12` state ptr `0x7FA25C`;
  - event `0x7F` record `0x4104A0`: `+4` status ptr `0x7FBC96`, `+8` data ptr
    `0x868CF6`, `+12` state ptr `0x7FA260`.
- `FUN_00468CBC` `@ 0x468CBC` is a generic event debounce/status-state handler.
  It calls `FUN_00469958` (`@ 0x469958`), which updates the DTC list entries
  (`FUN_004697D8` at `0x4697D8`, array `r13-0x2A98`, 0x14 entries), aging and
  status bits, and `FUN_004695EC` status update. No torque/fuel/PCV/VCV write
  exists in this chain; it is diagnostic storage/reporting only.

## Where a real fuel cut exists (not reached by fuel-temp status)

- `0x7FA506` is forced to zero when state `0x7FA7EC` (`r13-0x5804`) is `0` or
  `0x40` (`FUN_00432910` lines 147-156).
- `0x7FA7EC` is written at `0x417420` in `FUN_00417394` (`@ 0x417394`): it
  becomes `0x40` when `r13-0x4129 == 0` or `r13-0x4403 != 0` or
  `r13-0x43EB != 0` or the `-0x76B0/-0x2E6F/-0x43EC` condition holds; otherwise
  it is set to `0x3F` or `0x15` depending on `-0x40F0`. The fuel-temp status
  variables do not appear in that function. This is the only explicit
  fuel-quantity-zero gate found on this path.

## Unproven / limits

- No direct edge was found from `0x7FBF29`, `0x7FBF24`, `0x7FBEC9`,
  `0x7FBAC9`, or `0x7FD023` to the PCV/VCV override selectors
  (`0x7F8A42/0x7F8A46`, flags `0x7F8A44/0x7F8A48`) or to the torque-limit
  candidate group (`0x7FA4A4..0x7FA4AA` / `0x7FA776`). Absence is bounded by
  direct D-form scans plus the decompiled functions above; indexed/computed
  aliases were not exhaustively excluded.
- The static chain shows `0x7FA506` is one input to rail-pressure setpoint and
  consumption calculations; it does not prove the exact engineering unit or
  whether a given small change is perceptible as power loss.
- The live observation that an unplugged sensor reports about `-41 C` is not
  tied to a specific DID/raw byte in this round. If FMEM sets flag `0x7FBB7A`,
  post-FMEM temp becomes `0xBD` (66 C), which is outside the window and yields
  `0x7FBF29 = 0`; this would be the same status as hot connected fuel, not the
  accepted status. Therefore the premise that unplugging produces raw `0x5D`
  in post-FMEM RAM remains unproven and is not required for the refutation above.
- No named "full limp" state was found. The only proven endpoint here is
  rail-pressure valve control (`0x7FA472`/`0x7FA486` -> PCV/VCV PWM). The
  observed P0087/power-loss event more plausibly belongs to the separate
  rail-pressure monitor/reaction path, not to a fuel-temperature veto.

## Evidence files added this round

- `laneA\scan_a21.py`, `scan_a22.py`, `scan_a23.py`, `scan_a25.py`,
  `scan_a26.py`, `scan_a27.py`: raw D-form reference scans.
- `laneA\dec_431B20_a21.c`, `dec_432A00_a21.c`, `dec_432B3C_a21.c`,
  `dec_4398EC_a21.c`, `dec_43B6B8_a21.c`, `dec_434CD8_a21.c`,
  `dec_42FB04_a21.c`, `dec_431D00_a21.c`, `dec_440350_a21.c`,
  `dec_461A6C_a21.c`, `dec_45773C_a21.c`, `dec_42C990_a21.c`,
  `dec_430CE4_a21.c`, `dec_463A98_a21.c`, `dec_43E224_a21.c`,
  `dec_468CBC_a21.c`, `dec_469958_a21.c`, `dec_4697D8_a21.c`,
  `dec_4695EC_a21.c`, `dec_469794_a21.c`, `dec_469A78_a21.c`,
  `dec_434CD8_a21.c`, `dec_434B30_a21.c`, `dec_407930_a21.c`,
  `dec_40790C_a21.c`, `dec_417420_a21.c`.
- Image hash unchanged: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.

## Round 2 (2026-12-21 PM): temperature-window -> 0x7FBF41 -> mode, and mode consumers

All items below are offline static evidence from the same image/hash and Ghidra
project. Decompiles: `laneA\dec_43E224_a23.c`, `dec_43E6C0_a23.c`,
`dec_43ED94_a23.c`, `dec_435DB8_a22.c`, `dec_43A834_a22.c`,
`dec_46D5C4_a22.c`, `dec_4578F8_a25.c`, `dec_43EE40_a25.c`,
`dec_42C430_a24.c`; scans `laneA\scan_a2[89]*.py`, `scan_a3[0-6]*.py`.

### 1. New proven hop: fuel temp -> 0x7FBF42 -> 0x7FBF44 -> 0x7FBF41

- `FUN_00463544` (`0x463544`) writes byte `0x7FBF42` (`r13-0x40AE`) at
  `0x46365C`. Its positive branch requires post-FMEM fuel temp `0x7FBEA3`
  (`r13-0x414D`) to lie strictly between calibration bytes
  `DAT_0085B099` / `DAT_0085B098` = `0x46` (70) and `0xAF` (175), together
  with other state terms (decompile lines 26-44). Raw `0x5D` (unplugged
  reading) is inside; raw `0xBD` (FMEM substitute) and `0xCE` (hot) are
  outside and force `0x7FBF42 = 0`.
- The same routine writes `0x7FBF44` (`r13-0x40AC`) from a condition that
  requires `0x7FBF42 != 0` (plus `-0x2E30`, `-0x2E32`, `-0x2E2F` and
  calibration terms; decompile lines ~70-78).
- The same routine writes `0x7FBF41` (`r13-0x40AF`) at `0x463A98` from a
  condition that requires `0x7FBF44 != 0` (plus speed `-0x5646 < 0x0E74`
  and several enable/state bytes; decompile lines ~160-178). Therefore a
  fuel-temperature value outside `0x46..0xAF` forces
  `0x7FBF42 = 0 -> 0x7FBF44 = 0 -> 0x7FBF41 = 0`.
- On the veto path of `FUN_0043C93C`, permission byte `0x7FBF24` is loaded
  from calibration `r2-0x3F1C` = byte `0x844314 = 0x00`. Thus FMEM `0xBD`
  or hot raw `0xCE` forces `0x7FBF29 = 0`, `0x7FBF24 = 0`, and (through
  the previous hop) `0x7FBF41 = 0`; `FUN_0043B580` then forms mode
  `0x7FBEC9 = 0`.
- Unplugged raw `0x5D` is inside both temperature windows (`0x5A..0xAA` and
  `0x46..0xAF`), so it does not force either byte to zero. `0x7FBF24` can be
  1 if the other clauses pass, and `0x7FBF41` can be 1 if the other clauses
  pass; mode is then 1, 2, or 3 depending on those other conditions.
- Direction: hot/FMEM lands in mode 0 (baseline); unplugged `0x5D` removes
  the temperature inhibition and can enable mode 1/2/3. This is additional
  proof that temperature allows extra control states when inside the window;
  it is not a fuel-cut or limp edge by itself.
- Correction to earlier lane-B wording: the fuel-temp window that produces
  `0x7FBF42` is in `FUN_00463544` (store `0x46365C`), not a separate
  `FUN_00463604`. The bounds `0x46`/`0xAF` and the strict-window result are
  unchanged.

### 2. Mode byte has a second concrete consumer: per-cylinder quantity trim

- `FUN_0043B580` (`0x43B580`) writes six halfwords at `0x7FA7EE..0x7FA7F8`
  (`r13-0x5802..-0x57F8`): zeroed for mode 0 and mode 3, copied from
  `0x7FA8B0..0x7FA8BA` for mode 1 (`r13-0x5742` pre-increment), and copied
  from `0x7FA856..0x7FA860` for mode 2 (`r13-0x579C` pre-increment). This is
  the same mode byte `0x7FBEC9` from the fuel-temperature status hop.
- `FUN_0043A3A4` (`0x43A3A4`) reads mode `0x7FBEC9` at line 60 / line 152 /
  line 196 and reads that six-halfword array at lines 66, 178 and 186-187.
  For mode 1 it can zero a trim component for non-selected cylinders and use
  the stored mode-1 value for the selected cylinder; for mode 2 it uses the
  stored mode-2 value and zeros selected trim channels (`0x7FA7DE..` /
  `0x7FA7E0..`). It writes six outputs at `0x7FA7DE..0x7FA7E8`
  (`r13-0x5812..-0x5808`) and a six-bit mask at `0x7FBEC1` (`r13-0x412F`).
- `FUN_00435B9C` (`0x435B9C`) consumes those six outputs (reads at
  `0x435E40..0x43663C`, decompile `dec_435DB8_a22.c`) and computes
  per-cylinder outputs including `0x7FB46E`, `0x7FB47A`, `0x7FB486` and
  the temporary arrays `0x7FB3AE..0x7FB456` (`0x7FB3C6`/`0x7FB3D2` are
  written here, which closes the earlier “writer-only” dead end). No branch
  in these routines forces the total fuel quantity `0x7FA506` or the
  fuel-zero gate `0x7FA7EC` to zero; the mode changes trim/correction paths.
- `0x7FA7EC` remains written only by `FUN_00417394` at `0x417420` (plus
  initialization). Its enable inputs (`-0x4129`, `-0x4403`, `-0x43EB`,
  `-0x76B0`, `-0x2E6F`, `-0x43EC`, `-0x40F0`) are operating/enable flags,
  not the fuel-temp status chain `0x7FBF29/24/41/42/44`. No fuel-temp edge
  to this explicit fuel-zero gate was found.

### 3. `0x7FBF41` is an enable for a separate control cluster

- Three routines gate all or part of their work on `0x7FBF41`:
  - `FUN_0043E218` (`0x43E218`, read at `0x43E224`): when `0x7FBF41 == 0`,
    zeroes outputs `0x7FB6A4..0x7FB6A8` (`r13-0x494C..-0x4948`); when set,
    runs speed-indexed map `PTR_DAT_0040CFC0` and rate/output arithmetic.
  - `FUN_0043E6B0` (`0x43E6B0`, read at `0x43E6C0`): returns immediately
    when `0x7FBF41 == 0`; otherwise runs a multi-state state machine
    (states `0x00..0x12`, `-0x4095`, `0x7FB6B4..0x7FB6C0`, maps
    `0x40CFC0..0x40D000`) and writes `0x7FA8CA/CC` and related values.
  - `FUN_0043EBC4` (`0x43EBC4`, read at `0x43ED94`): returns immediately
    when `0x7FBF41 == 0`; otherwise updates `0x7FA8CE/D0/D2/D4/D6` and
    flags `-0x4094`.
- This is the first proven path from the fuel-temperature window to
  substantial non-diagnostic consumers: unplugged `0x5D` allows them to run;
  FMEM `0xBD` and hot `0xCE` disable/zero them. Direction is opposite to
  “unplug triggers an extra limp cap” unless these routines are themselves
  normal-operation enablers. No torque, fuel-quantity, rail-pressure, PCV/VCV
  or engine-stop output has yet been proven for them, so they do not close
  the limp chain.
- New lead: `FUN_0043EDD4` (`0x43EDD4`) filters values including
  `0x7FA50C..0x7FA510` into `0x7FA8D8` / `0x7FA8DA`. `0x7FA8DA` is read by
  `FUN_00457648` at `0x4578F8` and compared to a calibration threshold to
  set flags `r13-0x2F30..-0x2F32` (`0x7FD0BE..0x7FD0C1`). `FUN_00457648` is
  in the rail-pressure controller call cluster, but its threshold flags are
  not yet traced to a rail-pressure target or valve override in this lane.
  This is the next static step, not a proven actuator path.

### Round 2 assessment

- **No full-limp edge was proven.** Fuel-temperature status leads to mode
  selection and to per-cylinder trim/correction and to a
  `0x7FBF41`-enabled control cluster. The explicit total-fuel zero gate and
  the known PCV/VCV override selectors remain unreached by the fuel-temp
  chain.
- **Temperature direction:** FMEM `0xBD`/hot `0xCE` force mode 0 and disable
  the `0x7FBF41` cluster; unplugged `0x5D` can enable them. If the observed
  full limp is a loss of normal fuel/torque, the current evidence points to
  the separate rail-pressure/P0087 path, not to fuel-temperature status as
  its cause.
- **Still unproven:** meaning/units of `0x7FA8CA..0x7FA8DA` and the
  `0x7FD0BE..0x7FD0C1` threshold flags; indexed/pointer aliases to the
  torque-limit group were not exhaustively excluded. No vehicle, network,
  COM port or write was used.

## Round 3 (2026-12-21 PM): 0x7FA8DA lead bounded; direct rail-pressure temp terms point opposite

Offline static-only. Same image/hash. New raw scans: `laneA\scan_a37_r3.py`
(`0x7FD0B0..DF`), `scan_a38_r3.py` (`0x7FBD20..2F`, `0x7FA460..48F`,
`0x7FB240..24F`), `scan_a39_r3.py` (`0x7FB568..57F`, `0x7FB690..6CB`,
`0x7FBB60..69`), `scan_a40_fmem_r3.py`. New decompiles/ports:
`dec_46EEC4_r3.c`, `dec_46F030_r3.c` (same containing function `FUN_0046EE4C`),
`dec_46EBEC_r3.c`, `dec_431CEC_r3.c`, `dec_433314_r3.c`, `dec_465190_r3.c`,
`dec_408FB8_r3.c`, `dec_407AF8_r3.c`, `dec_407A70_r3.c`, `dec_408B2C_r3.c`,
`dec_406DC0_r3.c`, `dec_406B40_r3.c`, `dec_4078A0_r3.c`, `dec_407EDC_r3.c`,
`dec_408D20_r3.c`, `eval_tables_r3.py`.

### 1. `0x7FA8DA` and the `0x7FD0BE..C1` flags

- `FUN_0043EDD4` (`0x43EDD4`) writes `0x7FA8D8` (`r13-0x5718`) and its
  filtered delta `0x7FA8DA` (`r13-0x5716`). For flag `-0x43E2 == 0` it takes
  `max(0, *(u16*)0x7FA55E - 5000)`; for flag `-0x43E2 != 0` it adds the five
  halfwords at `0x7FA50A`, `0x7FA50C`, `0x7FA50E`, `0x7FA510` (the four
  `-0x5AE6..-0x5AE0` operands plus the base term). It then subtracts the
  previous `0x7FA8D8` through signed-saturating `FUN_00407A70`. Thus
  `0x7FA8DA` is a per-task signed delta, not an absolute temperature or mode.
  This function has no `0x7FBF41` test.
- Direct readers of `0x7FA8DA` are only `0x4578F8` in `FUN_00457648` and
  `0x46EEC4` in `FUN_0046EE4C` (raw D-form scan), plus internal state
  initialisation.
- In `FUN_00457648`, `0x7FA8DA` is the target of the rate-limited signed
  accumulator `0x7FB246` (`r13-0x4DA6`, via `FUN_00408FB8`), then
  `FUN_00408B2C` forms its absolute value and compares it with cal
  `r2-0x43C4 = 0x843E6C = 0x0019`. Matching this threshold sets
  `0x7FD0C1` (`-0x2F2F`), which combines with the parallel accumulator flag
  `0x7FD0C0` to produce `0x7FD0BE` (`-0x2F32`). The `0x7FD0BE..C1` bytes are
  referenced only inside `FUN_00457648` in the raw D-form scan: they are
  local state, not an exported limp flag.
- `FUN_00457648` exports state bytes `0x7FBD26..0x7FBD2A` (`-0x42CA..-0x42C6`)
  and halfwords `0x7FA46C`/`0x7FA46E`. Raw references show the `0x7FBD27/29/2A`
  state bytes are consumed in `FUN_00457D24` and `FUN_00458FA8`, where they
  select VCV request `0x7FA472` and PCV request `0x7FA486` calculation paths.
  They do not write total fuel quantity `0x7FA506`, the fuel-zero gate
  `0x7FA7EC`, or a torque-cap variable.
- `FUN_0046EE4C` reads `0x7FA8DA`/`0x7FA8D8` only as magnitude/rate test inputs
  and writes flags `0x7FBB66`/`0x7FBB65`. `FUN_0046EBD8` (`0x46EBEC`) consumes
  those flags and calls `FUN_00468CBC(0xED, ...)` at line 81. That is another
  generic diagnostic event, not an actuator edge. Therefore the A2 lead
  `0x7FA8DA -> 0x7FD0BE..C1 -> rail/torque override` closes as: local
  pressure-controller state and DTC event `0xED`, with no limiter output.

### 2. Fuel-temperature threshold in `FUN_00457648` cannot separate unplugged from hot

- Decompile line 46-54 compares post-FMEM fuel temp `r13-0x414D` (`0x7FBEA3`)
  with cal `r2-0x4157 = 0x8440D9 = 0x50` (80 raw, about `-55.1 C` on the
  supplied linear scale). The condition requires temp **strictly greater**
  than `0x50` for the pressure-condition flag `0x7FD0C2` to be eligible.
- Both reported unplugged raw `0x5D` (`-41 C`) and connected/aftermarket raw
  `0xBB..0xBD` (`64..66 C`) exceed `0x50`. This comparison gives the same
  result for both; it only rejects extreme cold. It cannot be the cause of a
  difference between unplugged and normal hot connected operation.

### 3. Direct rail-pressure temperature lookups direction

- `FUN_00457D24` line 68 looks up post-FMEM temp through
  `FUN_00406DC0(&PTR_DAT_0040D480)`. Descriptor `0x40D480 ->` values
  `0x84386E`, axis `0x841003`. A faithful port of `FUN_00406DC0` on this image
  returns raw word `0` at temp `0x5D`, `1835` at `0xAA`, `3205` at `0xBD`,
  `3277` at `0xCE`. Line 69 adds it with saturating `FUN_004078A0` into the
  base rail-pressure target `0x7FB270`/`0x4D80`, which later reaches VCV
  request `0x7FA472`. High connected temp adds a positive target correction;
  low unplugged temp adds zero. This is opposite to a hot-connected sensor
  reducing rail pressure target.
- `FUN_00458FA8` lines 470-479 look up temp through
  `FUN_00406B40(&PTR_DAT_0040D4FC)` and convert the byte with
  `FUN_00407EDC(*(u16*)0x843F02 = 0x999A, value) = base*value>>7`. Ported
  byte lookup returns `105 (0x69)` at `0x5D` and `128 (0x80)` at `0xBD`;
  the converted values are `32256 (0x7E00)` and `39322 (0x999A)`. This value
  is the upper clamp bound in `FUN_00408D20(..., uVar10, bound)` for the PCV
  request `0x7FA486`. High temp raises the allowed upper bound; low unplugged
  temp lowers it. Again the direction does not support cold/unplugged causing
  a full limp while hot connected permits normal operation.
- If unplugging instead sets FMEM flag `0x7FBB7A`, `FUN_0047DA78` substitutes
  `0xBD` into `0x7FBEA3`, so these same lookups receive the hot-value input;
  the static correction is then identical to hot, not a cold-specific limp
  trigger.

### 4. `0x7FBF41` cluster output closure and correction to Round 2 lead

- Round 2 proposed following `0x7FBF41`-gated outputs into `0x7FA8DA`. New
  evidence refines that: `FUN_0043EDD4` does not read `0x7FBF41`, and the
  cluster's own storage (`0x7FA8CA..D6`, `0x7FB6A4..C0`) has D-form references
  only within the cluster routines (`0x43E2xx..0x43EBxx`) plus initialisation;
  no external consumer was found in the raw scan. The cluster therefore
  dead-ends internally for actuator purposes. `0x7FBF41` still reaches the
  mode byte `0x7FBEC9`, already documented.
- Direct temperature path `FUN_0043AB5C -> 0x7FB570..7A` is consumed by
  `FUN_0043A3A4` (trim/selection path) and not by the total-fuel zero gate or
  rail-pressure valve override; this is consistent with a trim contribution,
  not an engine-stop/limp output.

### Round 3 assessment

- No named full-limp/torque-cut/fuel-cut/PCV-VCV-override edge from the
  fuel-temperature status chain was found. The new explicit temperature terms
  in the rail-pressure controller add pressure target and widen PCV clamp at
  high temperature, and their threshold comparison reacts identically to
  unplugged `0x5D` and hot `0xBD`.
- A fuel-temperature-unplug causal chain to full limp remains **refuted** on
  static evidence; the only actuator-reaching temperature paths are small
  quantity trim and positive rail-pressure target/clamp corrections. The
  remaining plausible limp mechanism remains outside this chain (rail
  pressure/P0087 reaction or sensor-circuit FMEM handling).
- Limits: raw D-form scans do not cover indexed/pointer aliases; global FMEM
  flag `0x7FBB7A` actions beyond fuel-temp substitution were not exhausted.
  No vehicle, COM port, network, repo, or PCM write used.

## Round 4 (2026-12-21 PM): `0x7FBF44` reaches rail-pressure target arbitration; status chain still has no limp output

Offline static-only, same image/hash. This extends Round 3: the new edge is
from `0x7FBF44` (not the `0x7FBF41`-gated internal cluster) into
`FUN_00459CF4`, then into rail-pressure target/request arbitration.

### 1. Re-audited direct readers of the status/mode bytes

Raw D-form scan `laneA\scan_a41_r3.py`:

- `0x7FBF29` (`r13-0x40C7`): sole reader `0x43192C` in `FUN_00431564`; no
  actuator, torque, fuel or valve write. Confirms Round 2.
- `0x7FBF24` (`r13-0x40CC`): written by `FUN_0043C93C` at `0x43CE74` and
  cleared by `FUN_00417454` at `0x417458`. Business readers are only
  `FUN_0042C2D8` (`0x42C430`), `FUN_0043B580` (`0x43B580`) and `FUN_0043C93C`
  itself (`0x43C988`, `0x43D30C`, `0x43D3D4`, `0x43DDF4`). No torque/fuel
  actuator read.
- `0x7FBEC9` (mode): readers are `FUN_00432910` (`0x432A00`, `0x432B3C`),
  `FUN_00439320` (`0x439334`, `0x43954C`), `FUN_0043A3A4` (`0x43A5A0`,
  `0x43A8D0`, `0x43AA14`, `0x43AB30`), `FUN_0043AB5C` (`0x43B0BC`,
  `0x43B1CC`), plus `FUN_0043B580` self-read. New consumers
  `FUN_00439320` and `FUN_0043AB5C` only select per-cylinder candidate/trim
  branches when `mode == 2` and the cylinder selector matches; no total-fuel
  zero, torque cap or engine-stop write in either function.
- No direct reference to the mode/status bytes exists in the torque-limit
  functions `FUN_0047CAC4`, `FUN_004604A8`, `FUN_0043F900` or `FUN_0043F08C`.

### 2. New proven hop: `0x7FBF44` -> `FUN_00459CF4` -> `0x7FA49E` -> rail-pressure target override

- `0x7FBF44` (`r13-0x40AC`) is written in `FUN_00463544` (condition needs the
  0x46..0xAF fuel-temp window and other state terms). Its only direct reader
  is `0x459D24` in `FUN_00459CF4`, confirmed by `scan_a43_r3.py`.
- `FUN_00459CF4` (`0x459CF4`, `laneB\dec_459cf4.c`) acts only when
  `0x7FBBED` (`r13-0x4403`) == 0. Calibration byte `0x85B1FC` = 0 in this
  image. Then:
  - if `0x7FBF44 != 0`: `0x7FA49E` (`r13-0x5B52`) = `*(u16*)0x7FA8A8`, and
    state byte `0x7FBD3E` (`r13-0x42B2`) = 1 (store `0x459D68`);
  - if `0x7FBF44 == 0` and `0x7FBE3B` (`r13-0x41B5`) == 0: `0x7FA49E` = 0,
    `0x7FBD3E` = 0;
  - if `0x7FBF44 == 0` and `0x7FBE3B != 0`: `0x7FA49E` = `*(u16*)0x7FA6D6`,
    `0x7FBD3E` = 1.
- `0x7FA8A8` is updated in `FUN_00463544` at `0x4637C8` (reads at
  `0x4637B8`/`0x4639B4`): a rate-limited value (step derived from `0x7FA03C`,
  capped by `DAT_0085B05C = 30000`). When `0x7FBF44 != 0`, its target is
  `DAT_0085AE72 = 0x638F = 25487`; when `0x7FBF44 == 0`, its target is
  `0x7FA4AE` (`r13-0x5B42`). Therefore raw temp `0x5D` (inside window, if the
  other terms pass) enables this alternate target; raw `0xBD`/`0xCE` (outside
  window) forces `0x7FBF44 = 0`.
- `FUN_0045A3A4` (`0x45A3A4`, `laneB\dec_45a3a4.c`) reads `0x7FBD3E` at
  `0x45A3C0`. In the `0x7FBD3E != 0` branch it forces all five values
  `0x7FA4AA` (`r13-0x5B46`), `0x7FA4A8` (`-0x5B48`), `0x7FB2E2`
  (`-0x4D0E`), `0x7FB2E0` (`-0x4D10`), `0x7FB2DE` (`-0x4D12`) to `0x7FA49E`.
  `0x7FBD3E` has only this writer (`0x459D68`) and this reader (`0x45A3C0`)
  in the D-form scan (`scan_a44_r3.py`).
- Consequence: a fuel-temperature-accepted state (`0x7FBF44 = 1`) can force
  the rail-pressure target candidates `0x7FA4A8`/`0x7FA4AA` to the filtered
  25487-count calibration value. This is an **enabled-by-accepted-temperature**
  override, not the veto/rejected status. Physical units and whether 25487 is
  low, normal or high for this engine are **not proven**; it must not be called
  a low-pressure limp target from static evidence alone.

### 3. Downstream reach and dead ends

- `0x7FA4A8`/`0x7FA4AA` are read in `FUN_00457648` (`0x457670..0x4576A4`) as
  ratio/state inputs, in `FUN_00457D24` at `0x457D48` through descriptor
  `0x40D478`, and in `FUN_00458FA8` (`0x458414`, `0x458FF8`, `0x459030`,
  `0x45905C`, `0x459118`, `0x45913C`, `0x459160` and onward).
- `0x40D478` values at `0x84385C` are all zero in this image (axis keys
  `7282..63715` at `0x8406B4`). Therefore the overridden `0x7FA4AA` does not
  change `0x7FB270` through that zero table; the Round 2 claim that this term
  feeds `0x7FA472` is arithmetically zero in NNV505100.
- `FUN_00458FA8` still uses `0x7FA4AA` in its state/threshold logic and writes
  PCV-side request `0x7FA486` at `0x459BE4` and intermediate `0x7FA488`.
  Final valve path remains `FUN_0045710C` -> VCV duty `0x7FA452` / PCV duty
  `0x7FA454` -> PWM channels 7/5. Thus `0x7FBF44` has a real static route to
  the PCV request controller, but an exact magnitude change or limp semantics
  is not proven.
- No read/write edge from `0x7FA49E`, `0x7FA4A8`, `0x7FA4AA` or `0x7FBD3E`
  to total fuel quantity `0x7FA506`, its zero gate `0x7FA7EC`, torque request
  `0x7FA920`, torque limit `0x7FA4F8` or high-temp torque cap `0x7FA520` was
  found.

### 4. Verdict for this round

- **Refuted:** a causal chain from fuel-temperature veto status
  (`0x7FBF29`/`0x7FBF24`/`0x7FBEC9`) to a full-limp output (fuel cut, torque
  cap, engine stop or PCV/VCV forced override).
- **Added:** a separate accepted-temperature route via
  `0x7FBEA3 -> FUN_00463544 -> 0x7FBF44 -> FUN_00459CF4 -> 0x7FBD3E ->
  0x7FA49E -> 0x7FA4AA/A8 -> FUN_00458FA8 -> 0x7FA486 (PCV request)`. This
  route is active for raw `0x5D` and inactive for outside-window `0xBD`/`0xCE`,
  so it is a possible explanation for a behavior difference, but it does not
  prove full limp or a power-loss cap.
- **Only proven fuel-temperature torque cap:** the direct-temperature
  `FUN_0047CAC4` map `0x867BB4 -> 0x7FA520 -> 0x7FA4F8 -> 0x7FA938 ->
  0x7FA920` documented in `FUELTEMP-DERATE-OUTPUT-2026-12-21.md`. It uses raw
  `0x7FBEA3` directly, not the veto status. Raw `0x5D` lies in its non-derated
  first interval; hot `0xCE` applies the hot column; FMEM `0xBD` is a partial
  map case. This is the opposite direction to "unplug causes fuel-temperature
  limp".
- Remaining uncertainty: whether `0x7FBF44`-forced rail-pressure target or
  other P0087/rail-pressure monitor paths can produce the observed power loss;
  those are separate from the fuel-temp veto status. No vehicle, COM port,
  network, repo, or PCM write used.

### Evidence files added this round

- `laneA\scan_a41_r3.py`, `scan_a42_r3.py`, `scan_a43_r3.py`,
  `scan_a44_r3.py`; `eval_tables_r3b.py`, `eval_tables_r3c.py`,
  `eval_tables_r3d.py`.
- `laneA\dec_43D30C_r3.c`, `dec_43D3D4_r3.c`, `dec_43DDF4_r3.c`,
  `dec_417458_r3.c`, `dec_45A904_r3.c`, `dec_8E500_r3.c`.

## Round 5 (parallel FMEM branch): FMEM flag controls post-FMEM temp, and the `0x5D` vs `0xBD` branch

Offline static-only. Same image/hash. New scripts:
`laneA\scan_a41_a4.py`, `scan_a42_a4.py`, `scan_a43_a4.py`, `peek_a44.py`.
New decompiles: `laneA\dec_43E2C4_a4.c`, `dec_44F01C_a4.c`,
`dec_434B28_a4.c`, `dec_432FF4_a4.c` (`FUN_00432EC0`), `dec_47A510_a4.c`
(`FUN_0047A36C`), `dec_47A638_a4.c` / `dec_47A73C_a4.c` (`FUN_0047A558`),
`dec_4182DC_a4.c` (`FUN_00418268`).

### 1. Correction to the unplugged `0x5D` inference: DID `0x168E` is pre-FMEM

- The DID descriptor maps `0x168E` to RAM `0x7FBEA2` (`r13-0x414E`), the
  **pre-FMEM** byte written by `FUN_000922EC`. The control paths consume the
  **post-FMEM** byte `0x7FBEA3` (`r13-0x414D`), written by `FUN_0047DA78`.
- `FUN_0047DA78` (laneB `dec_47da78.c`): if FMEM flag `0x7FBB7A`
  (`r13-0x4476`) is 0, post-FMEM = pre-FMEM; if the flag is non-zero,
  post-FMEM = calibration byte `DAT_00867F62 = 0xBD` (189, about 66 C).
- Therefore the observed DID `0x168E` reading of raw `0x5D` (-41 C) proves
  only `0x7FBEA2 = 0x5D`. It does **not** prove the internal torque/limit/
  status paths see `0x5D`: they see `0x7FBEA3`, which can simultaneously be
  the FMEM substitute `0xBD`. Round 3 and lane B's "unplugged `0x5D` skips
  the high-temperature derate" statement is conditional on FMEM flag
  `0x7FBB7A == 0`; that condition is not established by the DID read.

### 2. What sets FMEM flag `0x7FBB7A`

- `FUN_0047A36C` (`0x47A36C`) writes `0x7FBB7A` at `0x47A540`
  (`dec_47A510_a4.c`): if gate `0x7FBEC0` (`r13-0x4130`) is non-zero, the
  flag is set to `(*(u8*)0x7FBC51 != 0) OR (*(u8*)0x7FBC52 != 0) OR
  (*(u8*)0x7FBB7C != 0)`; otherwise the flag is left unchanged.
- `0x7FBB7C` (`r13-0x4474`) is written at `0x47A73C` in `FUN_0047A558`
  (`dec_47A638_a4.c`) from the return value of
  `FUN_00468CBC(0xD5, ...)` at `0x47A6D0`-area. That is the DTC `0xD5`
  event handler: `0x7FBB7C` is the active status byte for event `0xD5`.
  `FUN_0047A558` debounces an accumulator `r13-0x613C` against calibration
  thresholds and compares pre-FMEM temp `0x7FBEA2` with a tracked minimum
  `0x7FBB7B` (`r13-0x4475`). The exact DTC `0xD5` label/trigger for an open
  fuel-temp sensor is not proven, but this is the concrete DTC -> FMEM flag
  edge.
- `0x7FBC51` and `0x7FBC52` have no direct D-form writers; they are state
  bytes referenced by event records at `0x40FF40` and `0x40FF54` (adjacent
  to the `0x3A`/`0x3B` records at `0x40FF48`/`0x40FF5C` used by the same
  function). They are generic DTC status bytes, not direct raw-temp values.
- `0x7FBB7A` is also read by `FUN_0043542C` (`0x4354D0`, laneB
  `dec_4354d0.c`) and participates in a PWM channel 9 command. FMEM flag has
  actions beyond temperature substitution; channel 9 is an auxiliary PWM
  output, not a fuel/torque stop.

### 3. Causal branch for an unplugged sensor

- **Branch A, `0x7FBB7A == 0`:** `0x7FBEA3 = 0x7FBEA2 = 0x5D` (if the raw
  sensor conversion yields `0x5D`). The high-temperature torque limit
  `FUN_0047CAC4` reads raw `0x5D = 93`, between map Y keys `0x32` (50) and
  `0x82` (130); we verified all 16 rows of the 16x16 map at `0x867BB4` have
  identical columns 0 and 1, so the limit at `0x5D` is the baseline value
  (no torque reduction). The status veto windows also pass: `0x7FBF29` is
  not forced to zero by temperature, and the `0x7FBF41` trim cluster can be
  eligible. No full-limp output was found in this branch.
- **Branch B, `0x7FBB7A != 0`:** `0x7FBEA3 = 0xBD = 189`. The same torque
  limit map at column `0xBD` produces a real reduced limit, then
  `0x7FA520 -> FUN_004604A8 min-select -> 0x7FA4F8 -> FUN_0043F900 ->
  0x7FA938 -> FUN_0043F08C -> 0x7FA920` torque request. Reductions relative
  to the cold baseline (lane B map values): e.g. 500 rpm 17600 -> 9600
  (-45%), 600 rpm 17600 -> 7520 (-57%), 1000 rpm 17600 -> 8320 (-53%),
  2000 rpm 16000 -> 13120 (-18%), 3000 rpm 16000 -> 13120 (-18%),
  4000 rpm 13920 -> 11040 (-21%), 4700 rpm 12480 -> 9600 (-23%). This is a
  concrete actuator-reaching power-loss mechanism, conditional on FMEM flag.
  It is a continuous torque cap, not a fuel cut, PCV/VCV override, or engine
  stop. In this branch `0xBD > 0xAA`, so `0x7FBF29 = 0`, `0x7FBF24 = 0`,
  `0x7FBF41 = 0`, mode `0x7FBEC9 = 0`, and the trim cluster is disabled;
  those status changes are downstream consequences of FMEM substitution,
  not the source of the torque cap.
- Therefore **unplug -> limp via FMEM substitution `0xBD` is a proven
  conditional static path** (partial torque cap, 18-57% by rpm), while
  **unplug -> no derate via cold `0x5D` is also possible but only while
  `0x7FBB7A == 0`**. The decisive unknown is whether an open fuel-temp sensor
  sets DTC `0xD5` or one of the adjacent DTC status bytes `0x7FBC51`/
  `0x7FBC52`, i.e. whether `0x7FBB7A` becomes 1. A DID `0x168E` read cannot
  distinguish the branches because it samples pre-FMEM `0x7FBEA2`.

### 4. Supporting closures from this round

- `FUN_00457648` rail-pressure monitor outputs `0x7FBD26..2A` are consumed
  inside `FUN_00457D24` and `FUN_00458FA8` (`0x7FBD27` at `0x457F08`,
  `0x4588AC`, `0x458DB4`, `0x458E20`, `0x459A04`; `0x7FBD26` at `0x458D58`,
  `0x45959C`, `0x459A60`, `0x459ACC`; `0x7FBD28` at `0x4592C4`). In the
  decompiled `FUN_00457D24` lines 109, 295, 468, 672-704 and `FUN_00458FA8`
  lines 174, 276-278, 426-458 they select alternate clamp/zero terms and
  alternate rail-pressure target calculations. This is the monitor's
  pressure-reaction interface, but no fuel-temperature status variable feeds
  `FUN_00457648`, `FUN_00457D24`, or `FUN_00458FA8` (raw scan of
  `0x7FBF29/24/41/42/44`, `0x7FBEC9` does not include those functions).
- `0x7FA8D8`/`0x7FA8DA` (written by `FUN_0043EDD4`, no `0x7FBF41` read) are
  independent of the fuel-temperature status chain. `0x7FA8D8` is also read
  by `FUN_00465184` (`0x465190`), which computes a ratio/limit and stores
  `0x7FA910` (`r13-0x56E0`); `0x7FA910` is min-selected into torque request
  `0x7FA920` in `FUN_0043F08C` at `0x43F1F4` (cal gate `r2-0x3E6B =
  0x8443C5 = 0x01`, active). That is a torque-limit feedback path, but its
  input is torque/quantity-derived, not fuel-temperature status.
- `0x7FBF41` cluster output `0x7FA8D6` is read at `0x43E428` in
  `FUN_0043E2B0` (`dec_43E2C4_a4.c`), which writes the six-halfword
  `0x7FA8B0..0x7FA8BA` array. `FUN_0043B580` mode 1 copies that array to the
  per-cylinder trim `0x7FA7EE..0x7FA7F8`, consumed by `FUN_0043A3A4`. So the
  `0x7FBF41` cluster is not purely internal: it feeds per-cylinder trim when
  enabled. It still has no edge to total-fuel-zero `0x7FA7EC`, torque cap
  `0x7FA920`, rail-pressure override selectors `0x7F8A42/46`, or engine stop.

### Round 5 (FMEM branch) assessment

- Fuel-temperature **status** chain (`0x7FBF29 -> 0x7FBF24 -> 0x7FBEC9 /
  0x7FBF41`) still has no proven edge to a full-limp/torque-cut/rail-override
  output. The rail-pressure monitor's reaction flags are real, but they are
  driven by its own torque/fuel-quantity inputs, not by the fuel-temp status.
- The concrete power-loss output for unplugged/hot fuel is the high-temperature
  torque limit map `0x867BB4`, driven directly by post-FMEM `0x7FBEA3`.
  Whether an unplugged sensor feeds it `0x5D` (no cap) or FMEM `0xBD` (partial
  cap, 18-57%) depends on FMEM flag `0x7FBB7A`, which is set by DTC status
  `0xD5`/adjacent events and is **not** observable through DID `0x168E`
  (pre-FMEM). Next static check: resolve the DTC `0xD5` trigger/calibration
  and the event identities for `0x7FBC51/52` to decide whether an open sensor
  drives `0x7FBB7A = 1`.

## Round 6 (2026-12-21 PM): sensor-circuit DTC events 0x3A/0x3B/D5 -> FMEM flag `0x7FBB7A` -> torque cap

Offline static-only. Same image/hash. This round resolves the Round 5 open
question: which DTC event is the open/out-of-range fuel-temperature sensor
circuit, and how its status drives FMEM substitution `0xBD` and the proven
high-temperature torque cap.

### 1. Raw sensor input -> temperature curve (`0x7FAA5A -> 0x7FA7C2 -> 0x7FBEA2`)

- `FUN_000922EC` (`0x922EC`, listing `list_922EC_r5.txt`) and `FUN_0047DA78`
  (`0x47DA78`, `dec_47DA78_r5.c`) both copy `*(u16*)0x7FAA5A` (`r13-0x5596`)
  to `0x7FA7C2` (`r13-0x582e`), then call
  `FUN_00406C80(&PTR_DAT_0040E0D8, 0x7FA7C2)` and store the byte result in
  pre-FMEM fuel temp `0x7FBEA2` (`r13-0x414E`). Thus `0x7FA7C2` is the raw
  fuel-temperature measurement in curve-input units.
- Curve descriptor `0x40E0D8`: output bytes `0x86745A`, axis `0x856B34`.
  Axis header `0x0010`, 16 keys: `0x54,0x6B,0x82,0xA3,0xD0,0xFE,0x184,0x234,
  0x2E6,0x32C,0x372,0x3C5,0x3D9,0x3EB,0x3F5,0x3FA` = 84..1018.
  Output bytes: `C8 BE B4 AA A0 96 82 6E 5A 50 46 32 28 1E 14 0A` =
  200..10. Temperature falls as raw count rises (NTC to ground + pull-up
  topology): raw <=84 clamps to `0xC8` (78.2 C on SDD scale), raw >=1018 clamps
  to `0x0A` (-132.9 C), raw 1018 is near a 10-bit full-scale ADC (1023).
- `FUN_0044175C`/`FUN_0009A4C0` write an 8-slot ADC sample buffer at
  `0x7FAA4E..0x7FAA6C` from `FUN_0041C6AC` channel reads (0x1A/0x1B and
  0x1D/0x1E). `0x7FAA5A` is a slot in that buffer; exact slot-to-channel
  mapping across the rotating index `0x7FD54C` (`r13-0x2BA4`) is not proven.
  What is proven: `0x7FAA5A` feeds `0x7FA7C2`, and `0x7FA7C2` is the raw
  count tested by the sensor-circuit range check below (domain 84..1018,
  10-bit-like, outside 41..1010).
- `FUN_004631E0` (`0x4631E0`) copies `0x7FBC9D` (`r13-0x3F53`) to acquisition
  enable `0x7FBEC0` (`r13-0x4130`). `0x7FBC9D` is set by `FUN_00441764`
  after ADC channel 0x10 stays >= `0xB3` for 6 samples (supply-valid debounce,
  inferred). All fuel-temp update/DTC logic is gated by `0x7FBEC0 != 0`.

### 2. Event `0x3A`: out-of-range raw sensor count -> P0182/P0183

- `FUN_0047A36C` (`0x47A36C`, `dec_47A510_a4.c`) computes state byte `bVar3`
  (event 0x3A):
  - calibration `r2-0x4096` @`0x84419A` = `0x03F2` = 1010; `r2-0x4094`
    @`0x84419C` = `0x0029` = 41;
  - when rpm `0x7FA9AA` > `r2-0x4342` @`0x843EEE` = 650 and signed torque
    setpoint `0x7FA920` > `r2-0x40DC` @`0x844154` = 640 (`0x0280`), countdown
    `0x7FAF78` (`r13-0x5078`, init 10000 = `0x2710` from `r2-0x41CC`
    @`0x844064` via `FUN_00087FD0`) decrements by 1 per task pass;
  - raw `0x7FA7C2` > 1010: state `0x11` only once countdown `0x7FAF78 == 0`
    (else state `0`); raw `0x7FA7C2` < 41: state `0x12` immediately; in
    `[41,1010]`: baseline state `0x10`.
- `FUN_0047A36C` calls `FUN_00468CBC(0x3A, bVar3, cal r2-0x4904=1,
  cal r2-0x48A0=10, 1)` when the state enable bit is set (store
  `PTR_DAT_0040FF48[1]` around `0x47A4A0`). Fault states have low nibble
  nonzero; `FUN_00468CBC` increments its failure timer by 1 each call and
  after 10 consecutive fault calls sets state bit0 (store at `LAB_00468FA8`,
  ~`0x468FA8`) which is written to the event status pointer.
- Event record 0x3A at `0x40FF3C`: status ptr `0x7FBC51` (`+4`),
  data ptr `0x8685F4` (`+8`), state ptr `0x7FA14C`
  (`+12`). Data payload `0x8685F4`: `01 83 01 82` = DTC P0183 + P0182
  (fuel-temperature sensor high/low input; standard DTC encoding inferred
  from bytes). Event record 0x3B at `0x40FF50`: status ptr `0x7FBC52`,
  data `0x86860E` = `01 84` (P0184). Record 0xD5 at `0x410B58`: status ptr
  `0x7FBCEC`, data `0x8695B2` = `01 81` (P0181).
- Therefore a raw sensor count at either rail (<41 or >1010, which is what an
  open-circuit input does: pull-up/pull-down forces the ADC to full scale or
  zero) produces event 0x3A state `0x12` (low) or `0x11` (high, after the
  10000-cycle running countdown). After 10 consecutive fault cycles the event
  status byte `0x7FBC51` becomes 1.

### 3. Event `0x3B` (P0184 intermittent) and `0xD5` (P0181 range)

- Event 0x3B: `FUN_0047A36C` computes `abs(0x7FBEA2 - previous 0x7FD009)`
  (`FUN_00407A9C`); if > `r2-0x415A` @`0x8440D6` = 10, state `0x11`;
  otherwise state `0x10`; previous byte updated at `0x47A42C`. Debounce
  params `r2-0x4913` @`0x84391D` = 1 increment, `r2-0x48AF` @`0x843981` = 10.
  A single open-circuit step gives one fault cycle then decays; repeated or
  oscillating input is needed to reach 10. Secondary path.
- Event 0xD5: `FUN_0047A558` (`0x47A558`, `dec_47A558_r5.c`) requires
  rpm >= `r2-0x435C` @`0x843ED4` = 1250, torque >= `r2-0x40E2` @`0x84414E`
  = 4800, flag `0x7FBB7D == 0`, accumulator `0x7FAEC4` (init/clamp 3000..11000
  from `r2-0x4782` @`0x843AAE`, `r2-0x4784` @`0x843AAC`) reaching 11000;
  then compares pre-FMEM temp `0x7FBEA2` with tracked minimum `0x7FBB7B`
  plus lookup `PTR_DAT_0040DFA0` byte (axis `0x84100C`, values `0x843558`,
  header `08...`; min must be < `r2-0x4159` = 80). Event call params
  `r2-0x4912` @`0x84391E` = 0 and `r2-0x48AE` @`0x843982` = 1; with
  increment 0 this call cannot build a failure timer like 0x3A/0x3B, so its
  effective fault-set behavior is unproven/disabled-like. Return status is
  stored in `0x7FBB7C` (`0x47A73C`).

### 4. Status -> FMEM flag -> substitute `0xBD` -> torque cap

- After both event calls, `FUN_0047A36C` (lines 57-66, reads at `0x47A510`,
  `0x47A51C`, `0x47A528`, store at `0x47A540`) sets
  `0x7FBB7A = (0x7FBC51 != 0) || (0x7FBC52 != 0) || (0x7FBB7C != 0)` while
  `0x7FBEC0 != 0`. Event handler writes status byte through the record's
  `+4` pointer (`*(&PTR_DAT_0040FAB8)[event*5]` = status ptr) at
  `LAB_00468FA8`, so an active 0x3A/0x3B status reaches `0x7FBB7A` in the
  same call cluster.
- `FUN_0047DA78` (`0x47DA78`, `0x47DAC4`): when `0x7FBB7A == 0`,
  `0x7FBEA3 = 0x7FBEA2`; when `0x7FBB7A != 0`, `0x7FBEA3 = DAT_00867F62 =
  0xBD` (66 C). This is now linked as an open-sensor-triggered FMEM
  substitution path.
- Proven downstream cap (Lane B, `FUELTEMP-DERATE-OUTPUT-2026-12-21.md`):
  `0x7FBEA3 -> FUN_0047CAC4 (0x47CAC4; Y-axis FUN_00406840(&DAT_00856852,
  0x7FBEA3), map FUN_00406554(&DAT_00867BB4)) -> 0x7FA520 ->
  FUN_004604A8 min-select (lha 0x460A1C, store 0x460A98) -> 0x7FA4F8 ->
  FUN_0043F900 -> 0x7FA938/0x56B8 -> FUN_0043F08C -> torque setpoint
  0x7FA920 (store 0x43F1F4, DID 0x12C1 Indicated engine torque set point)`.
  At raw `0xBD` the 16x16 map column gives a partial ceiling (signed counts,
  1/32 Nm): e.g. 500 rpm 300 Nm, 600 rpm 235 Nm, 1000 rpm 260 Nm,
  1250 rpm 345 Nm, 1500 rpm 350 Nm, 2000-3000 rpm 410-421 Nm, 4000 rpm
  345 Nm, 4700 rpm 300 Nm, versus cold baseline 470-550 Nm (roughly 18-57%
  cut depending on rpm). Connected hot fuel (raw >= 0xC0, >=69.3 C; 85-114 C
  all clamp) uses the full hot column, 140-331 Nm (36-75% cut), so unplugged
  replacement 0xBD is less severe than a trustworthy hot sensor but is NOT
  the no-derate cold baseline.
- The temperature veto-status chain (`0x7FBF29 -> 0x7FBF24 -> 0x7FBEC9` and
  `0x7FBF41/44`) remains separated: in the FMEM branch `0xBD` is above
  `0xAA`, so it sets veto status 0 downstream, and none of Rounds 1-4 found
  a limp edge from that status. The actuator-reaching power-loss output is
  the direct post-FMEM `0x7FBEA3 -> 0x867BB4 -> 0x7FA520 -> 0x7FA920` torque
  ceiling, not the veto status.

### 5. Verdict and limits

- **Causal chain (proven static, conditional on electrical open-circuit
  forcing the raw count out of 41..1010):** fuel-temp sensor open/out-of-range
  -> raw `0x7FAA5A/0x7FA7C2` outside [41,1010] -> event `0x3A`
  (P0182/P0183) after 10000-cycle running countdown (high side) or
  immediately (low side) plus 10-cycle debounce -> status `0x7FBC51` = 1 ->
  `0x7FBB7A = 1` -> post-FMEM `0x7FBEA3 = 0xBD` (66 C) -> `FUN_0047CAC4`
  map `0x867BB4` -> `0x7FA520` -> min-select `0x7FA4F8` -> `0x7FA938` ->
  torque setpoint `0x7FA920` capped by 18-57% (rpm-dependent, worst at
  low rpm). This is a concrete torque-limit output feeding torque-to-fuel
  conversion `FUN_00459D70`, not a fuel cut, PCV/VCV override, or engine stop.
- **Refuted:** the fuel-temperature temperature-window veto status
  (`0x7FBF29/24/41 -> 0x7FBEC9`) as a limp cause; no edge to a zero-fuel or
  engine-stop output exists in Rounds 1-6 evidence.
- **Unresolved / limits:** (a) electrical input topology is inferred from
  the falling NTC curve; the static proof only says any raw count outside
  41..1010 sets event 0x3A, which an open circuit reaches at an ADC rail;
  (b) observed scanner -41 C (raw 0x5D) does not match this curve's open
  value (raw 0x0A = -133 C under SDD linear scale); DID/tool identity remains
  unresolved, and if the PCM really saw 0x5D in post-FMEM the map gives no
  derate (branch FMEM flag 0) - the scanner readout is not a reliable proof
  of post-FMEM state; (c) the 10000-cycle countdown means the high-side
  event sets only after sustained running above 650 rpm and torque 640
  counts; (d) event 0xD5 effective behavior is unclear (increment cal = 0);
  (e) exact ADC slot/channel mapping of `0x7FAA5A` across the sample buffer
  not proven. No vehicle, COM port, network, repo, or PCM write used.

### Evidence files added this round

- `laneA\scan_a45_r5.py`..`scan_a53_r5.py`, `peek_a46_r5.py`.
- `laneA\dec_922EC_r5.c`, `dec_47A558_r5.c`, `dec_407A9C_r5.c`,
  `dec_47DA78_r5.c`, `dec_990CC_r5.c`, `dec_406C80_r5.c`, `dec_4631E4_r5.c`,
  `dec_9A474_r5.c`, `dec_9A4D0_r5.c`, `dec_9AA7C_r5.c`, `dec_82AEC_r5.c`,
  `dec_44156C_r5.c`, `dec_4419F4_r5.c`, `dec_47D3A4_r5.c`, `dec_41C6AC_r5.c`,
  `dec_87FDC_r5.c`; `list_47A660_r5.txt`, `list_47A690_r5.txt`,
  `list_922EC_r5.txt`.


## Round 7 (2026-12-21 PM, phase 2): ADC/raw-count side closes the open-circuit branch

Offline static only; same image/hash/base (`NNV505100.bin`, base `0x80000`,
`r2=0x848230`, `r13=0x7FFFF0`). This round resolves the Round 6 electrical
question: what raw count an open fuel-temperature sensor produces and which
`-41 C` convention is consistent with the firmware.

### 1. Raw count path and exact range constants (proven)

- `FUN_0044155C` stores `FUN_0041C6AC(0x1A)` into an 8-slot rotating word
  buffer at `r13-0x55A2 = 0x7FAA4E` (`0x44156C..0x441584`: `li r3,0x1A`;
  `bl 0x41C6AC`; `sthx` with `(counter&7)*2`). Slot 6 of that buffer is
  `0x7FAA5A`; slot address is fixed, rotation index lives at `0x7FD54C`.
- `FUN_000922EC` (`0x922EC`) copies `0x7FAA5A` directly to `0x7FA7C2`
  (`lhz` `0x922F8`, `sth` `0x922FC`) with no average, clamp, or scaling, then
  converts through descriptor `PTR_DAT_0040E0D8` and stores the byte at
  `0x7FBEA2` (`0x9230C`).
- QADC init `FUN_0009CBB0` is called with config `DAT_0040ACF0` (`0x1F` = 31
  descriptors, timing byte `0x0A`, entry table `0x40ADD8`). Descriptor index
  `0x1A` (entry 26) is `40 00 00 00 00 00 00 00 00 00 00 00`: QADC unit 1,
  channel code 0x00, no callback. QADC unit bases are `PTR_DAT_0040BCCC` =
  `0x00704800` / `0x00704C00`. FUN_0041C6AC returns the queued 10-bit result
  (or `0xFFFF` if conversion is not valid). Independent 10-bit evidence:
  `FUN_00441764` masks channel `0x17` with `& 0x3FF`; curve domain ends at
  1018; range checker limits are 10-bit-scale values.
- Event `0x3A` range check in `FUN_0047A36C` uses:
  - high limit cal `r2-0x4096` @ `0x84419A` = `0x03F2` = **1010**
    (`lhz` `0x47A3C8`, `cmpw`/`bge` `0x47A3CC/0x47A3D0`);
  - low limit cal `r2-0x4094` @ `0x84419C` = `0x0029` = **41**
    (`lhz` `0x47A3F4`, `cmpw`/`ble` `0x47A3F8/0x47A3FC`);
  - raw `0x7FA7C2` loaded at `0x47A3C4`: `<41` -> type `0x12` (P0182 low,
    immediate); `41..1010` inclusive -> type `0x10` (normal/heal);
    `>1010` -> type `0x11` (P0183 high) only after `0x7FAF78 == 0`.
- Sensor-supply/acquisition gate: `FUN_00441764` reads channel `0x10`,
  compares its scaled value with `0xB3` (set `0x7FBC9D` after 6 samples;
  clear below `0xB2` after 3 samples), and `FUN_004631E0` copies `0x7FBC9D`
  to acquisition enable `0x7FBEC0`. No pull-up enable or resistor value is
  encoded in firmware; the bias network is board/harness level.

### 2. Exact raw-count inverse of the conversion curve

`FUN_00406C80` output `0x86745A`, keys `0x856B34`: exact integer
interpolation (verified in `scan_a60_p2.py`, `scan_a61_p2.py`):

| Pre-FMEM byte | Meaning | Raw ADC count range | Ratio of 1023 | V at 5.0 V ref |
|---:|---|---:|---:|---:|
| `0x0A` (10) | curve high clamp, -133 C SDD scale | **1018..1023** | 0.995..1.000 | 4.98..5.00 |
| `0x5D` (93) | -40.7 C SDD linear | **711..719** | 0.695..0.703 | 3.48..3.51 |
| `0x6B` (107) | -25.1 C SDD linear; -41.1 C offset-first | **587..595** | 0.574..0.582 | 2.87..2.91 |
| `0xBD` (189) | FMEM substitute, 66 C SDD linear | 109..110 | 0.107 | 0.53 |

- Counts `<41` clamp to `0xC8` (200, 78.2 C), not `0x5D`; they set the
  immediate P0182 low branch.
- Counts `1011..1017` still violate the `>1010` monitor and convert to
  bytes `0x16..0x0C`; counts `>=1018` convert to `0x0A`.
- Therefore `0x5D` is a genuine **mid-range** count (711..719), not an
  out-of-range count. `0x0A` is the rail-high result.

### 3. Electrical side: open sensor is high rail, not mid-range

- Curve direction (temperature falls as count rises) requires an NTC from
  the signal pin to ground with a pull-up to the reference: hot NTC = low
  resistance = low voltage/count = hot byte. Unplugging removes the lower
  leg, so the pull-up pulls the ADC input to the high rail.
- SDD DTC `P0183` is "Fuel temperature sensor A circuit high input" /
  "CIRCUIT VOLTAGE ABOVE THRESHOLD" (`PCM021.xml`); `P0182`/`PCM022` is
  "below threshold". Both pinpoints include an open-circuit continuity test
  (`PCM021.xml` step 5, `PCM022.xml`), and the field unplug drive stored
  **P0183** (not P0182). That is the high-voltage/rail fault.
- Firmware thresholds match rail detection: low 41 counts (0.20 V) and
  high 1010 counts (4.94 V at 5 V ref). A second pull-down forming a
  mid-rail divider would park an open input around 587..719 counts, which
  could never reach `>1010` and would make P0183-on-open impossible. The
  workshop wording "ECM has an internal voltage divider" is consistent with
  the pull-up/NTC divider; it does not supply resistor values.
- **Verdict for an open/unplugged sensor (static, high confidence):** raw
  count saturates at the high rail (>=1018, certainly >1010) -> curve
  clamps pre-FMEM `0x7FBEA2 = 0x0A` -> event 0x3A type `0x11` after the
  10000-cycle running countdown + 10 consecutive fault calls -> P0183
  status `0x7FBC51 = 1` -> FMEM flag `0x7FBB7A = 1` -> post-FMEM
  `0x7FBEA3 = 0xBD` (66 C) -> `0x867BB4` partial torque cap (18-57% below
  cold baseline; e.g. 410 vs 500 Nm at 2000 rpm). It is **not** the
  no-FMEM baseline branch.

### 4. The `-41 C` scanner reading is a tool-side artifact

- `0x5D` under the SDD linear converter is `93*1.111111-144 = -40.7 C`.
  But the same owner scanner reported `-41 C` when the raw PCM monitor read
  byte `0x6B=107`: `(107-144)*1.111111 = -41.1 C` (offset applied before
  multiplier; documented in `FUEL-TEMP-SENSOR-READ-2026-12-19.md`). Thus
  `-41 C` does not identify PCM byte `0x5D`.
- For the high-rail branch, DID `0x168E` returns pre-FMEM `0x0A`, which the
  SDD converter maps to `-132.9 C`. A scan tool that rejects/clamps an
  out-of-range temperature to its minimum sentinel (~-40/-41 C) produces
  the observed number without the PCM ever outputting `0x5D`.
- Supporting check: DID `0x168E` is pre-FMEM only; FMEM substitutes only
  post-FMEM `0x7FBEA3`, so the DID remains `0x0A` even while FMEM `0xBD`
  drives the torque cap. No live PCM raw byte `0x5D` during open-circuit
  operation is supported by firmware.

### 5. Final closed loop and limits

- **Closed loop (static):** open sensor -> ADC high rail (1018..1023,
  >1010 fault band) -> pre-FMEM `0x7FBEA2=0x0A` -> delayed P0183 (0x3A/0x11)
  -> FMEM `0x7FBB7A=1` -> post-FMEM `0x7FBEA3=0xBD` (66 C) -> partial
  torque cap 18-57% via `0x867BB4`; no zero-fuel/engine-stop output.
- **Consistency:** P0183 stored during the unplugged drive matches the
  high-rail branch; "no limp" is consistent with a partial 66 C ceiling
  rather than the full-hot column or a full limp mode.
- **Refuted branch:** an in-range `0x5D` (counts 711..719) would require a
  stable mid-rail bias with no P0183; it conflicts with the P0183 high fault
  and rail thresholds.
- **Limits:** external pull-up resistance, reference voltage exact value,
  and physical QADC pin naming are not in firmware; voltage equivalents
  assume 5.0 V and 10-bit full scale. Countdown wall-clock duration was not
  established here. No vehicle, COM port, network, repo, or PCM write used.

### Evidence files added this round

- `laneA\scan_a54_p2.py`..`scan_a62_p2.py`; `p2_dec_9CBEC.c`,
  `p2_dec_47D280.c`, `p2_dec_441764.c`, `p2_dec_9A4C0.c`,
  `p2_dec_99FDC.c`, `p2_dec_41BE80.c`, `p2_dec_41B880.c`,
  `p2_list_47A3C8.txt`, `p2_list_47A3F0.txt`, `p2_list_44156C.txt`.
