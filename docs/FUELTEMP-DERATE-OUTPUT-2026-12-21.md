# Fuel-temperature high-temperature derate output (2026-12-21)

## Scope and source

Offline static analysis only. No vehicle, COM port, network, or PCM write used.
Image: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin`,
base `0x80000`, PowerPC BE, SHA-256
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
RAM base `r13 = 0x7FFFF0`; calibration base `r2 = 0x848230`.
Ghidra project used for lane B: `pcm_relay\ghidra_proj_b`.
Lane B round doc: this file (new). Scripts: `pcm_nnv505100\laneB\th_*.py`;
decompiles: `pcm_nnv505100\laneB\dec_*.c`.

## Direct answer

- **No hot-fuel torque/fuel/rail-setpoint cap was found in NNV505100.**
  The supplied 85 C hypothesis (raw `0xCE`) is **not** a threshold in any
  post-FMEM fuel-temperature consumer decoded this round.
- The only hard high-temperature fuel-temp threshold found is a **status/control
  window veto at raw `0xAA` (44.9 C)** in `FUN_0043C93C` (`0x43C93C`), plus a
  second status window upper bound at raw `0xAF` (50.4 C) in `FUN_00463604`.
  Neither is traced to a torque, fuel-quantity, rail-pressure-target, or PCV/VCV
  cap.
- Three temperature-indexed calibration outputs do exist and are non-zero:
  `d480`, `d514`, `d4fc`. All three **increase** at hot fuel temperature and
  feed rail-valve/PCV-VCV request arithmetic. They are positive corrections,
  not derates.
- The one table that looks like a high-temperature subtraction input
  (`PTR_DAT_0040d5b0`, byte factor multiplied by `d5dc` then subtracted from
  `0x4d0e` in `FUN_0045A3A4`) is **all zero** in this calibration, so the
  subtraction term is always zero.

## Resolved temperature-indexed tables (raw bytes and inputs)

Scaling used for fuel temperature byte: `degC = raw * 1.111111 - 144`.

### `PTR_DAT_0040d480` — additive term in `FUN_00457D24`

- Descriptor at `0x40D480`: output `0x84386E`, axis `0x841003`.
- Axis header `0x0846` (low byte min `0x46` = 70, high byte offset 8).
- Axis keys (raw fuel temp): `0x46, 0x5A, 0x6E, 0x78, 0x82, 0x96, 0xAA, 0xBE`
  = `70, 90, 110, 120, 130, 150, 170, 190`.
- Output words at `0x84386E` (big-endian):
  `0000 0000 0000 0000 0083 0312 072B 0CCD`
  = `0, 0, 0, 0, 131, 786, 1835, 3277`.
- Values: raw `0x5D` (-40.7 C unplugged) = `0`; raw `0xBD` (66 C FMEM
  substitute) = `0x0C84` (3204); raw `0xCE` (85 C) = `0x0CCD` (3277);
  above raw 190 clamps at 3277.
- Use (`FUN_00457D24` lines 64-77): added (saturating `FUN_004078A0`) with
  `d478(0x7FA4AA)`, `d4c4(0x7FA506,0x7FA9AA)`, `d470(0x7FA4AE)` and smoothed
  `0x4DA0`; result stored `0x7FB270` (r13-0x4D80).
- Downstream (`FUN_00457D24` lines 711-733): `0x7FB270` is summed with signed
  trims `0x5B7C`/`0x5B80` (`FUN_00407988`), clamped to
  `[cal r2-0x4070 = 0x28F6 (10486), d468(0x3FBB) = 0xCD8C (52620)]`, and stored
  at `0x5B7E` (`0x7FA472`).
- `FUN_0045710C` (`0x45710C`) consumes `0x5B7E` as the VCV (channel 7) request
  path. Thus hot fuel adds up to `3277` counts to that request (6.2 % of the
  52620 upper clamp; this is an **increase**, not a reduction). Units of the
  `0x4D80`/`0x5B7E` intermediate are not proven.

### `PTR_DAT_0040d514` and `PTR_DAT_0040d4fc` — factors in `FUN_00458FA8`

- Both descriptors share axis `0x841E7F`, header `0x071E` (min `0x1E`=30,
  offset 7), keys `0x1E, 0x32, 0x3C, 0x46, 0x96, 0xAA, 0xBE`
  = `30, 50, 60, 70, 150, 170, 190`.
- `d514` output bytes at `0x842BB7`: `6D 7A 80 80 80 8F AE`
  = `109, 122, 128, 128, 128, 143, 174`.
  At raw `0x5D` = 128 (factor 1.0); raw `0xBD` = 172; raw `0xCE` = 174
  (factor 1.359). Used in `FUN_00458FA8` as
  `0x5B68 = (d53c(0x5B46) * d514(temp)) >> 7`. High temp **increases** this
  intermediate by up to 36 %. Not a derate.
- `d4fc` output bytes at `0x842BA8`: `69 69 69 69 78 7C 80`
  = `105, 105, 105, 105, 120, 124, 128`.
  At raw `0x5D` = 109; raw `0xBD` = 127; raw `0xCE` = 128.
  Used in `FUN_00458FA8` lines 470-479:
  `factor = (cal r2-0x432E = 0x999A) * d4fc(temp) >> 7`, then clamped into
  `0x5B6A` (`0x7FA486`) with lower cal `r2-0x432C = 0x147B` (5243), then
  compared with `0x999A` to set state r13-0x42B4 (`0x7FBD3C`). At raw >=190 the
  factor equals `0x999A`; at cold/unplugged it is `0x82D5` (33485). High temp
  **raises** the clamp/ceiling; not a cap.
- `FUN_0045710C` consumes `0x5B6A` (PCV channel 5 request path) and `0x5B68`
  (when flag `r13-0x4403` is set). No reduction of fuel/torque occurs here.

### Inactive high-temperature-looking path in `FUN_0045A3A4`

- At `0x45A538`: `FUN_00406B40(&PTR_DAT_0040D5B0, temp)`.
  Descriptor `0x40D5B0`: output `0x858282`, axis `0x8573C9`; keys
  `30,70,90,130,140,145,150,170`; output bytes
  `00 00 00 00 00 00 00 00`.
- At `0x45A594`: `FUN_00405DB4(&PTR_DAT_0040D5D0, 0x3FBB, temp)`.
  `d5d0` grid at `0x85866A` has three distinct row values
  `0xD51F (54559)`, `0xE354 (58196)`, `0xF18A (61834)` selected only by the
  x axis `0x3FBB` (keys `8,16,25,47,70,94,109,125`); all 8 fuel-temp columns
  in each row are identical.
- `d5dc(0x3FBB, 0x56D0-0x8000)` is multiplied by `d5b0(temp)` via
  `FUN_00407ED0`; since `d5b0` is zero, the subtraction term `0x4D1C` is zero.
  The clamp `min(0x4D0E, d5d0(0x3FBB))` therefore has no fuel-temperature
  dependence. **Dead end for a high-temp derate** in this calibration.

### `FUN_0043AB5C` tables (anchor verified)

- `PTR_DAT_0040CD94` (`desc 0x40CD94`, out `0x8583E8`, axis `0x857B88`, keys
  `90,100,110,130,150,170`): output words all `0x8000`. Constant.
- `PTR_DAT_0040CDAC` (`desc 0x40CDAC`, out `0x857EBC`, 16-bit-axis keys
  `0x5556,0x6888,...,0xB8E3`): 9 output bytes all `0x00`. Constant.
- `cdc8`/`cdd4` 2-D tables: `cdd4` output starts `0x4000` repeated; `cdc8`
  output words decode as `0x0000` in the sampled window. No high-temp output
  demonstrated.
- Entry condition (decomp `laneA\dec_43AB88.c` line 23): branch selects
  `r13-0x2E73 = 0` / `r13-0x4A90 = 0x4000` when
  `DAT_0085B09B (0x37 = 55) < fuel_temp`, or other disjunction terms.
  Raw `0x5D` (93), `0xBD` (189), and `0xCE` (206) are all above 55, so all take
  this same branch. No 85 C threshold exists here.

## All explicit post-FMEM fuel-temperature thresholds found

| Site / function | Constant / address | Raw | degC (SDD scale) | Role |
|---|---:|---:|---:|---|
| `0x43CDDC` `FUN_0043C93C` | cal `r2-0x415B` @`0x8440D5` | `0x5A` = 90 | -44.0 | lower bound of status window |
| `0x43CDE8` `FUN_0043C93C` | cal `r2-0x415C` @`0x8440D4` | `0xAA` = 170 | 44.9 | **upper bound; temp > 0xAA vetoes 0x7FBF29=0** |
| `0x463608` `FUN_00463604` | `DAT_0085B099` / `DAT_0085B098` | `0x46`=70 / `0xAF`=175 | -66.2 / 50.4 | status bit `0x7FBF42` requires `0x46 < temp < 0xAF` |
| `0x4354DE` `FUN_0043542C` | `DAT_0085B09E` @`0x85B09E` | `0x82`=130 | 0.4 | enables flag r13-0x421C (`0x7FBDD4`) when `temp > 0x82`; not a torque cap |
| `0x457734` `FUN_00457648` | cal `r2-0x4157` @`0x8440D9` | `0x50`=80 | -55.1 | cold qualifier: `temp > 0x50` needed for `bVar2`; not high-temp derate |
| `0x81998` / `0x819F8` | cal `r2-0x4158` @`0x8440D8` | `0x20`=32 | -108.4 | low-temperature validity/status condition |
| `0x47CB28` `FUN_0047CB04` | `DAT_00867F63` @`0x867F63` | `0x5A`=90 | -44.0 | correction enabled when temp > 0x5A; not high temp |

**No compare against `0xCE` (206, 85 C), `0xDC` (100 C), or any other hot-fuel
cut threshold was found in the decoded post-FMEM consumers.**

## Unplug / limp question

- **Proven difference at the 44.9 C veto:** unplugged observed raw `0x5D` (93)
  lies inside `[0x5A, 0xAA]`, so it does **not** trip the upper-temperature
  veto in `FUN_0043C93C`. Connected hot fuel (raw `~0xCE..0xE8`, 85..114 C)
  and the FMEM substitute `0xBD` (189, 66 C) are above `0xAA` and **do** clear
  `0x7FBF29` (r13-0x40C7) to zero.
- That veto feeds status/mode selection (`0x7FBF29` -> `0x7FBF24` ->
  `0x7FBEC9`); this round found no proven edge from that state to a torque,
  fuel-quantity, rail-pressure-target, or PCV/VCV cap.
- The only hot-fuel calibration outputs that reach the PCV/VCV request stage
  (`d480` additive to the VCV/5B7E path; `d514`, `d4fc` in the PCV/5B6A path)
  all **raise** their intermediate values with temperature. They cannot
  produce a hot-temperature "derate" cap in this calibration.
- **Conclusion:** static evidence does not support an 85 C high-temperature
  derate producing full limp. It does prove a 44.9 C status-window veto that
  connected hot fuel trips and unplugged -41 C does not. Whether the status
  change contributes to the observed limp remains unproven; the unplugged
  reading is also not trustworthy hot-fuel protection.

## Evidence limits / next

- Table decoding helpers were ported from Ghidra decompiles (`FUN_00406B40`,
  `FUN_00406DC0`, `FUN_00406F00`, `FUN_00405DB4`, `FUN_0040608C`) and verified
  against raw bytes; exact interpolation rounding for non-key raw values is
  approximated to +/-1 count.
- `0x3FBB` selector identity and units of `0x4D80`/`0x5B7E`/`0x5B46` are
  unresolved. `FUN_0043C93C` status-to-mode consequences remain as previously
  bounded in `FUELTEMP-UNPLUG-LIMP-MECHANISM-2026-12-21.md`.
- Next useful step: trace consumers of `0x7FBF42` (r13-0x40AE) and the status
  bit from `FUN_0043C93C` into mode `0x7FBEC9`; resolve `0x3FBB` source; do not
  re-open the `0x7FB3C6/0x7FB3D2` array dead end.

## 2026-12-21 round 2: high-temperature torque limit map found (`0x867BB4`)

**Correction/extension to the round-1 answer.** A real high-fuel-temperature
derate output exists in NNV505100. It is a continuous torque-limit cap, not
only a status bit. Round 1 did not decode this path.

### Proven data-flow chain

1. `FUN_0047CAC4` @ `0x47CAC4` (`laneB\dec_47cb04.c`) computes a signed
   torque-like limit into RAM `0x7FA520` (`r13-0x5AD0`). Store: `0x47CB70`.
   - Gate: if RAM `0x7FBBEF`/`0x7FBBF0` (`r13-0x4401/-0x4400`) are both zero,
     it writes `0x7FFF` (non-binding). Otherwise it evaluates the map.
   - X-index: `FUN_00406920(&PTR_DAT_008566AA, *(u16 *)(r13-0x5646))`.
     `0x7FA9AA` is the heavily used engine-speed/rpm variable (DID `0x128C`).
   - Y-index: `FUN_00406840(&DAT_00856852, *(u8 *)(r13-0x414D))`; this is the
     post-FMEM fuel-temperature byte `0x7FBEA3`.
   - Output lookup: `FUN_00406554(&DAT_00867BB4)` at `0x47CB14`; result minus
     `0x8000` is stored at `0x7FA520`.
   - Extra warm-fuel branch `if temp > 0x5A`: evaluates byte table
     `0x85C3B8` via axis `0x856BBB` and multiplies the limit by
     `(byte << 2) >> 8`. In this calibration all 12 output bytes of `0x85C3B8`
     are `0x40`, so the factor is exactly `0x100` = identity.
2. `FUN_004604A8` @ `0x4604A8` (`laneB\dec_460a1c.c`) reads `0x7FA520`
   with `lha` at `0x460A1C` and min-selects it with the other limit candidates
   (`FUN_00408E68` = signed min, `laneB\dec_408e68.c`). It stores the minimum
   at `0x7FA4F8` (`r13-0x5AF8`) at `0x460A98` (with a floor of 0).
3. `FUN_0043F900` @ `0x43F900` (`laneB\dec_43fba8.c`) consumes `0x7FA4F8`
   at `0x43FAAC`, `0x43FC40`, and `0x43FE2C`. At lines 179-184 it computes
   `0x7FA938` (`r13-0x56B8`) as `min(0x40D06C(rpm), 0x489E + 0x7FA4F8)`;
   stores are at `0x43FE48`/`0x43FE50`.
4. `FUN_0043F08C` @ `0x43F08C` (`laneB\dec_43f1f4.c`) caps the torque
   request at `0x7FA920` (`r13-0x56D0`, store `0x43F1F4`): its min-select
   includes `((0x40D024(rpm) - 0x8000) + 0x7FA938)`. Table `0x40D024` is
   exactly `0x8000` at all six keys, so this path is simply `0x7FA938`.
   Thus the high-temp-limited variable directly caps the torque request.
5. `0x7FA920` is consumed as the torque input to torque-to-fuel/injection
   maps, e.g. `FUN_00459D70` (`laneB\dec_459d70.c`, read at `0x459DAC`,
   inputs to lookups at `0x459E..`). `FUN_0047BA60` also uses
   `0x56D0*255/0x56B8` as a load-percent ratio. No direct rail-setpoint or
   PCV/VCV-override edge was proven in this round; the proven cap is on the
   torque-request/limit path that feeds fuel conversion.

### The actual map (`0x867BB4`)

- X axis `0x8566AA`: `u16` count 16, keys
  `500, 600, 800, 1000, 1250, 1500, 1750, 1900, 2000, 2250, 2500, 3000,
  3500, 4000, 4250, 4700` (rpm).
- Y axis `0x856852`: `u8` count/stride 16, keys
  `0x32,0x82,0x87,0xB2,0xB4,0xB6,0xB7,0xB8,0xB9,0xBA,0xBB,0xBC,
  0xBD,0xBE,0xBF,0xC0` = raw `50, 130, 135, 178..192` fuel-temp byte.
  Under the SDD scale, raw `50..192` is `-88.4 C .. +69.3 C`.
- Output grid `0x867BB4`: 16 x 16 big-endian `u16` words; zero-torque centre
  is `0x8000`. Decoder: `laneB\th_map_high.py`.
- Raw grid is monotone non-increasing in temperature and clamps above raw
  `0xC0` (192).

Representative signed outputs (`map_word - 0x8000`, raw counts):

| rpm | raw `0x5D` (-40.7 C, unplugged) | raw `0xBD` (189, 66 C FMEM) | raw `0xCE` (206, 85 C) | hot drop vs baseline |
|---:|---:|---:|---:|---:|
| 500 | 17600 | 9600 | 7040 | -60.0% |
| 600 | 17600 | 7520 | 4960 | -71.8% |
| 800 | 17600 | 8000 | 5440 | -69.1% |
| 1000 | 17600 | 8320 | 4480 | -74.5% |
| 1250 | 17600 | 11040 | 4640 | -73.6% |
| 1500 | 15040 | 11200 | 8320 | -44.7% |
| 2000 | 16000 | 13120 | 10240 | -36.0% |
| 2500 | 16352 | 13472 | 10592 | -35.2% |
| 3000 | 16000 | 13120 | 10240 | -36.0% |
| 4000 | 13920 | 11040 | 8160 | -41.4% |
| 4700 | 12480 | 9600 | 6720 | -46.2% |

At raw `0xBB` (187, ~63.8 C) the higher-rpm rows begin stepping down; raw
`0xC0` (192, ~69.3 C) and hotter clamp to the lowest column. Raw `0xCE`
(206, 85 C) and the observed hot-sensor range 90-114 C therefore all get the
**full** hot column. Rows 500-1250 rpm also have a first large step between
raw keys `130` and `135` (0.4 C to 6.0 C); rows 1500+ remain at baseline
through raw `186` (62.7 C). This is a 2-D map, not a single 85 C switch.

### Unplugged versus connected causality

- Unplugged observed post-FMEM byte `0x5D` lies in the map's first interval
  (`0x32..0x82`); all rows have identical baseline values at both keys, so the
  map applies **no high-temperature derate**.
- Connected hot fuel raw `>= 0xCE` clamps at the map's `0xC0` last column and
  applies the full reduction (36% at 2000 rpm; ~60-75% at 500-1250 rpm).
- FMEM substitute `0xBD` lies on the steep 189-192 region: partial cap at
  higher rpm (e.g. 18% at 2000 rpm) but already past the low-rpm first step
  (e.g. 57% reduction at 600 rpm). If FMEM actually substitutes `0xBD`, the
  unplugged no-limp observation requires the post-FMEM byte to be interpreted
  carefully; the observed `-41 C`/`0x5D` case is the truly non-derated case.
- This mechanism can produce limp-like loss of torque/fuel and explains why a
  hot connected sensor is much worse than an unplugged `-41 C` reading. It is
  a continuous torque limit, not a discrete `limp` flag; whether it is the
  only cause of the observed full limp still depends on the other limits
  min-selected at `0x460A98` and the P0087 path.

### Dead ends confirmed this round

- `0x40D6D8` (used in `FUN_0045FE04` and min-selected into `0x7FA4F6`) is a
  constant 6 x 4 grid of `0x3F7A` (16250); it has no temperature dependence.
- `0x40D074`/`0x40D080` in `FUN_0043F900` evaluate to zero in this image, and
  their `0x80 - d044 + d074+d080` arithmetic cancels to neutral `0x80`.
  They are not the temperature derate.
- `FUN_00476014` uses temp map `0x40DF48` (+9187..12657 rising with temp) as
  a feedback setpoint term; not a torque/fuel cap by itself.

## 2026-12-21 round 3: gate semantics and normal-running availability

Round 2 left one key uncertainty: `FUN_0047CAC4` returns `0x7FFF` when both
gate bytes `0x7FBBEF` (`r13-0x4401`) and `0x7FBBF0` (`r13-0x4400`) are zero.
This round proves that those gates are **not** a rare fault or redline-only
condition. They are the drive/overrun state bits of a normal engine-state
machine, so the hot-fuel torque map is enabled during normal running above
idle.

### Gate state machine `FUN_0042A0E4` @ `0x42A0E4` (`laneB\dec_42a0e4.c`)

- Initialisation `0x88D30`-`0x88D54` sets state byte `0x7FBBF4`
  (`r13-0x43FC`) = 1 and clears both gates. State 1 leaves to state 2 when
  rpm `0x7FA9AA` >= calibration `r2-0x4362` @ `0x843ECE` = `0x001E` (30).
- In state 2 the rpm threshold comes from `PTR_DAT_0040BE18` indexed by the
  byte at `0x7FBE92` (`r13-0x415E`, post-substitution temperature byte written
  by `FUN_00092174`). Descriptor `0x40BE18`: output words at `0x84321A`, axis
  `0x840F81`, keys `20,30,40,50,60,70,90,110`. Output words:
  `0x03B6,0x03B6,0x0352,0x0320,0x02EE,0x02BC,0x02A3,0x028A` =
  **950,950,850,800,750,700,675,650 rpm**.
- State 4/8 selection uses `PTR_DAT_0040BE20` output at `0x84379C`, axis
  `0x840B9A` keys `650,800,1000,1350` rpm. Output minus `0x8000` =
  **2876, 899, 592, 316** signed counts. `0x7FA93E` (`r13-0x56B2`, the
  torque-demand-like value also differenced against torque limit `0x7FA4F8`
  in `FUN_0043F900`) is compared with this small rpm-dependent threshold
  (`bVar1 = threshold < demand`):
  - demand <= threshold -> state 4 -> **gate A `0x7FBBEF = 1`**
    (`dec_42a0e4.c` lines 40-48).
  - demand > threshold -> state 8 -> **gate B `0x7FBBF0 = 1`**
    (lines 50-58).
  - state 4 <-> 8 swaps the two gates as demand crosses the threshold
    (lines 76-82 and 109-115).
- States 4 and 8 leave back to state 2 only when rpm < calibration
  `r2-0x4382` @ `0x843EAE` = `0x00C8` (200 rpm). That gives hysteresis from
  ~650-950 rpm down to 200 rpm.
- **Consequence (proven from code + tables):** after the first start crossing
  ~650 rpm (warm) / 950 rpm (cold), one of the two gates stays set until rpm
  falls below 200 (stall). During normal driving, states 4/8 therefore keep
  `FUN_0047CAC4` and `FUN_004604A8` in their non-disabled branch. Both gates
  zero only during crank/idle-below-threshold, where `0x7FA520` and `0x7FA4F8`
  are set to non-binding `0x7FFF`.
- In `FUN_004604A8`, the temp-limited value `0x7FA520` is min-selected at
  line 166 only in the main branch; if the line-156 conditions take the
  alternative branch, the limit is replaced by constant `PTR_DAT_0040D758`
  output `0x21C0` (minus `0x8000` = 8640). So the temp cap is active in the
  normal running min-select, not in the fallback branch.

### Re-based hot-temperature derate quantification

Normal warm fuel versus full hot column (raw `>= 0xC0`, clamps; includes
85 C raw `0xCE` and 90-114 C raw `0xD2..0xE8`), values in signed counts and
percent reduction relative to **normal warm** raw `0xB2` (53.8 C):

| rpm | warm raw `0xB2` | FMEM subst raw `0xBD` | hot raw `>=0xC0` | hot vs warm |
|---:|---:|---:|---:|---:|
| 500 | 9600 | 9600 | 7040 | -26.7% |
| 600 | 7520 | 7520 | 4960 | -34.0% |
| 800 | 8000 | 8000 | 5440 | -32.0% |
| 1000 | 9600 | 8320 | 4480 | -53.3% |
| 1250 | 11040 | 11040 | 4640 | -58.0% |
| 1500 | 15040 | 11200 | 8320 | -44.7% |
| 2000 | 16000 | 13120 | 10240 | -36.0% |
| 2500 | 16352 | 13472 | 10592 | -35.2% |
| 3000 | 16000 | 13120 | 10240 | -36.0% |
| 4000 | 13920 | 11040 | 8160 | -41.4% |
| 4700 | 12480 | 9600 | 6720 | -46.2% |

- The steep low-rpm first step is at raw key `0x87` (135 = 6.0 C): rows
  500-1250 already drop from 17600 to 7520-11040 at only 6 C. Rows
  1500-4250 stay at baseline through raw `0xB9` (185, 61.6 C), then ramp
  down to the raw `0xC0` (192, 69.3 C) hot column.
- **FMEM substitute `0xBD` (66 C, raw 189) versus normal warm `0xB2`:** no
  reduction at 500-800/1250 rpm, only 13.3% at 1000 rpm, and 12.6-25.5% at
  1500-4700 rpm. This is a moderate cap, not full limp. If an unplugged
  sensor lands on the FMEM substitute `0xBD`, the map still does not impose
  the full hot column. If it lands on observed raw `0x5D` (-40.7 C), the map
  uses the baseline cold column (17600 at 500-1250, 15040-16352 at
  1500-4700): no temperature derate at all.
- Connected hot fuel (90-114 C) is clamped at raw `0xC0` and takes the full
  hot column: 32-58% further torque-limit reduction than normal warm fuel,
  with strongest cuts at 1000-1250 rpm and 1500 rpm. This is a plausible
  cause of the strong loss-of-power/limp feel on a hot connected sensor, and
  is absent for unplugged readings. It is a continuous torque-request cap,
  not a discrete limp flag; whether it alone explains every observed limp
  still also depends on the other min-selected limits and the P0087 reaction.

### Round 3 caveats

- `0x7FBE92` is proven as the byte indexed by the gate threshold table and is
  written by `FUN_00092174`; calling it coolant temperature is inferred from
  its 20-110 key range and is not required for the gate proof.
- Exact addresses of the gate stores are in `dec_42a0e4.c`; the gate reads at
  `0x47CAD4`/`0x47CAE0` and `0x4604B8`/`0x4604C4` match the round-2 chain.
- Scripts added this round: `laneB\gate_scan.py`, `laneB\inspect_gate.py`,
  `laneB\callers_gate.py`, `laneB\maps_candidates.py`, `laneB\dec_42a0e4.c`,
  `laneB\dec_406dc0.c`.

### Next useful step

Evaluate the other min-select candidates at `0x460A98` (`0x4C84..0x4C98`) at
representative hot/cold operating points to prove whether `0x5AD0` is the
binding minimum when driving, and trace `0x56D0` through `FUN_00459D70`
(torque-to-fuel map) to any rail-pressure target path. Physical torque units
(Nm) for signed counts remain unresolved; use raw counts and percentages.

## 2026-12-21 round 3: physical units, exact cap, and unplug verdict

Offline static analysis only. Image/hash unchanged
(`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`).
New verification scripts: `laneB\th_verify.py`, `th_desc.py`,
`scan_qty.py`, `scan_56b2.py`, `scan_56c4.py`, `scan_fmemflags.py`.

### Physical unit of the cap: Nm, 0x8000 offset, 1/32 Nm LSB

- Descriptor scan (`th_desc.py`) finds RAM `0x7FA920` = DID `0x12C1`
  (descriptor rows at `0xAE13C` and `0xAE6F4`, length 2).
- SDD `Unqualified DID Formatting.xml` line 1723 names DID `0x12C1`
  **"Indicated engine torque set point"** and uses converter
  `CVT_N_OFF_1024M_RES_0PT03125.xml`: multiplier `0.03125`, offset
  `-32768`. Thus:
  `Nm = raw*0.03125 - 1024 = (raw - 0x8000)/32`.
- Cross-checks: DID `0x12BF` -> `0x7FA93C` is **"Driver requested
  torque"** with the same converter; DID `0x1246` -> `0x7FA776` is
  **"Throttle pedal angle"** (corrects earlier "unlabeled torque byte"
  wording in `P0087-TORQUE-REACTION-2026-12-21.md`).
- Therefore the map output at `0x7FA520` is a signed torque ceiling in
  Nm (relative to `0x8000`), not an arbitrary status value.

### Map `0x867BB4` in Nm

Axis keys are unchanged: rpm `[500..4700]`; fuel-temp raw keys
`[50,130,135,178,180,182,183,184,185,186,187,188,189,190,191,192]`.
Physical output `(word - 0x8000)/32` Nm:

| rpm | raw `0x5D` -41C | raw `0xBD` 66C FMEM | raw `0xCE` 85C | hot drop vs cold |
|---:|---:|---:|---:|---:|
| 500 | 550 | 300 | 220 | 60.0% |
| 600 | 550 | 235 | 155 | 71.8% |
| 800 | 550 | 250 | 170 | 69.1% |
| 1000 | 550 | 260 | 140 | 74.5% |
| 1250 | 550 | 265 | 145 | 73.6% |
| 1500 | 470 | 350 | 260 | 44.7% |
| 1750 | 495 | 405 | 315 | 36.4% |
| 1900 | 495 | 405 | 315 | 36.4% |
| 2000 | 500 | 410 | 320 | 36.0% |
| 2250 | 500 | 410 | 320 | 36.0% |
| 2500 | 511 | 421 | 331 | 35.2% |
| 3000 | 500 | 410 | 320 | 36.0% |
| 3500 | 475 | 415 | 325 | 31.6% |
| 4000 | 435 | 345 | 255 | 41.4% |
| 4250 | 390 | 300 | 210 | 46.2% |
| 4700 | 390 | 300 | 210 | 46.2% |

Exact onset/drop structure from `th_verify.py`:
- rpm 500-1250: first step between raw `0x82` (0.4 C) and `0x87`
  (6.0 C); baseline 550 Nm -> intermediate 300/235/250/300/345 Nm.
- rpm 1500: starts falling at raw `0xBA` (186, 62.7 C).
- rpm 1750-3000, 4000-4700: starts falling at raw `0xBB` (187, 63.8 C).
- rpm 3500: starts falling at raw `0xBC` (188, 64.9 C).
- All rows reach the full-hot column by raw `0xC0` (192, 69.3 C) and
  clamp above it. Raw `0xCE` (206, 85 C) and the observed connected
  hot range 90-114 C (raw ~`0xD2..0xE8`) all use the full-hot column.
- The warm-fuel multiplier branch in `FUN_0047CAC4` is identity in this
  calibration: all 12 bytes of `0x85C3B8` are `0x40` (`(0x40<<2) =
  0x100` scale), verified by `th_verify.py`. It does not weaken the map.
- **There is no 85 C threshold.** 85 C is simply beyond the 69.3 C
  saturation point. The map starts limiting high-rpm torque at about
  63-65 C and low-rpm torque at 6 C.

### Effective cap path, including the 0x489E term

- `FUN_0047CAC4` writes signed map result to `0x7FA520`; active only
  while run-state flags `0x7FBBEF` or `0x7FBBF0` are nonzero, otherwise
  writes `0x7FFF` (non-binding).
- `FUN_004604A8` min-selects `0x7FA520` at `0x460A1C` with the other
  limit candidates and stores `0x7FA4F8` at `0x460A98` (clamped >=0).
- **Refinement to round 2:** in `FUN_0043F900`, table `PTR_DAT_0040D06C`
  is constant `0x4880` (18560 counts = 580 Nm equivalent), not `0x7FFF`.
  Lines 177-184 compute
  `0x7FA938 = 0x56B8 = min(0x4880, 0x489E + 0x7FA4F8)`.
  `0x489E` is a non-negative add-back computed at lines 71-104 from
  `max(0, 0x56B2 - 0x7FA4F8)` and other factors. `0x56B2` is
  `max(0, 0x56B4 - 0x56C4)` (`FUN_00465E90`), where `0x56B4`/`0x7FA93C`
  is DID `0x12BF` "Driver requested torque". The exact maximum of
  `0x489E` and the meaning of `0x56C4` remain unresolved; it can only
  raise the limit above `0x7FA4F8`, bounded by `0x4880`.
  If `0x489E == 0`, the hot ceiling equals the map value above exactly.
  If nonzero, the map ceiling is a floor on the cap and up to 18560
  counts can be restored; this must be resolved in the next round before
  claiming the exact steady-state cap.
- Calibration enables confirm both min inputs are active:
  `r2-0x3E6C` (`0x8443C4`) = 1 and `r2-0x3E6B` (`0x8443C5`) = 1.
  `FUN_0043F08C` applies `d024(rpm)` (constant `0x8000` at all six keys)
  plus `0x56B8` at line 50 and stores final `0x7FA920` at `0x43F1F4`.
- Downstream: `0x7FA920` is the working torque input for
  `FUN_00459D70` (lha at `0x459DAC`, maps at `0x459E..`, output
  `0x7FA4A0`) and is read by the injection-quantity routines
  `FUN_00432910` (e.g. `0x432A28`, `0x432B74`). `0x7FA4A0` feeds the
  `FUN_0045A114`/`FUN_0045A3A4` limit chain that writes
  `0x7FA4A6/4A8/4AA`, known inputs to the rail-pressure/valve functions
  `FUN_00457D24`/`FUN_00458FA8`. So the cap affects torque, then fuel
  conversion; it is **not** a direct PCV/VCV override or direct rail
  setpoint write.

### Answer: can this produce the connected-hot limp vs unplugged no-limp?

- **Proven:** a real high-temperature torque-setpoint derate exists. At
  full hot (raw >= `0xC0`, all connected 85-114 C cases) it caps the
  indicated torque setpoint to 140-331 Nm depending on rpm, versus the
  435-550 Nm cold baseline: roughly 36% cut at 1750-3000 rpm, 41-46% at
  4000-4700 rpm, and 60-75% at 500-1250 rpm (before any `0x489E`
  add-back). This is substantial enough to cause a limp-like power loss
  under load, especially from low rpm.
- **Unplugged:** live DID `0x168E` is pre-FMEM `0x7FBEA2`; raw `0x5D`
  (-41 C) sits in the baseline interval (no map derate). If FMEM flag
  `0x7FBB7A` is set, post-FMEM `0x7FBEA3` substitutes `0xBD` (66 C),
  which gives only the intermediate column: 410 Nm at 2000 rpm (18%
  cut, not 36%), 300 Nm at 500 rpm, 300 Nm at 4700 rpm. Either way,
  unplugged is strictly less limited than a connected hot sensor, which
  is consistent with the 3 h loaded unplugged drive not limping.
- **Not proven / limits:** this map is not a zero-fuel, engine-stop, or
  discrete "full limp" flag. It does not by itself explain the P0087
  rail-pressure collapse to ~281 bar, and no direct edge from it to the
  P0087/P2290 trigger or PCV/VCV override was found. It could reduce
  fuel demand and thereby rail-pressure setpoint indirectly. Whether
  the connected-hot limp was dominated by this torque cap, by P0087
  reaction, or by another min-selected limit remains unresolved.
- Safety: unplugging only hides the hot-fuel torque derate; it removes
  real temperature feedback and is not a fix. Restore the sensor.

### Next concrete step

Resolve `0x56C4` writer / `0x489E` add-back magnitude at hot operating
points (does driver excess torque cancel the map cap during a pedal
demand?), then check `FUN_0047A36C` flags that set FMEM `0x7FBB7A` to
confirm whether an open fuel-temp sensor actually substitutes `0xBD`.


## 2026-12-21 Lane B round 3: gate, FMEM branch, and output magnitude

All statements below are offline static evidence from the same image/hash.
New scripts: `laneB\scan_th3.py`, `scan_th3b.py`, `scan_th3c.py`,
`scan_th3d.py`. New decompiles: `dec_42a260.c`, `dec_47d2cc.c`,
`dec_462078.c`, `dec_43f050.c`, `dec_47a540.c`, `dec_47a638.c`,
`dec_47a204.c`, `dec_088010.c`, `dec_087fd0.c`, `dec_47da78.c`,
`dec_432910_th3.c`.

### 1. Gate and execution path verified

- The high-temperature map `FUN_0047CAC4` is still gated by `0x7FBBEF` /
  `0x7FBBF0` (`r13-0x4401/-0x4400`). Both are written in the start/run state
  machine `FUN_0042A0E4`:
  - state `4` sets `0x7FBBEF = 1` at `0x42A260`; state `2` clears it;
  - state `8` sets `0x7FBBF0 = 1` at `0x42A2C8`; state `2` clears it.
  These are mutually exclusive engine-state flags, not temperature flags.
  Both zero forces the map output to `0x7FFF` (non-binding); once the engine
  state machine enters state 4 or 8 the map is evaluated.
- Callers confirmed: `FUN_0047D274` calls `FUN_0047CAC4` at `0x47D2CC` every
  main-task pass after the other 0x47xxxx calculations; `FUN_0043F018` calls
  `FUN_0043F900` (`0x43F050`); `FUN_004604A8` is called inside `FUN_00461EC0`
  (`0x462078`). No temperature dependence was found in the gate itself.
- `FUN_0043F08C` min-select calibration gates were checked in the image:
  `r2-0x3E6C` (`0x8443C4`) = `1` and `r2-0x3E6B` (`0x8443C5`) = `1`, so both
  limit branches are active. `PTR_DAT_0040D024` (used at `0x43F16C`) is
  `0x8000` at all keys, so its offset is zero. `r2-0x3ED1` (`0x84435F`) = `0`,
  so `FUN_00459D70` takes the `0x7FA920` (`r13-0x56D0`) input, not the
  alternate `r13-0x56A4` input.
- The `0x7FA920` output is stored at `0x43F1F4` from
  `min(max(0, 0x7FA958 + 0x7FB744), 0x7FA938, 0x7FA910)` in `FUN_0043F08C`.
  `0x7FA938` is `min(LUT 0x40D06C(rpm), add(0x7FB752, 0x7FA4F8))`; the
  `0x40D06C` output is `0x8048` (32840) at the checked keys, so it does not
  bind against the 4480..10592 temperature limit. `0x7FA4F8` is the min-selected
  limit from `FUN_004604A8` (`lha 0x7FA520` at `0x460A1C`, store at `0x460A98`).
  Thus the temperature cap enters `0x7FA920` through the proven
  `0x7FA520 -> 0x7FA4F8 -> 0x7FA938 -> 0x7FA920` path. The additive term
  `0x7FB752` is state-dependent and its sign/units remain unproven; it does not
  remove the proven temperature input edge.

### 2. Physical scale and exact activation of map `0x867BB4`

- Fuel-temperature byte scaling used for labels:
  `degC = raw * 1.111111 - 144`.
- Raw axis keys (16): `0x32,0x82,0x87,0xB2,0xB4..0xC0` =
  `50,130,135,178,180,182,183,184,185,186,187,188,189,190,191,192`.
  Raw `0xC0` = **69.3 C**; any hotter reading clamps to the last column.
- There is **no single 85 C threshold**. The map is a 2-D rpm x fuel-temp
  table; its hot ramp differs by rpm:
  - rpm 1500-4700: baseline through raw `0xB9` (61.6 C), linear fall over
    `0xBA..0xC0` (62.7..69.3 C), then flat hot column for `>=0xC0`.
  - rpm 1250: baseline through `0xBB` (63.8 C), fall over `0xBC..0xC0`.
  - rpm 1000: baseline through `0xBC` (64.9 C), fall over `0xBD..0xC0`.
  - rpm 500-800: baseline through `0xBE` (67.1 C), fall over `0xBF..0xC0`.
  - Low-rpm rows also have a separate earlier step at raw `0x87` (6.0 C):
    baseline 17600 drops to 9600 (500), 7520 (600), 8000 (800), 9600 (1000),
    11040 (1250) counts. This is below the hot range and does not affect the
    hot-sensor conclusion except to make low-rpm limits smaller still.
- Representative signed map outputs (`word - 0x8000`, counts above zero):

| rpm | unplugged raw `0x5D` | FMEM raw `0xBD` (66 C) | hot raw `>=0xC0` (69.3 C+) | hot vs unplugged |
|---:|---:|---:|---:|---:|
| 500 | 17600 | 9600 | 7040 | -60.0% |
| 1000 | 17600 | 8320 | 4480 | -74.5% |
| 1250 | 17600 | 11040 | 4640 | -73.6% |
| 1500 | 15040 | 11200 | 8320 | -44.7% |
| 2000 | 16000 | 13120 | 10240 | -36.0% |
| 2500 | 16352 | 13472 | 10592 | -35.2% |
| 3000 | 16000 | 13120 | 10240 | -36.0% |
| 4000 | 13920 | 11040 | 8160 | -41.4% |
| 4700 | 12480 | 9600 | 6720 | -46.2% |

- Connected hot fuel (90-114 C -> raw `~0xCE..0xE8`) and raw `0xCE` (85 C)
  all clamp to the same **full hot column**. The map does not set a status
  bit; it directly produces a continuous torque-limit value.

### 3. FMEM / unplugged nuance (important correction)

- DID `0x168E` maps to **pre-FMEM** byte `0x7FBEA2`. The observed `-41 C`
  (`raw ~0x5D`) only proves the pre-FMEM value; it does not by itself prove
  the post-FMEM byte `0x7FBEA3` read by `FUN_0047CAC4`.
- `FUN_0047DA78` (`dec_47dac4.c`) sets `0x7FBEA3 = 0x7FBEA2` when flag
  `0x7FBB7A` is zero, and `0x7FBEA3 = 0xBD` (66 C) when the flag is nonzero.
- `FUN_0047A36C` writes `0x7FBB7A` (`0x47A540`):
  `1` if any of `0x7FBC51`, `0x7FBC52`, `0x7FBB7C` is nonzero, else `0`.
  - Event table entries point `0x7FBC51` at event `0x3A` (`0x40FF3C`, data
    `0x8685F4` leading `01 83 01 82`), `0x7FBC52` at event `0x3B`
    (`0x40FF50`, data `0x86860E` leading `01 84`), and event `0xD5`
    (`0x410B58`, data `0x8695B2` leading `01 81`) is used by `FUN_0047A558`
    whose return status is stored in `0x7FBB7C` at `0x47A73C`.
  - Those `01 81/82/83/84` payloads are consistent with P0181-P0184
    fuel-temperature sensor circuit DTCs (inferred from payload bytes, not
    confirmed by DTC decode). If an unplugged sensor sets one of these events,
    `0x7FBB7A` becomes nonzero and the map sees `0xBD` (66 C), not `0x5D`.
- Therefore the unplugged case has two static branches:
  1. **FMEM flag clear** (or post-FMEM not substituted): post-FMEM `0x5D`
     (-40.7 C) -> map baseline; **no high-temperature torque derate**.
  2. **FMEM flag set**: post-FMEM `0xBD` (66 C) -> **partial derate**
     (e.g. 18% at 2000 rpm, 45-53% at 500-1000 rpm), but not the full hot
     column (36% at 2000 rpm, 60-74% at 500-1250 rpm).
  Static analysis cannot prove which branch occurred on the car; the scanner
  reading alone does not settle it. Either branch makes a hot connected sensor
  more severe than an unplugged sensor. The no-limp 3 h drive is consistent
  with branch 1, or with branch 2 if the partial 66 C cap was below notice at
  cruise demand.

### 4. Output consumers and "full limp" assessment

- `0x7FA920` is the torque-request/limit variable exported by DID `0x12C1`
  (descriptor rows `0xAE13C`/`0xAE6F4`: DID `0x12C1` -> RAM `0x7FA920`,
  length 2). It is consumed by `FUN_00459D70` at `0x459DAC` as the torque-axis
  input to its 2-D torque/fuel maps; `FUN_00459D70` feeds `0x7FA4A0`.
  `0x7FA4A0` feeds `FUN_0045A114`, which writes `0x7FA4A4`/`0x7FA4AA`;
  `FUN_0045A3A4` writes `0x7FA4AA` (`0x5B46`). `FUN_0047BA60` also computes
  `0x7FA920 * 255 / 0x7FA938` as a load ratio.
- `0x7FA4AA` is an input to the rail-target calculation `FUN_00457D24`
  (`0x457D24`, line 62 via `PTR_DAT_0040D478`), but table `0x84385C` for
  `0x40D478` is all zero in this calibration. No proven non-zero path from
  the temperature cap through `0x7FA4AA` to rail setpoint or PCV/VCV was
  found. The known PCV/VCV override selectors `0x7F8A42/0x7F8A46` remain
  unreached by this temperature path.
- The hot column leaves a non-zero torque request limit of 4480..10592 counts
  (25-60% of the cold baseline, depending on rpm). It cannot command zero
  fuel/torque or engine stop by itself. It is a real severe torque cap and
  can produce limp-like power loss when driver demand exceeds it, but static
  evidence does not prove it alone produces a zero-power "full limp"; that
  still depends on driver demand, the other limits in the `0x460A98`
  min-select, and the separate P0087 rail-pressure reaction path.

### Round 3 limits / next

- Open question for bench/car (not statically resolvable here): does an open
  fuel-temperature sensor set event `0x3A/0x3B/0xD5` and thus `0x7FBB7A`?
- Static next step: resolve typical value/sign of `0x7FB752`
  (`r13-0x489E`) to tighten the `0x7FA938` offset, and trace whether
  `0x7FA4A0`/`0x7FA4AA` has any non-zero calibration path to rail setpoint or
  total fuel quantity. No vehicle, network, COM port, or write used.

## 2026-12-21 Lane B round 4: add-back resolved, rail-valve selector correction

Offline static only; same image/hash/base, `r2=0x848230`, `r13=0x7FFFF0`.
New verification scripts: `laneB\round4_check.py`, `dis_writer_start.py`,
`dis_459d70.py`, `find_r2.py`.

### 1. `0x7FB752` add-back (`r13-0x489E`) is zero in this calibration

- `FUN_0043F900` (`dec_43fba8.c`) computes the add-back from two 2-D byte
  lookups:
  - `d044` at `0x40D044` feeds the `0x80 - d044` term.
  - `d074` (`0x40D074`) and `d080` (`0x40D080`) are 8 x 8 byte tables.
    `d074` output `0x842E9C..0x842EDB` and `d080` output
    `0x842E5C..0x842E9B` are **64 zero bytes each**.
- `FUN_00405804` therefore returns zero for `d074` and `d080` for every input.
  Both fixed-point products at `dec_43fba8.c:95,98` evaluate to zero; their
  saturating sum at line 99 stores `r13-0x2DD7 = 0`. Consequently:
  `min(0x2DD8, 0x2DD7) = 0`, `r13-0x48A0 * 0 >> 7 = 0`, and
  `r13-0x489E = 0` (`dec_43fba8.c:101-109`). The alternate branch also writes
  zero when `r13-0x4570 != 0`. Thus the add-back is **always zero** here.
- Exact remaining chain (`dec_43fba8.c:177-185`):
  `0x7FA938 = min(d06c(rpm), 0x7FA4F8)`, where `d06c` output is constant
  `0x4880` = **18560 counts (580 Nm equivalent)**. The temperature map's
  largest value is the cold low-rpm baseline `0x44C0` = 17600 counts (550 Nm),
  so even cold the `0x7FA938` ceiling does not bind this map. When the
  temperature map is in the min-select branch, its value passes through at
  full strength; there is **no driver-excess add-back restoring torque**.
- In `FUN_0043F08C` (`dec_43f1f4.c:45-60`) the rpm table `d024` is `0x8000`
  at all six keys, so its offset is zero; the final torque setpoint
  `0x7FA920` (`DID 0x12C1`) is the minimum of the driver-side term, the
  temperature-limited term `0x7FA938`, and `0x56E0`. The temperature cap
  therefore binds only when driver demand exceeds it. The map/ceiling values
  in the round-3 table remain the exact upper cap (subject only to whether
  other min-select candidates are lower, or the alternate branch at
  `dec_460a1c.c:156-178` substitutes the rpm-only `d758` limit).

### 2. Rail-valve selector correction: temperature maps are not selected into normal PCV/VCV duty

- `FUN_0045710C` (`dec_writer.c:20-49`) first chooses the candidates:
  - selector byte `r2-0x406A` @ `0x8441C6` = **0x01**. Branch 1 chooses the
    fixed calibration word `r2-0x406C` @ `0x8441C4` = `0x028F` (**655**) into
    `0x4DC8`; it does **not** select `0x7FA472` (`r13-0x5B7E`, the `d480`
    temperature-additive VCV path from `FUN_00457D24`).
  - selector byte `r2-0x4326` @ `0x843F0A` = **0x01**. Branch 1 chooses the
    fixed word `r2-0x4328` @ `0x843F08` = `0x0000` into `0x4DC6`; it does
    **not** select `0x7FA486` (`r13-0x5B6A`, the `d4fc` temperature path from
    `FUN_00458FA8`).
- `0x5B68` (the `d514(temp) * d53c(...)` intermediate) is used at
  `dec_writer.c:73-85` only when `r13-0x4403` (`0x7FBBED`) is nonzero. The
  engine-state machine `FUN_0042A0E4` clears `0x7FBBED` when state 1 advances
  to state 2 at rpm >= `r2-0x4362` (`0x843ECE` = 30); init sets it to 1 at
  `0x88D48`, and no later set-to-1 store was found in the raw scan. Thus in
  normal running `0x4403 = 0`, so `0x5B68` is not selected into `0x4DC2`
  either (the normal branch uses `0x4DC6` = 0).
- Correction to round 1/2 wording: `d480`, `d514` and `d4fc` remain real
  post-FMEM-fuel-temperature calculations at `0x7FA472`/`0x7FA486`/`0x5B68`,
  but in this calibration the selector bytes and the cleared `0x4403` state
  keep them out of the normal-running `4DC8`/`4DC6` PCV/VCV candidates.
  They cannot explain a hot-connected vs unplugged limp through direct
  PCV/VCV duty selection; the only proven actuator-facing high-temperature
  derate remains the torque-setpoint cap `0x7FA920` via map `0x867BB4`.
- The `d478` table (`0x84385C`, read with limited `0x7FA4AA` at
  `dec_457d24.c:64`) is 9 zero words, so that route from the torque path to
  the rail-target adder is also zero. `d460` (`0x842FE2`) is constant
  `0x0444` per rpm key and only feeds the separate rail-valve state logic,
  not a temperature-dependent fuel cut.

### 3. Causality answer (final for this static round)

- **Proven high-temperature action:** continuous torque-setpoint cap in
  `FUN_0047CAC4` via `0x867BB4`, min-selected into `0x7FA4F8 -> 0x7FA938 ->
  0x7FA920`. At full hot (raw >= `0xC0`, 69.3 C) the remaining ceiling is
  140-331 Nm depending on rpm (e.g. 320 Nm at 2000 rpm vs 500 Nm cold);
  it is **not zero**, not a fuel shutoff, and not an engine-stop command.
- **Threshold:** no 85 C switch. The map starts ramping at about 6 C on
  low-rpm rows and 61.6-64.9 C on the higher rows, saturating by raw `0xC0`
  (69.3 C). Connected 85-114 C fuel always gets the full hot column.
- **Unplug:** observed raw `0x5D` (-41 C) in the baseline column (no cap);
  if FMEM substitutes `0xBD` (66 C) the cap is only partial (e.g. 410 Nm at
  2000 rpm, not the full-hot 320 Nm). The no-limp unplugged drive is therefore
  consistent with either no cap or a smaller partial cap; hot connected fuel
  is strictly more limited.
- **Full-limp limit:** this map can produce substantial power loss (36% at
  2000 rpm, up to 60-75% at low rpm) and explains a limp-like hot-connected
  condition, but it does not by itself explain a zero-power/full-limp state,
  rail-pressure collapse, or a P0087 trigger. Do not attribute the observed
  P0087 rail collapse to this map; the P0087 reaction/other limit paths still
  require their own proof. Safety: unplugging hides or weakens this
  temperature protection and is not a repair.

## 2026-12-21 Lane B round 5: DTC/FMEM gate resolved (P0181-P0184); why unplugged stays un-derated

Offline static only; same image/hash/base (`NNV505100.bin`,
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`,
base `0x80000`, `r2=0x848230`, `r13=0x7FFFF0`). This closes the open question
from round 3/4: **does an open fuel-temperature sensor set FMEM flag
`0x7FBB7A`?**

