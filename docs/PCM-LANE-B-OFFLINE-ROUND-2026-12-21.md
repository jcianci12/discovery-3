# PCM offline reverse engineering: Lane B (2026-12-21)

## Scope

Offline, static analysis only. No vehicle, network, ECU connection, flash
operation, or relay-file write was used.

Image: `NNV505100.bin`, SHA-256
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
Base `0x00080000`; PowerPC BE 32-bit.

## Findings

### Output writer is downstream of two unresolved control values

`FUN_0045710c` is called by periodic coordinator `FUN_00461ec0` in the
`FUN_00418614(4)` enabled branch. It consumes two 16-bit control values and
routes them to PWM channels:

- `r13-0x5b9c` (`0x007FA454`) -> channel 5, previously identified as PCV DID
  `0x1297`.
- `r13-0x5b9e` (`0x007FA452`) -> channel 7, previously identified as VCV DID
  `0x1298`.
- Channel values are shifted right 3, then left 2, before
  `FUN_00426c9c`; the adjacent channel values are also written through
  `FUN_000a140c`.

The two internal inputs at `r13-0x4db8` (`0x007FB238`) and
`r13-0x4db6` (`0x007FB23A`) are calculated in `FUN_0045710c`, then can be
replaced by override values at `r13-0x75aa` (`0x007F8A46`) and
`r13-0x75ae` (`0x007F8A42`) under flags at `r13-0x75a8` and `r13-0x75ac`.
The function applies state/enable gates, calibration constants, and rate or
range limits before output. This confirms an actuator-output path, but does
not establish which upstream value is rail pressure demand, feedback, or
fallback.

### Surrounding periodic code does not identify the control semantics

`FUN_00461ec0` calls several candidate routines before `FUN_0045710c`,
including `FUN_0045a2c0`, `FUN_00459cf4`, `FUN_00459d70`,
`FUN_0045a114`, `FUN_0045a3a4`, `FUN_00457648`, and `FUN_00457d24`.
These run behind scheduler gates. Call order alone is not proof that any
routine computes rail pressure.

`FUN_00457d24` consumes multiple operating variables and lookup tables, and
reads post-FMEM fuel temperature at `r13-0x414d`. It maintains extensive
state, counters, and table-derived values. No coherent pressure units,
pressure-sensor conversion, target/error comparison, or DTC write was
established in this routine.

`FUN_0045a3a4` also reads post-FMEM fuel temperature and lookup tables. It
updates values at `r13-0x5b46` and `r13-0x5b48`, with mode/enable gates and
bounded transitions. This is evidence of temperature-dependent strategy
logic, not evidence that it is a rail-pressure controller or P0087 monitor.

### Evidence hygiene

`laneB\\dec_4574e0.c` contains a duplicate decompile of `FUN_0045710c`; its
header says target `0x004574e0`, but the function body label and code address
are `0x0045710c`. Do not treat it as a decompile of `0x004574e0`.

The Lane B files are working artifacts under
`C:\\Users\\jcian\\AppData\\Local\\Temp\\opencode\\pcm_nnv505100\\laneB`.
This doc records only claims supported by inspected decompiles and prior
verified DID/output evidence. No new artifact hash was calculated for the
decompile text files.

### Writer data-flow detail

Re-reading `laneB\dec_writer.c` narrows final writer path. It first selects two
halfword values from RAM or calibration constants using mode bytes at
`r2-0x406a` and `r2-0x4326`; mode 2 calls `FUN_004078c0`. These values feed
staging RAM at `r13-0x4dc8` and `r13-0x4dc6`. Later logic applies a lookup at
`0x0040d424`, weighted transitions, scaling, caps, and state gates before it
stores candidate values at `r13-0x4db8` and `r13-0x4db6`.

At final selection, `r13-0x4db8` can be forced to zero by a compound
condition; `r13-0x4db6` is then also zero. Otherwise, per-channel flags
`r13-0x425e` and `r13-0x425d` can replace local values with calibration
constants. Override flags at `r13-0x75a8` and `r13-0x75ac` then select values
copied to actuator output RAM. Override `r13-0x75aa` feeds VCV output
`r13-0x5b9e` / `0x007FA452`; `r13-0x75ae` feeds PCV output
`r13-0x5b9c` / `0x007FA454`.

Evidence: `laneB\dec_writer.c`, SHA-256
`EE7FF23600E1484865DFDEBE04A41FF40530249020E4CF67FAC14BF3138F71B2`;
`laneB\dec_controller.c`, SHA-256
`6752C61FEFAF3611F14371BBB92D1DC39DCA9EBE780126526FF0BF5BB48A8A07`.
This clarifies internal selection and gating, but not physical value meaning.
Calibration modes, table units, upstream producers, and pressure/P0087
relationship remain unresolved.

## Interpretation limits

