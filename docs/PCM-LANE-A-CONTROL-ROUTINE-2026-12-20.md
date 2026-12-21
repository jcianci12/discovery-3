# PCM offline reverse engineering: Lane A control routine (2026-12-20)

## Scope

Offline, static analysis only. No vehicle, network, ECU connection, or write
operation was used.

Firmware source: `NNV505100.bin`, SHA-256
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
Image base: `0x00080000`; architecture: PowerPC BE 32-bit.

Decompile evidence:
`C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\laneA\dec_43C93C.c`
SHA-256
`3f569767179564fe27818e7658a139541bb89d66c6576d38725ebed05d630f89`.
The decompiler labels the function `FUN_0043c93c`; its early guard can call
`FUN_0043c7a0`. Treat all semantic names below as hypotheses, not confirmed
component labels.

## Findings

`FUN_0043c93c` is a substantial periodic/stateful strategy routine. Its code
contains multiple states, six-slot indexing, calibration lookups, sample
accumulators, thresholds, and delay/counter logic. It is not yet identified as
the rail-pressure controller or P0087 monitor.

Evidence from decompile:

- Reads operating inputs from RAM offsets including `r13-0x5646`,
  `r13-0x56d0`, and `r13-0x5b42`.
- Selects per-mode calibration tables at `0x0040ce64` through `0x0040cf78`
  with `FUN_00407340`, a two-axis lookup.
- Uses further lookups at `0x0040ce2c`, `0x0040ce34`, `0x0040ce40`,
  `0x0040ce54`, `0x0040ce5c`, `0x0040ce88` and related descriptors.
- Builds state-machine state at `r13-0x2e4a`, substate at `r13-0x2e49`,
  and mode/slot at `r13-0x40eb`.
- Uses `r13-0x414d`, the post-FMEM fuel-temperature byte established in prior
  analysis, as a condition in a larger enable gate at lines 168-179. This
  proves fuel temperature participates in this routine's gating; it does not
  prove this routine owns fuel-temperature derate or P0087.
- Accumulates minimum/maximum and sum-like values across indexed samples,
  then calculates bounded ratios at lines 415-464 and 649-680.
- Writes strategy outputs/state to RAM arrays near `r13-0x578a`,
  `r13-0x579a`, `r13-0x40ba`, `r13-0x40c6`, and `r13-0x40c0`.

Calibration base is `r2=0x00848230`. For example, `r2-0x41f8` resolves to
`0x00844038`; this is in the calibration block. These data references should
be labelled and decoded from the image before assigning units.

### Descriptor pointer resolution (offline)

Raw big-endian pointer pairs at the descriptor addresses resolve as follows.
These are pointer pairs only; they do not yet establish table shape or units.

| Descriptor | Pointer 1 | Pointer 2 |
|---|---:|---:|
| `0x0040CE2C` | `0x0084294A` | `0x00840680` |
| `0x0040CE34` | `0x0084A528` | `0x00840C12` |
| `0x0040CE40` | `0x00854848` | `0x008410A0` |
| `0x0040CE4C` | `0x00842428` | `0x008405D8` |
| `0x0040CE54` | `0x008435F6` | `0x00840604` |
| `0x0040CE5C` | `0x008434F6` | `0x008405EE` |
| `0x0040CE64` | `0x0084AB28` | `0x008413CE` |
| `0x0040CE70` | `0x0084ABA8` | `0x008413CE` |
| `0x0040CE88` | `0x0084ACA8` | `0x008413CE` |
| `0x0040CF18` | `0x0084A7A8` | `0x008413E0` |
| `0x0040CF84` | `0x0085C382` | `0x008569C4` |
| `0x0040CFB4` | `0x0085B82A` | `0x008563F4` |