### 1. DTC event table decoded: events 0x3A, 0x3B, 0xD5 are fuel-temp sensor DTCs

Event records live at `0x40FAB4 + event*0x14` (20 bytes each):
`+0` handler/hook, `+4` status-byte pointer, `+8` DTC data block, `+C` state
block pointer, `+10` flags. Raw reads:

| Event | Record | Status ptr | Data ptr | DTC bytes (first u16s) |
|---|---|---|---|---|
| `0x3A` | `0x40FF3C` | `0x7FBC51` | `0x8685F4` | `01 83`, `01 82` -> **P0183, P0182** |
| `0x3B` | `0x40FF50` | `0x7FBC52` | `0x86860E` | `01 84` -> **P0184** |
| `0xD5` | `0x410B58` | `0x7FBCEC` | `0x8695B2` | `01 81` -> **P0181** |

The 2-byte DTC encoding was cross-checked on other events: `0x7E` data
`0x868CDC` = `03 26 03 26` (P0326), `0x72` data `0x868BA4` = `00 91`
(P0091), `0x7B` data `0x868C8E` = `21 99` (P2199). So the payload is a
big-endian SAE J2012 DTC list. Event `0x3A` carries both P0182 (low input)
and P0183 (high input) and the fault-type nibble selects one; events `0x3B`
and `0xD5` carry P0184 (intermittent) and P0181 (range/performance).