No Lane B evidence proves that `FUN_0045710c` computes rail pressure. It
proves only downstream processing and PWM routing for the known PCV/VCV
output variables. No Lane B evidence identifies P0087 threshold,
debounce/state, pressure units, or reaction.

Do not assign meanings to calibration addresses or internal 16-bit values
without decoding table shape and tracing producers/consumers. Do not merge
fuel-temperature strategy logic into the pressure path without a data-flow
edge.

### Additional static chain: strategy/state logic, semantics still unknown

Further review of coordinator callees gives a connected internal chain, but
does not establish rail-pressure meaning:

- `FUN_0045a2c0` calculates intermediate values from several calibration
  lookups and RAM inputs, sums two signed terms, then stores a halfword at
  `r13-0x5b4a` (`0x007FA4A6`). This is an observed producer, not a pressure
  value identification.
- `FUN_0045a114` updates state around `r13-0x5b50`, `r13-0x4d24`,
  `r13-0x4d26`, and counters at `r13-0x6414`/`r13-0x6418`. It uses
  calibration thresholds and bounded counters. No pressure conversion or
  physical units are visible in the decompile.
- `FUN_00458fa8` reads `r13-0x5b4a` in its enabled branch, combines a
  calibration lookup with fuel-temperature lookup (`r13-0x414d`, or alternate
  byte `r13-0x413e`), and stores the result at `r13-0x5b68`. Its larger body
  maintains counters, indexed arrays, and several state flags.
- `FUN_00457648` consumes `r13-0x5b46`, `r13-0x5b48`, `r13-0x5b42`, and
  operating inputs to update `r13-0x5b82`/`r13-0x5b84` and state/timer
  variables. It has explicit gates involving post-FMEM fuel temperature,
  threshold comparisons, and state transitions. It does not reference the
  PCV/VCV output RAM directly.
- `FUN_00458fa8` also reads `r13-0x5b46` and `r13-0x5b84` and writes
  `r13-0x5b6a`; `FUN_0045710c` later reads `r13-0x5b6a` as one of its staging
  inputs. This is a data-flow connection into the final writer, but not proof
  of rail-pressure units or a direct demand/feedback signal.

The static sequence therefore supports “operating strategy/state logic feeds
the downstream actuator writer” at a broad level. It does not support naming
this chain as rail-pressure control, fuel-temperature derate, or P0087
reaction. Calibration descriptors, full producer/consumer coverage, and
pressure-sensor/DTC links remain missing.

## Next offline steps

1. Find complete writers/readers of `0x007FB238`, `0x007FB23A`,
   `0x007F8A46`, and `0x007F8A42`; confirm whether earlier guesses about
   producer routines hold.
2. Trace `0x007FB238`/`0x007FB23A` upstream into sensor conversion, demand,
   or fault handling. Record exact data-flow edges.
3. Decode the referenced calibration tables only after descriptor layout is
   verified. Keep address, element width, shape, and units unknown until
   evidence supports them.
4. Search independently for pressure-sensor conversion and DTC-state updates.
   Require a call/data-flow link before associating them with the PCV/VCV path.
5. Keep all work offline and read-only. Use this lane document as the only
   new persistent output.

## Work log

- 2026-12-21: inspected Lane B decompiles for `FUN_0045710c`,
  `FUN_00461ec0`, `FUN_00457d24`, `FUN_0045a3a4`, and the duplicate
  `dec_4574e0.c`. Confirmed output routing and temperature dependencies;
  rail-pressure and P0087 roles remain unresolved.
- 2026-12-21: traced writer staging, mode selection, zero/fallback gates, and
  override-to-output mapping. No new artifact was created; only this lane
  document changed. Static offline read-only work only.
- 2026-12-21: inspected `FUN_0045a2c0`, `FUN_0045a114`,
  `FUN_00458fa8`, and `FUN_00457648`. Confirmed intermediate data-flow into
  the writer and temperature/state dependencies; physical semantics remain
  unproven. Only this lane document changed.
- 2026-12-21: reran existing read-only raw PPC D-form scan for writer-stage
  RAM addresses. `0x007FB230` and `0x007FB232` each have one `r13`-relative
  halfword store (`0x00457360`, `0x00457384`) and one halfword load
  (`0x00457474`, `0x00457498`). Both are within `FUN_0045710c`, so these
  addresses are internal intermediate state, not evidence of independent
  upstream producers. The same scan again found `0x007FB238` stores/clear at
  `0x00457508`/`0x00457538` and load at `0x004574E8`; `0x007FB23A` store at
  `0x00457520`; and override loads at `0x00457530`/`0x0045754C`. No additional
  direct `r13`-relative references appeared for `0x007F8A46` or `0x007F8A42`.
  This scan is bounded to aligned PPC D-form accesses with base register
  `r13`; it does not exclude pointer-based, indexed, or differently based
  accesses. No new files were created or modified. Pressure meaning,
  calibration units, and P0087 linkage remain unresolved.