Method: read 16 raw bytes at each descriptor address in `NNV505100.bin`,
interpret first eight bytes as two big-endian 32-bit pointers. Image SHA-256
remains `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
The six-slot strategy and pressure/P0087 hypotheses remain unproven.

Adjacent routine `FUN_0043def8` (decompile file `laneA\dec_43DF94.c`) reads
pre/post-FMEM fuel temperature (`r13-0x414c` / `r13-0x414d`) and uses further
lookups in the `0x0040cf84`-`0x0040cfb4` descriptor range. This suggests the
neighboring code concerns temperature compensation, but its calibration
semantics remain unproven.

## Offline follow-up: adjacent temperature routine

Static review of `laneA\dec_43DF94.c` confirms concrete data flow in
`FUN_0043def8` (`0x0043DEF8`):

- It runs only when `r13-0x4403 == 0`.
- It computes byte `r13-0x40b3` from two `FUN_00405804` map results keyed by
  `r13-0x5b42` and `r13-0x415e`, plus a lookup at `0x0040CF84` indexed by the
  pre-FMEM temperature byte `r13-0x414c`. The intermediate arithmetic includes
  `-0x32`; this supports a centered-byte interpretation, not a confirmed unit.
- It computes byte `r13-0x40b2` using post-FMEM temperature `r13-0x414d` and
  `r13-0x40b3` when calibration flag `DAT_00868000 != 0`; otherwise it loads
  `DAT_00867F64`.
- It then writes `r13-0x40b1`, with an optional branch gated by
  `DAT_00868001`, using `DAT_00867EA2` and the two prior byte values.
- It writes halfwords `r13-0x574c` and `r13-0x574a`. Their inputs are two
  one-dimensional map results at `0x0040CF8C`/`0x0040CF94`, scaled by
  `DAT_00867E94`/`DAT_00867E96`; when `DAT_00867FDD != 0`, both are further
  adjusted by a two-dimensional lookup through `0x0040CFB4` indexed by
  `r13-0x5b42` and `r13-0x40b1`.

This establishes a fuel-temperature-dependent calibration path and identifies
its output RAM variables. It does not establish the outputs' names, units,
vehicle function, or a connection to rail pressure/P0087. The values
`0x32`, `DAT_00867EA2`, and the divisions by `10000`/`0x9c4` are fixed-point
details only; do not assign engineering units without decoding map metadata and
tracing consumers.

Raw image bytes also confirm that the `0x40CE**` region is a contiguous series
of big-endian pointer pairs, not isolated 16-byte records. For example,
`0x0040CE2C` contains pairs `(0x0084294A,0x00840680)`,
`(0x0084A528,0x00840C12)`, and `(0x008413AC,0x00854848)`. Thus earlier
descriptor table is accurate as a list of selected pairs, but each pointer's
role and extent still require the called lookup routine's format. Do not infer
axis/value ordering from the pair alone.

## Interpretation limits

No strings or direct labels identify this routine. Six-slot iteration does not
by itself establish six cylinders or any specific monitor. Similarity of
calibration lookups does not establish rail-pressure units. No P0087 DTC index,
rail-pressure sensor conversion, target pressure, or pressure-error threshold
was tied to this function.

## Offline follow-up: surrounding six-slot strategy

Reviewed existing decompiles `laneA\dec_43B0BC.c`,
`laneA\dec_43B580.c`, and `laneA\dec_43A5A0.c` (the latter decompile identifies
entry `FUN_0043A3A4`, despite its file name).

- `FUN_0043AB5C` (`0x0043AB5C`) computes six halfword intermediates at
  `r13-0x4a7c`, `-0x4a7a`, `-0x4a7e`, `-0x4a78`, `-0x4a76`, and `-0x4a80`.
  Each is formed from calibration lookups using indexed inputs from
  `r13-0x5af6` through `r13-0x5aec`, shared operating input `r13-0x5b42` or
  `r13-0x5b3c`, and scaling state `r13-0x4a90`.
- The same routine checks post-FMEM temperature `r13-0x414d` against
  calibration bytes `DAT_0085b09b` and `DAT_0085b09d`, and combines temperature
  bytes with `FUN_00407b44`. This is a gate on the strategy path; it does not
  identify a temperature derate or diagnostic.
- `FUN_0043A3A4(index)` consumes those six intermediates by index, applies
  further lookups and bounded arithmetic, then updates per-index halfword
  outputs and state. Its output fields include `r13-0x5812`, `-0x5810`,
  `-0x580e`, `-0x580c`, `-0x580a`, and `-0x5808`.
- `FUN_0043B580` selects/copies six-halfword and 18-halfword arrays according
  to mode/state flags. This supports a structured multi-slot strategy, not a
  physical cylinder interpretation.

This gives a local data-flow edge from the six lookup results in
`FUN_0043AB5C` into indexed processing in `FUN_0043A3A4`. It does not connect
either function to `FUN_0045710C`'s PCV/VCV outputs, a rail-pressure target, or
P0087 status. Preserve those as separate unresolved paths.

## Next offline work

1. Resolve all calibration descriptor pointers for the `0x40ce**` region and
   parse axes/values from raw bytes. Preserve address, element type and shape.
2. Find cross-references to state/output RAM (`r13-0x2e4a`, `r13-0x40b4`,
   `r13-0x579a`) and identify any DTC/status storage consumers.
3. Trace producers of operating inputs at `r13-0x5646`, `r13-0x56d0` and
   `r13-0x5b42`; use them to test candidate routine roles.
4. Separately trace pressure-sensor and pressure-target producers and the
   `FUN_0045710c` inputs. Do not merge this routine into the pressure path
   without a data-flow edge.
5. Compare the same code and calibration regions with another image only when
   an already-local image is available. Do not access a network.
6. Trace consumers of `r13-0x40b1`, `r13-0x40b2`, `r13-0x40b3`,
   `r13-0x574a`, and `r13-0x574c`; they may clarify routine role and scales.

## Work log

- 2026-12-20: inspected existing Lane A decompiles and traced the large
  `FUN_0043c93c` routine's structure, lookups, gates and output state. No
  functional name assigned; rail/P0087 relation remains unresolved.
- 2026-12-20: resolved raw pointer pairs for selected `0x40CE**`/`0x40CF**`
  calibration descriptors. Table encodings and units remain unresolved.
- 2026-12-21: statically traced `FUN_0043DEF8` inputs and outputs. Confirmed
  pre/post-FMEM fuel-temperature influence, conditional calibration branches,
  and two output halfwords; names, units, consumers, and pressure/P0087 relation
  remain unresolved. Read-only operations only; no non-lane files changed.