### 2. Generic event status function and the FMEM combine

`FUN_00468cbc(event, type, step, thresh, heal)` (`dec_468cbc_r5.c`, disasm
`0x468CBC..0x469008`):
- block = `0x40FAB4 + event*0x14`; state word at `*(u32*)(block+0xC)`,
  status pointer at `*(u32*)(block+4)`;
- `type & 0xF` is the fault nibble (0 = no fault when raw type is `0x10`);
- fault path (`type&0xF != 0` and `step != 0`): counter += `step`; when
  counter >= `thresh`, status bit0 (`*statusPtr`) is set to 1;
- heal path (`type&0xF == 0`): counter -= `heal`; reaching 0 clears bit0.
- returns status bit0. `FUN_00469230(event)` (`dec_469230_r5.c`) returns the
  low nibble (fault type) of the same state word.

`FUN_0047a36c` (`dec_47a36c_r5.c`, at `0x47D290` in main task) ends with:
if gate `0x7FBEC0 != 0`, `0x7FBB7A = (0x7FBC51 != 0) | (0x7FBC52 != 0) |
(0x7FBB7C != 0)` (`0x47A504/0x47A510/0x47A51C/0x47A528` loads, store
`0x47A540`). So **any latched P0181/P0182/P0183/P0184 status sets FMEM**.
Task order in `FUN_0047d274`: `0x47DA78` (post-FMEM substitution) ->
`0x47A36C` (0x3A/0x3B + FMEM combine) -> `0x47A558` (0xD5) -> ... ->
`0x47CAC4` (hot torque map) at `0x47D2CC`.

### 3. Event 0x3A: fuel-temp raw-count out-of-range monitor (P0182/P0183)

`FUN_0047a36c` lines 14-30 (disasm `0x47A3C4..0x47A404`):
- compares `r13-0x582e` (copied from `r13-0x5596` = `0x7FAA5A`, the 10-bit
  fuel-temp sensor count that also feeds pre-FMEM conversion in
  `FUN_000922ec`) with cal `r2-0x4096` / `r2-0x4094`:
  - `0x84419A` = `1010` (`0x03F2`)
  - `0x84419C` = `41` (`0x0029`)
- `count > 1010` -> type `0x11` (P0183 high) but only if countdown
  `r13-0x5078` == 0; else type `0 (inhibit/hold)`.
- `41 <= count <= 1010` -> type `0x10` (normal, heals).
- `count < 41` -> type `0x12` (P0182 low), immediate.
- Countdown `r13-0x5078` (`0x7FAF78`) is initialised to cal `r2-0x41cc` @
  `0x844064` = **10000** (`0x2710`) by `FUN_00087fd0` (`dec_087fd0.c`).
  It decrements by 1 per call only while rpm (`r13-0x5646`, absolute
  `0x7FA9AA`) > cal `0x843EEE` = 650 and signed torque request
  (`r13-0x56d0`, absolute `0x7FA920`) > cal `0x844154` = 640. So the
  high-side (open-circuit) fault is delayed until the countdown expires; the
  low-side fault is immediate.
- Debounce: `FUN_00468cbc(0x3A, type, r2-0x4904, r2-0x48a0, 1)`;
  `0x84392C` = 1 (step), `0x843990` = 10 (thresh). 10 consecutive faulted
  evaluations latch status `0x7FBC51 = 1`.

### 4. Event 0x3B: raw-temp step/plausibility monitor (P0184)

- `FUN_0047a36c` lines 22-27: `FUN_00407a9c` (`dec_407a9c_r5.c`) is
  `abs(a-b)` on bytes. Inputs are pre-FMEM temp `0x7FBEA2` and previous-sample
  copy `r13-0x2fe7`. Cal `r2-0x415a` @ `0x8440D6` = **10**. If abs delta > 10
  raw -> type `0x11` (fault), else `0x10` (normal). Previous-sample copy is
  updated every call.
- Debounce `FUN_00468cbc(0x3B, type, r2-0x4913, r2-0x48af, 1)`;
  `0x84391D` = 1, `0x843981` = 10 -> status `0x7FBC52 = 1` after 10
  consecutive faulted calls.
- Consequence: a single steady step (unplug once, then constant reading)
  produces **one** fault evaluation followed by normal evaluations (counter
  +1 then -1 each call), so it does **not** reach 10 and does not latch.
  Only an oscillating/intermittent raw reading (>10 raw every call) latches.

### 5. Event 0xD5 (P0181) is inert in this calibration

- `FUN_0047a558` (`dec_47a638.c`, disasm `0x47A558..0x47A758`) runs the
  P0181 range/performance logic: requires word `r13-0x5646` >= `0x843ED4`
  (1250), signed `r13-0x56d0` >= `0x84414E` (4800), accumulator
  `r13-0x613c += 1` saturating at `0x843AAC` (11000), then tracks minimum
  pre-FMEM temp `r13-0x4475` and compares against cal `0x8440D7` = `0x50` (80)
  and `0x40DFA0` table, producing type `0x11` or normal `0x10`.
- But the call is `FUN_00468cbc(0xD5, type, r2-0x4912, r2-0x48ae, 1)`:
  `0x84391E` = **0x00** (step) and `0x843982` = **0x01** (thresh). With
  `step == 0` the fault branch cannot increment; the counter never reaches
  threshold 1, so status `0x7FBCEC` (returned -> `0x7FBB7C`) cannot latch.
  `0x7FBB7C` has no other writer (only `0x47A73C` and init `0x88010` via
  `FUN_00417248(0xD5)`, which reads the same status bit). Therefore the
  P0181 route to FMEM is disabled in NNV505100.

### 6. Consequence for the unplugged-sensor causality

- All three FMEM-setting routes are now bounded:
  1. `0x3A` (P0182/P0183): needs raw count < 41 (immediate) or > 1010
     (after countdown) for 10 consecutive calls.
  2. `0x3B` (P0184): needs |raw temp step| > 10 raw on 10 consecutive calls
     (intermittent/oscillating reading only).
  3. `0xD5` (P0181): disabled (step cal = 0).
- The observed unplugged DID `0x168E` reading of about **-41 C** corresponds,
  through the `0x40E0D8` conversion table (axis `0x856B34`: counts
  84..1018 -> bytes 200..10), to a **mid-range count** (~590-715 depending on
  which of the two -41 C raw conventions applies: raw 0x6B=107 or 0x5D=93).
  That is far from both 41 and 1010, and the reading is steady. So if the -41 C
  scanner value is the `0x7FBEA2` conversion result, events `0x3A`/`0x3B` do
  not latch and FMEM stays clear: `0x7FBEA3 = 0x7FBEA2` (about -41 C) ->
  the `0x867BB4` map sees the non-derated baseline column -> **no high-temp
  torque cap** -> consistent with the 3 h loaded unplugged drive that did not
  limp.
- Connected hot fuel (raw >= 0xC0, 69.3 C, e.g. 0xCE=85 C, 0xE8=114 C) gives
  the **full hot column**: torque cap 140-331 Nm (vs 500 Nm cold) ->
  power loss/limp whenever demand exceeds the cap. So the hot-connected
  sensor is strictly more derating than the unplugged sensor.
- Conditional branch still stands: if the open circuit instead drives the
  ADC count outside [41,1010] or the reading oscillates >10 raw repeatedly,
  the matching P0182/P0183/P0184 latches, FMEM `0x7FBB7A` goes 1, and
  `0x7FBEA3` is forced to `0xBD` (66 C, **partial** cap: 410 Nm at 2000 rpm),
  while DID `0x168E` still shows pre-FMEM -41 C. Static analysis cannot know
  the harness open-circuit bias voltage; the observed -41 C mid-range value
  argues against the rail-fault branch.

### 7. Limits

- DID `0x168E` converter identity from the aftermarket scanner remains
  unconfirmed; the ~590-715 count estimate assumes the reading is the
  `0x7FBEA2` byte through the `1.111111*x-144` (or `(x-144)*1.111111`)
  convention. If the scanner value is not from this conversion chain, the
  count estimate does not apply (but any latched P018x status would still be
  invisible through 0x168E because it is pre-FMEM).
- Countdown duration in seconds was not established (10000 task calls; call
  period not resolved this round).
- No vehicle, COM port, network, repo, or PCM write used.

### Evidence added this round

Scripts in `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneB\`:
`r5_events.py`, `r5_ft_table.py`, `r5_scan_refs.py`, `r5_dis2.py`,
`r5_dis3.py`, `r5_refs_adj.py`, `r5_find_lit.py`, `r5_dis4.py`,
`r5_dis5.py`, `r5_callers.py`, `r5_dis6.py`, `r5_dumpcal.py`,
`r5_dis7.py`, `r5_d5_callers.py`, `r5_dis_main.py`, `r5_adc_calls.py`,
`r5_event_table.py`, `r5_find_callers.py`, `r5_ch9.py`.
Decompiles: `dec_922ec_r5.c`, `dec_990cc_r5.c`, `dec_468cbc_r5.c`,
`dec_469230_r5.c`, `dec_4078a0_r5.c`, `dec_47a36c_r5.c`, `dec_407a9c_r5.c`,
`dec_469958_r5.c`, `dec_417248_r5.c`; `refs_7FAA5A.txt`.


## 2026-12-21 Lane B round 6: ADC-count inverse closes the unplug no-derate path; min-select limits checked

Offline static only; same image/hash/base (`NNV505100.bin`,
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`,
base `0x80000`). New scripts in `laneB\`: `r6_ft_inverse.py`,
`r6_verify.py`, `r6_factor_tables2.py`, `r6_refs_candidates.py`,
`r6_dump_candidates.py`.

### 1. Exact inverse of the fuel-temperature conversion table

- `FUN_000922EC` copies raw ADC count `0x7FAA5A` to `0x7FA7C2` and
  converts it with descriptor `0x40E0D8` to pre-FMEM byte `0x7FBEA2`.
  Descriptor output is `0x86745A`; its 16-point axis is `0x856B34`:
  count keys `84, 107, 130, 163, 208, 254, 388, 564, 742, 812, 882, 965,
  985, 1003, 1013, 1018` -> byte outputs
  `200, 190, 180, 170, 160, 150, 130, 110, 90, 80, 70, 50, 40, 30, 20, 10`.
- Exact fixed-point inverse (`r6_ft_inverse.py`): pre-FMEM byte **0x5D
  (93, -40.7 C)** is produced by ADC counts **711..719 inclusive**
  (e.g. count 715 -> 93). This is far inside the normal window
  `41..1010` used by event `0x3A` (`FUN_0047A36C`).
- At the event-0x3A bounds: count `<41` would make the converter return
  `0xC8` (200, 78.2 C), not `0x5D`, and would latch P0182 immediately.
  Count `>1010` gives byte `<=22` and is the delayed P0183 side. Neither
  boundary can produce a steady `0x5D` output. Thus if DID `0x168E`'s
  -41 C is this pre-FMEM byte, the open harness sits midrange: P0182/P0183
  do not latch, a steady step does not latch P0184, and P0181 is disabled.
  FMEM flag `0x7FBB7A` stays 0, so post-FMEM `0x7FBEA3` = `0x5D`.

### 2. `0x867BB4` baseline at the actual unplugged byte

- `FUN_0047CAC4` map `0x867BB4` evaluated at raw `0x5D` equals the cold
  baseline at **all 16 rpm rows** (`r6_verify.py`). Examples:
  rpm 500-1250 = 17600 counts (550 Nm), 2000 = 16000 (500 Nm),
  2500 = 16352 (511 Nm), 4700 = 12480 (390 Nm). Raw `0x5D` is inside the
  first interval (`0x32..0x82`) whose endpoint outputs are identical, so
  interpolation gives the baseline.
- Connected hot fuel (raw `>=0xC0`, including 85 C `0xCE` and 90-114 C
  `0xD2..0xE8`) uses the flat hot column: 7040 at 500 rpm (220 Nm),
  4480 at 1000 (140 Nm), 10240 at 2000 (320 Nm), 10592 at 2500
  (331 Nm), 6720 at 4700 (210 Nm). No 85 C threshold exists; the map
  saturates at raw `0xC0` = 69.3 C.
- Therefore the unplugged -41 C state removes the high-temperature
  torque cap entirely, while a connected hot sensor hits the full cap.

### 3. Competing candidates in `FUN_004604A8` min-select

Round 4 left open whether another limit always sits below `0x5AD0`.
The non-fuel candidates that are fixed in this calibration (`r6_verify.py`,
`r6_factor_tables2.py`):

| Candidate | Source | Value | Torque equivalent |
|---|---|---:|---:|
| `-0x4c84` | `d740(rpm)` if enabled | `0xBFC0-0x8000` = 16320 counts | 510 Nm |
| `-0x4c90` | `d784` const `0xC880` x `d730` | 18560 counts | 580 Nm |
| `-0x4c88` | `d7a4` const `0xC880` x `d79c` | 18560 counts | 580 Nm |
| `-0x4c86` | `d7bc` const `0xC880` x `d7c8` | 18560 counts | 580 Nm |
| `-0x4c8c` | `d7b0` const `0xC880` floored at 0 | 18560 counts | 580 Nm |
| `-0x4c84` optional base | `d738(rpm)` = `0xFFFF` -> `0x7FFF` | non-binding | - |
| fallback branch | `d758(rpm)` const `0x21C0` | 8640 counts | 270 Nm |

- Scale-factor tables `d720`, `d730`, `d79c`, `d7c8` are byte `0x40`
  (identity) over all their keys. `d728` is `0x40..0xC0` (unity to 3x),
  never below unity, so it cannot make candidate `-0x4c8e` smaller than
  its table `d790` output.
- At 2000 rpm the hot map value 10240 counts (320 Nm) is below the
  510 Nm and 580 Nm fixed candidates, so it can bind in the main branch.
  The remaining variable candidates (`d778`, `d790`, the filtered base
  limit, and `d748/d750 - 0x56C4`) depend on non-fuel-temp inputs and
  can be lower at other operating points.
- The alternative branch in `FUN_004604A8` replaces all candidates with
  `d758` = 8640 counts (270 Nm). If that branch is active at a given
  moment, the cap is rpm-only and fuel temperature has no marginal
  effect; runtime flags decide the branch. This caveat is now explicit.

### 4. Causality verdict after round 6

- **Proven static chain for unplugged -41 C (steady):** ADC count 711..719
  -> pre-FMEM `0x7FBEA2=0x5D` -> no P0182/P0183/P0184 latch -> FMEM
  `0x7FBB7A=0` -> post-FMEM `0x7FBEA3=0x5D` -> `0x867BB4` baseline ->
  no high-temperature torque cap. This is a concrete count-level closure
  of the unplug-no-limp branch; the earlier 590-715 estimate is narrowed.
- **Proven for connected hot fuel:** raw >= `0xC0` -> `0x7FA520` =
  `word-0x8000` -> min-select `0x7FA4F8` -> `0x7FA938` -> torque setpoint
  `0x7FA920` (DID `0x12C1`) capped to 140-331 Nm (31.6-74.5% below cold,
  rpm-dependent). This is a real continuous high-temperature derate output,
  not only a status bit.
- **Not proven:** the map alone does not produce a zero-torque/full-limp
  state, a fuel shutoff, or the P0087 rail collapse. The alternative
  `d758` branch and other runtime limits can mask it. The observed
  no-limp unplugged drive is consistent with the no-cap branch; the
  connected-hot limp remains multi-cause (temperature cap plus P0087/
  other limits), not uniquely attributable to this map.
- **Limit:** the ADC-count window assumes DID `0x168E`'s -41 C value is
  the `0x7FBEA2` conversion of count `0x7FAA5A`; an aftermarket scanner
  with a different fault substitute for an open circuit would break only
  the count estimate, not the proven byte -> FMEM -> map logic. Still
  offline static only; no vehicle, COM port, network, or PCM write.

### Evidence added this round

Scripts: `r6_ft_inverse.py`, `r6_verify.py`, `r6_factor_tables2.py`,
`r6_refs_candidates.py`, `r6_dump_candidates.py`, `r6_find_dids.py`,
`r6_find_dids2.py`, `r6_dump_desc.py`.


## 2026-12-21 Lane B round 7: fallback branch `d758` resolved; it cannot mask the hot-fuel derate by default

Offline static only; same image/hash/base (`NNV505100.bin`,
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`,
base `0x80000`, `r13=0x7FFFF0`, `r2=0x848230`).
New scripts: `laneB\r7_branch_scan.py`, `r7_dis_93230.py`, `r7_scan2.py`,
`r7_scan3.py`, `r7_dis_init.py`, `r7_desc.py`.
New decompiles: `dec_462628_r7.c`, `dec_462ee4_r7.c`, `dec_45148c_r7.c`,
`dec_4499a8_r7.c`, `dec_09323c_r7.c`, `dec_462e70_r7.c`,
`dec_46220c_r7.c`, `dec_401ec4_r7.c`.

### 1. Exact fallback condition in `FUN_004604A8`

Round 6 left open the branch in `FUN_004604A8` that replaces the min-select
(result `0x7FA4F8`) with rpm-only table `PTR_DAT_0040D758` (constant
`0x21C0` = 8640 counts = **270 Nm** at every key 1000..4250 rpm).

Disassembly `0x460968..0x4609D0` proves the fallback is taken only when ALL six
conditions hold simultaneously (otherwise the main branch runs and includes the
fuel-temperature map value `0x7FA520`/`-0x5AD0` at `0x460A1C`):

| # | Flag / operand | Test for fallback | Writer / value source |
|---|---|---|---|
| A | `0x7FBFB1` (`r13-0x403f`) | `!= 0` | `FUN_00093120`, store `0x9323C`/`0x9326C`; updated only while `0x7FBEC0 != 0` and `0x7FBBED != 0` |
| B | `0x7FBA78` (`r13-0x4578`) | `== 0` | init `0x85B48`; `FUN_00449884` `0x4499A8/0x4499D8` = 1 when looked-up code is 0 or 8, else 0 |
| C | `0x7FBEA9` (`r13-0x4147`) | `!= 0` | `FUN_00462E98` `0x462EE4`; boolean from bit15 of `0x706076` / override `-0x41a6` |
| D | `0x7FBB4E` (`r13-0x44a2`) | `== 0` | `FUN_00451114` `0x45148C`; 1 if any of `-0x4380/-0x437f/-0x437e` nonzero |
| E | `0x7FBE89` (`r13-0x4167`) | `< 5` (cal `0x8441E2`=5) | `FUN_00462444` `0x462628`; `clamp_byte(smoothed_0x7FA71E / 100)` |
| F | `0x7FA776` (`r13-0x587a`) | `> 205` (cal `0x843F30`=0x00CD) | `FUN_00462828` `0x462E70`; internal pedal value clamped 0..1023 (`0x3ff`) |

### 2. Resolved operands

- **A `0x7FBFB1` is a start-state latch, not a normal-running gate.**
  `FUN_00093120` (`dec_09323c_r7.c` + disasm `0x93120..0x9324C`) returns at
  `0x93140`/`0x93240` without touching `0x7FBFB1` unless `0x7FBEC0 != 0` AND
  `0x7FBBED != 0`. `0x7FBBED` (`r13-0x4403`) is set to 1 by init at `0x88D48`
  and is cleared when engine state 1 advances to state 2 at rpm >= 30
  (round 4 result). Raw scan finds only two direct writers to `0x7FBFB1`,
  both inside this start-gated function (`0x9323C`, `0x9326C`); no other writer
  exists. During state 1 it becomes 1 only if `-0x4576 != 0`, `-0x4318 == 0`,
  and `-0x459f == 1` (then `0x7FBFAD = 2`, bit1 -> `0x7FBFB1 = 1`); otherwise 0.
  After state 2 the byte keeps that start-time value for the rest of the key
  cycle. Default/start value is 0 (no set condition in normal run); exact
  startup RAM clear was not re-proved this round.
- **F pass angle is a 10-bit internal value.** `FUN_00462828` clamps its
  candidates to `0x3FF` (1023) and stores `0x7FA776` with `sth`. DID `0x1246`
  is a 1-byte view of `0x7FA776` with SDD converter
  `CVT_N_PCT_OFF_0_RES_0PT39` ("Throttle pedal angle"). Therefore `> 205`
  is > 20.0% of the 0..1023 internal range.
- **E `0x7FBE89` is a low-value gate.** `FUN_00462444` lines 64-89 smooths
  `0x7FA71E` (`-0x58D2`) and stores `0x7FBE89 = clamp_byte(0x7FA71E / 100)`.
  Fallback needs `0x7FBE89 < 5`, i.e. `0x7FA71E <= 499`. Units of `0x7FA71E`
  remain unproven (possibly vehicle speed/road-speed-derived; not claimed).
- **B/C/D are status/selector conditions.** B requires the CAN/table code from
  `PTR_DAT_00170760` not to be 0 or 8 (`FUN_00449884`; semantics inferred,
  likely gear/range selector). C is a boolean from register bit `0x706076>>15`
  or its override (`FUN_00462E98`; exact physical meaning unresolved). D is
  zero only when `-0x4380/-0x437f/-0x437e` are all zero (`FUN_00451114`,
  alongside DTC events 0x59/0x5a; semantics unresolved).

### 3. Effect on the fuel-temperature causality verdict

- The temperature-independent `d758` 270 Nm fallback is **not** the default
  normal-running branch: it needs the start-latch A plus five simultaneous
  status/pedal/low-value conditions (including pedal > 20% and
  `0x7FA71E < 500`). In ordinary driving the main min-select branch applies and
  the hot-fuel map `0x7FA520` (via `0x867BB4`) participates directly.
- Even in the rare case the fallback is active, it replaces all candidates
  with a **temperature-independent** 270 Nm limit. It therefore cannot create
  the observed asymmetry (hot connected sensor limited vs unplugged -41 C not
  limited); it would cap both cases equally if it ever activated. It is not a
  loophole that removes the hot-fuel derate explanation.
- Round 6 causality conclusion stands unchanged: connected hot fuel
  (raw >= `0xC0`) gives torque-setpoint cap 140-331 Nm through
  `0x7FA520 -> 0x7FA4F8 -> 0x7FA938 -> 0x7FA920`; steady unplugged raw `0x5D`
  stays on the baseline column with no high-temperature cap. The exact
  semantics of C/D and the units of E remain open but do not change this
  conclusion; no vehicle, COM port, network, or PCM write used.

### Evidence added this round

Scripts in `laneB\`: `r7_branch_scan.py`, `r7_dis_93230.py`, `r7_scan2.py`,
`r7_scan3.py`, `r7_dis_init.py`, `r7_desc.py`.
Decompiles: `dec_462628_r7.c`, `dec_462ee4_r7.c`, `dec_45148c_r7.c`,
`dec_4499a8_r7.c`, `dec_09323c_r7.c`, `dec_462e70_r7.c`,
`dec_46220c_r7.c`, `dec_401ec4_r7.c`.

## 2026-12-21 Lane B phase 2: P0087/P2290 monitor and fault reaction; full-limp answer

Offline static only; same image/hash/base (`NNV505100.bin`,
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`,
base `0x80000`, `r13=0x7FFFF0`, `r2=0x848230`). No vehicle, COM port,
network, or write used.

### 1. P0087/P2290 DTC block found (event `0x2B`)

- Event table base `0x40FAB4`, stride `0x14`. Record `0x2B` @ `0x40FE10`:
  status ptr `0x7FBC42`, data ptr `0x86846E`, state ptr `0x7FA110`.
- Data block `0x86846E`: DTC words `00 87` (P0087), `11 7D` (P117D),
  `22 90` (P2290). The fault-type nibble selects entry 1/2/4 (bit index
  mapping; same convention as event `0x3A` `01 83`/`01 82` -> P0183/P0182).
  Therefore type `0x11` = P0087, `0x12` = P117D, `0x14` = P2290
  (entry-index mapping inferred; DTC byte content is proven).
- Event `0x2B` is raised only from `FUN_0044E630` @ `0x44E630`
  (`p2_dec_44ed00.c`, call at `0x44ED00`; debounce step cal `r2-0x4931`
  @ `0x8438FF` = 2, threshold `r2-0x48CD` @ `0x843963` = 10). Its inputs
  include `0x7FA46C` (`r13-0x5B84`, pressure-error-like), `0x7FA4AA`
  (`-0x5B46`, rail/quantity variable), `0x7FA506` fuel quantity, and the
  state flags `0x7FBD37..0x7FBD39` etc. It does NOT read fuel temperature
  `0x7FBEA3`; no direct hot-fuel -> P0087 escalation edge exists here.
- Fault flags set by the monitor in `0x7FBB00/0x7FBB01`:
  - P0087 type `0x11`: sets `0x7FBB00 |= 0x10` (`0x44EBB0/0x44EBE8`).
  - P117D type `0x12`: sets `0x7FBB01 |= 0x20` (`0x44EB28/0x44EB30`).
  - P2290 type `0x14`: sets `0x7FBB01 |= 0x40` and `0x7FBB00 |= 0x40`
    (`0x44EBE8` area; bit pairing inferred).
  - When P0087 event status `0x7FBC42` clears, the monitor clears
    `0x7FBB00` mask `0x50` and `0x7FBB01` mask `0x60` (`0x44EF5C..`).
  These are the fault-active bits, not the DTC status bytes.

### 2. P0087 reaction: two proven effectors, no direct 0x7FA920 gate

- Fault mask -> status aggregation: `FUN_0045F414` @ `0x45F414`
  (`p2_dec_45f584.c`) includes `(0x7FBB00 & 0x10)` (P0087) in the condition
  that sets `0x7FBD9B` (`r13-0x4255`) at lines 98-99/120. `0x7FBD9B` means
  event `0x2B` fault active (all three P0087/P117D/P2290 bits feed it).
- `0x7FBD9B` -> `0x7FBD5C` (`r13-0x4294`): `FUN_0045B43C` @ `0x45B43C`
  (`p2_dec_45bd18.c`) line 212 includes `-0x4255` plus cal mask
  `DAT_0085...` in `cVar15`; line 240 stores `0x7FBD5C = cVar15`.
  `0x7FBD5C` is the master fault-reaction flag.
- Reaction A (RPM limit). `FUN_0047D434` @ `0x47D434` (`p2_dec_47d4d0.c`):
  - if `0x7FBD5C != 0`, candidate `r2-0x436C` @ `0x843EC4` = **0x1004
    (4100 rpm)** replaces the non-binding 5500 rpm default (`0x157C`);
  - if `0x7FBD5F` (`r13-0x4291`, a different fault aggregate) is set,
    candidate `r2-0x437A` = **0x07D0 (2000 rpm)**;
  - min is written `0x7FA774` (`r13-0x587C`), which the RPM limiter
    `FUN_00460B0C` compares with engine speed and uses to zero/limit the
    candidate at `0x7FA6CA` (`r13-0x5926`). P0087 alone therefore yields a
    proven 4100 rpm cap (not a low-rpm torque cut).
- Reaction B (harsh fault torque plateau). `FUN_00465B10` @ `0x465B10`
  (`p2_dec_465b10.c`) uses `0x7FBD5C` (`r13-0x4294`) at lines 32-38 to set
  `0x7FBF74` (`-0x407C`). With that flag set, lines 53-56 force the output
  limit to the 1-D curve `PTR_DAT_0040D90C` (desc `0x40D90C`, values
  `0x867984`, axis `0x856666`). Decoded `(word-0x8000)/32` Nm:
  - keys rpm `[16,700,800,1000,1250,1500,1750,2000,2250,2500,2750,3000,3250,3500,4100,4200]`
  - values Nm `[300,300,200,120,120,120,120,120,120,105,86,80,83,85,105,0]`
    (axis key 16/700 both 300 Nm; 1000-2250 = **120 Nm**; 3000 = **80 Nm**).
  - Normal (no fault) branch uses `max(curve, load/torque term)`; fault
    branch uses the curve alone. This is a severe low torque ceiling.
  - Result is stored at `0x7FA928` (`r13-0x56C8`, store `0x465D50/0x465DB4`)
    and min-selected in `FUN_0043FE7C` @ `0x43FE7C` (`p2_dec_43ff34.c`)
    with `0x7FA938` (hot-fuel/temp cap), `0x7FA946`, `0x7FA6CA` (RPM
    limited) and `0x7FA914`, then further min-selected with `0x7FA910`
    into `0x7FA956`/`0x7FA954`/`0x7FA95C`.
  - Limit/limit: `0x7FA95C` is read by `FUN_004481C4` (`0x4481E8`), not
    directly by the final torque-setpoint min-select. No direct write from
    this path to `0x7FA520`, `0x7FA4F8`, `0x7FA938`, `0x7FA920`, the
    fuel-zero gate `0x7FA7EC`, or the PCV/VCV overrides `0x7F8A42/46` was
    found. `FUN_00459D70` (torque->fuel) has no P0087 gate; `FUN_0043F08C`
    final min-select inputs (driver term, `0x7FA938`, `0x7FA910`) are not
    written by this P0087 path.
- `FUN_0043F900` also reads event `0x2B` state via `FUN_00469230(0x2B)`
  at `0x43F92?`: an active P0087 sets `0x7FBF7A` (`r13-0x4076`) = 1 when
  the add-back `0x7FB752` (`r13-0x489E`) is zero. Round 4 proved that add-back
  is identically zero; `0x7FBF7A` is a status/flag read only locally and by an
  unanalysed code site near `0x92BC8`, so it provides no torque restore and
  no limp edge.
- No engine-stop, zero-fuel, fuel-cut, or PCV/VCV-override command was
  found in the P0087 monitor or its immediate reaction chain. The monitor's
  own output is diagnostic + the two limit effects above.

### 3. Hot fuel versus P0087: two independent clamps

- Hot connected fuel (post-FMEM raw >= `0xC0`, incl. 85 C `0xCE` and
  90-114 C `0xD2..0xE8`) gives the proven `0x867BB4` cap: 220 Nm at 500,
  140 Nm at 1000, 320 Nm at 2000, 331 Nm at 2500, 210 Nm at 4700 rpm.
  This is a continuous torque-setpoint cap (140-331 Nm) and is the only
  proven high-temperature actuator derate.
- The P0087/P117D/P2290 monitoring function does not read fuel temperature;
  no static path makes hot fuel trigger or debounce P0087 earlier. Hot fuel
  can only change rail/fuel demand indirectly through the torque cap; that
  is hydraulic/indirect, not a code escalation edge.
- If P0087 does latch while hot, its reaction is strictly harsher than the
  hot-fuel map: 4100 rpm cap plus a separate 80-120 Nm fault plateau on
  the `0x7FA928` branch (120 Nm at 2000 rpm vs 320 Nm hot-fuel cap; 80 Nm
  at 3000 rpm vs 320 Nm). This is the best static candidate for a
  "full-blown limp" behaviour and does not depend on fuel temperature.
- Why unplugging avoided it: steady unplugged raw `0x5D` stays on the
  `0x867BB4` baseline (no hot-fuel cap) and avoids P0182-P0184 FMEM; it
  cannot disable the P0087 reaction. The 3 h unplugged loaded drive with no
  limp therefore implies either (a) P0087 was not active/latched on that
  drive, or (b) the observed hot limp was dominated by the hot-fuel torque
  cap (possibly plus a P0087 event that occurred only on the hot run).
  Static evidence rules out a hot-fuel-specific zero-fuel/engine-stop/special
  map; it does not prove which hydraulic condition triggered the live P0087.

### 4. Answer to the "full limp" question

- **Proven:** hot fuel alone caps torque setpoint to 140-331 Nm (36-75 %
  below cold baseline) through `0x867BB4 -> 0x7FA520 -> 0x7FA4F8 ->
  0x7FA938 -> 0x7FA920`; it is not zero torque and not a discrete limp flag.
- **Proven new harsher reaction:** P0087/P2290 event `0x2B` -> fault bits
  `0x7FBB00/01` -> `0x7FBD9B` -> `0x7FBD5C` -> 4100 rpm RPM-limit candidate
  and an 80-120 Nm (1250-3000 rpm) fault curve `0x40D90C` on the parallel
  torque-limit branch. This is a plausible explanation for the "full-blown"
  limp when P0087/P2290 latches.
- **Inferred / still open:** whether the `0x7FA928`/`0x7FA95C` branch
  ultimately caps the final `0x7FA920` via another scheduled function, and
  why P0087 latched in the hot run. No static evidence supports hot fuel
  causing P0087; the live rail collapse (1141 -> ~281 bar) remains a
  separate rail-pressure fault. Unplugging only avoids the hot-fuel derate,
  not P0087 protection; it is not a repair.
- Safety: keep/restore the fuel-temperature sensor; do not unplug it to mask
  the derate.

### Evidence added this round

Scripts: `laneB\p2_dtc_scan.py`, `p2_find_ev2b.py`, `p2_refs.py`,
`p2_refs2.py`, `p2_refs3.py`, `p2_refs_limits.py`, `p2_refs_agg.py`,
`p2_cal_dump.py`, `p2_cal_masks.py`, `p2_dump_tables.py`, `p2_lut.py`.
Decompiles: `p2_dec_44ed00.c`, `p2_dec_45f584.c`, `p2_dec_45e8a0.c`,
`p2_dec_45df44.c`, `p2_dec_45bd18.c`, `p2_dec_47d4d0.c`,
`p2_dec_465b80.c`, `p2_dec_4653c4.c`,
`p2_dec_43ff34.c`, `p2_dec_43f1f4b.c`, `p2_dec_4481e8.c`,
`p2_dec_44030c.c`, `p2_dec_457830.c`, `p2_dec_43f928.c`,
`p2_dec_4697d8.c`, `p2_dec_469958.c`.

### Cascade continuation: P0087 clamp enters shared arbitration (2026-12-21)

- Re-decompiled `FUN_0043FE7C` and consumers using the same verified image
  (`NNV505100.bin`, SHA-256
  `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`).
- `FUN_0043FE7C` min-selects `0x7FA928` (P0087 fault curve), `0x7FA938`
  (hot-fuel limit), and other candidates into `0x7FA954` / `0x7FA956`;
  `0x7FA95C` is a scaled derivative. This proves both limits enter the same
  arbitration calculation, not that either reaches final torque `0x7FA920`.
- `0x7FA954` has consumers in `FUN_0042B04C` (`0x42B04C`), `FUN_0042C1D0`
  (`0x42C1D0`), and `FUN_0047317C` (`0x47317C`). `FUN_0042B04C` compares it
  against `0x7FA4DE` and writes status bytes `0x7FBD55`/`0x7FBD54`; direct
  instruction scans found no readers of `0x7FBD55`. Other consumers perform
  further calculations, so the final actuator path remains open.
- The `0x7FA95C` readers found so far (`0x4481E8`, `0x4488EC` family) include
  monitor/output formatting paths; they do not establish final torque delivery.
- Caller check: `FUN_0043F054` schedules `FUN_0043FE7C` (shared limit
  arbitration) and `FUN_0043F08C` (the final torque selector) in the same
  routine. `FUN_0043F08C` selects from `0x7FA938`, `0x7FA910`, and other
  candidates, but does not read `0x7FA928`, `0x7FA954`, or `0x7FA956`.
  Thus the prior claim that the P0087 curve is a proven delivered-torque
  ceiling is too strong. P0087's RPM cap is proven; its separate curve is a
  candidate in shared arbitration, but direct delivery into final torque
  command `0x7FA920` is not proven.
- `FUN_0042C1D0` is called from `FUN_00461EC0`; `FUN_0047317C` is called from
  `FUN_00454EE0`. Both consume `0x7FA954`, but their outputs still need tracing
  to determine whether they affect fuel/air actuation, a control status, or
  diagnostics. This is now the key unresolved cascade branch.
- Stronger lead from `FUN_0047317C`: it computes
  `FUN_00407A0C(0x7FA954, 0x7FA920)` into `0x7FB19A`. `FUN_00407A0C` is
  saturating signed subtraction (`a-b`, clamp `-32768..32767`), so this is a
  limit-minus-final-torque delta. The function compares that delta with a
  calibrated threshold, updates state, and calls `FUN_00416E70`, a
  rate-limited accumulator/filter. This confirms `0x7FA954` is compared in
  the final torque command's numeric domain and is likely a torque ceiling /
  limiter monitor input. It still does not prove the P0087 candidate directly
  changes `0x7FA920`.
- Next static step: trace downstream outputs of `FUN_0042C1D0` and
  `FUN_0047317C`, plus their scheduled callers, until an actuator or final
  torque/fuel command is proven. Do not equate a torque-limit candidate with
  delivered torque.
- New decompiles: `laneB\cascade_43fe7c.c`, `cascade_42c280.c`,
  `cascade_42b050.c`, `cascade_42c1d0.c`, `cascade_42a744.c`,
  `cascade_42acc0.c`, `cascade_42b04c.c`, `cascade_43f054.c`,
  `cascade_461ec0.c`, `cascade_454ee0.c`, `cascade_416e70.c`,
  `cascade_4731c8.c`, `cascade_448ad0.c`,
  `cascade_448b3c.c`, `cascade_448c60.c`, `cascade_464404.c`,
  `cascade_464a90.c`, `cascade_464de4.c`, `cascade_465ae0.c`,
  `cascade_465c70.c`. Reference scan: `laneB\cascade_refs_next.py`.

