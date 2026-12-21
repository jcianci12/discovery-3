# PCM offline reverse engineering: Lane A (2026-12-21)

## Scope

Offline static analysis only. No vehicle, network, ECU connection, flash
operation, or relay-file write was used.

Image: `NNV505100.bin`, SHA-256
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
Base `0x00080000`; PowerPC BE 32-bit.

## Findings

### `FUN_0043c93c` retains ambiguous multi-slot operating data

Reviewed decompile `laneA\dec_43C93C.c` and listing
`laneA\list_full_43C93C.txt`. Function uses a six-slot index at
`r13-0x40eb`, with arrays indexed by slot and by three-slot groups.
It updates state bytes, samples, extrema, counters, and table-derived values.
This supports classification as a stateful multi-slot strategy routine, but
does not identify its physical subsystem.

The function compares precomputed values against calibration constants and
uses the post-FMEM fuel-temperature byte at `r13-0x414d` in an enable gate
(listing `0x0043cdd8`–`0x0043cdf0`). This proves a temperature dependency only.
It does not establish an 85 C threshold, fuel-temperature derate ownership,
rail-pressure control, or P0087 monitoring.

The routine also reads operating values at `r13-0x5646`, `r13-0x56d0`,
`r13-0x5b42`, and `r13-0x58a6`; their units and identities remain unknown.
It writes many local state and history areas, including `r13-0x497a` onward,
`r13-0x5788` onward, and `r13-0x579a` onward. Do not assign meanings from
numeric shape or nearby calibration pointers alone.

### Adjacent routine is not semantic confirmation

`FUN_0043b580` copies or clears six-element and eighteen-element arrays
according to state flags and the current slot. Its data flow is consistent
with consuming/updating the same strategy state family, but does not identify
that family as fuel pressure or diagnostics.

`FUN_00435b9c` is a substantial per-index calculation with calibration lookups,
bounded values, flags, and several derived outputs. The inspected decompile
does not establish rail-pressure units or a link to the known PCV/VCV outputs.
Treat proximity in address space as non-evidence.

The `a20_window.py` disassembly of `0x00436200`–`0x0043674c` continues the
per-index calculations in `FUN_00435b9c`, including lookup/interpolation,
clamps, and status-bit updates. It does not reveal a direct write to
`0x007FA452` or `0x007FA454`, nor an identifiable pressure sensor conversion.

## Interpretation limits

No Lane A evidence ties these routines to `FUN_0045710c`, its internal inputs
`0x007FB238`/`0x007FB23A`, or override values `0x007F8A46`/`0x007F8A42`.
No evidence here identifies a rail-pressure setpoint, actual-pressure
feedback, error threshold, P0087 debounce, or DTC-state update.

The only supported cross-link is the read of post-FMEM temperature by
`FUN_0043c93c`. Do not infer subsystem identity from that dependency.

### Output-input staging in `FUN_0045710c`

Read-only raw-instruction scan of the verified image found all direct
`r13`-relative loads/stores for `0x007FB238`, `0x007FB23A`,
`0x007F8A46`, and `0x007F8A42` at `0x004574E8`–`0x00457554`.
The disassembly confirms these are consumed by the already-known PCV/VCV
output routine, not independent proof of rail-pressure semantics.

- `0x004574E8` clears `r13-0x4db8` (`0x007FB238`) on the preceding
  multi-flag disable path.
- Otherwise `0x00457500` loads a 16-bit calibration value from
  `r2-0x406e` when flag `r13-0x425e` is set; `0x00457508` stores it to
  `0x007FB238`.
- `0x00457518` loads a 16-bit calibration value from `r2-0x432a` when
  flag `r13-0x425d` is set; `0x00457520` stores it to `0x007FB23A`.
- `0x00457530`/`0x0045754c` load override values `r13-0x75aa`
  (`0x007F8A46`) and `r13-0x75ae` (`0x007F8A42`) only when their
  respective flags `r13-0x75a8` and `r13-0x75ac` are nonzero.
- `0x0045753c`/`0x00457554` then store selected values to the VCV/PCV
  output RAM variables. The routine applies channel handling and sends
  values to PWM channels 5 and 7.

This establishes that the four target variables form input/override staging
for the PCV/VCV output path. It does not establish units, producing control
law, pressure target, sensor feedback, or P0087 logic. Calibration offsets
alone cannot safely name the values. The raw scan found no other direct
`r13`-relative accesses to these four addresses in the image.

### Recheck of `FUN_00435B9C`

Re-read `laneA\dec_435B9C_a15.c` (SHA-256
`4796112f7eb04b19efa508ac508699368883c2c616d196732835cb846d41d7d3`)
against the verified image. The function calculates several per-index
candidate values from shared inputs `r13-0x5646`, `r13-0x5b42`, and state
halfwords around `r13-0x5812` through `r13-0x5808`. It records six status
results through `FUN_0044294c(param_1, 0..4, ...)` plus the earlier gate
result. Several outputs are capped at `0x3c00`; these are software bounds,
not evidence of engineering units.

The function does not visibly write the known PCV/VCV outputs or the four
staging variables. Its repeated lookup and bounded-arithmetic structure is
consistent with a multi-output strategy calculation, but the function name,
calibration contents, and address proximity do not identify its subsystem.
No pressure conversion, rail target, or DTC update is established here.

The raw image hash was rechecked during this round and still matches
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.

### Complete SDA access scan for PCV/VCV staging

Repeated a full-image, aligned PowerPC D-form instruction scan against the
verified raw image. It searched for `r13`-relative loads/stores at the four
staging addresses and their two enable flags. The scan returned:

| Address | SDA displacement | Instruction site(s) | Access |
|---|---:|---|---|
| `0x007FB238` | `-0x4db8` | `0x004574e8`, `0x00457508`, `0x00457538` | clear, calibration store, selected-value load |
| `0x007FB23A` | `-0x4db6` | `0x00457520` | calibration store |
| `0x007F8A46` | `-0x75aa` | `0x00457530` | conditional override load |
| `0x007F8A42` | `-0x75ae` | `0x0045754c` | conditional override load |
| `0x007F8A48` | `-0x75a8` | `0x00452b1c`, `0x00457524` | enable-flag loads |
| `0x007F8A44` | `-0x75ac` | `0x00452720`, `0x00457540` | enable-flag loads |

This independently confirms the four data values have direct accesses only in
the existing output-staging sequence at `0x004574e8`–`0x00457554`. The flags
also have direct loads in `0x00452720` and `0x00452b1c`; these are reads, not
proof of their producers or meanings. The scan covered aligned 32-bit words
and D-form opcodes with base register `r13`; indexed access, pointer-mediated
access, or data-flow through copies is outside its coverage. No rail-pressure
semantics or upstream producer was established.

## Next offline steps

1. Trace the enable-flag producers and any indexed or pointer-mediated writes
   to override values `0x007F8A46` and `0x007F8A42`.
2. Inspect call sites and data references for candidate routines before
   associating any routine with rail control.
3. Search for a coherent sensor conversion, target/error comparison, and
   DTC-state update. Require a data-flow edge to the known PCV/VCV writer.
4. Keep all work offline and read-only. This lane document is the only new
   persistent output.

## Work log

- 2026-12-21: reviewed Lane A decompile/listing for `FUN_0043c93c`,
  `FUN_0043b580`, and `FUN_00435b9c`; ran the existing disassembly script
  `a20_window.py` without creating or modifying artifacts. Found only
  multi-slot state/calculation behavior and a post-FMEM temperature gate.
  Rail-pressure and P0087 roles remain unproven.
- 2026-12-21: scanned raw PPC D-form instructions and disassembled
  `0x004574a0`–`0x00457644`. Confirmed conditional defaults/clear and
  override selection feeding `FUN_0045710c`'s PCV/VCV outputs. No other
  direct SDA references to the four staging addresses; semantic role and
  upstream producers remain unresolved.
- 2026-12-21: rechecked `FUN_00435B9C` decompile and confirmed multi-input,
  per-index bounded calculations and status updates, with no demonstrated
  edge to PCV/VCV staging or rail-pressure/P0087 logic. Verified binary hash.
  No artifacts changed except this Lane A document.
- 2026-12-21: repeated full-image aligned D-form scan for the PCV/VCV staging
  halfwords, override halfwords, and enable flags. Confirmed staging references
  remain within `FUN_0045710c`; found flag loads in two additional routines.
  Scan limits recorded above. Reverified image SHA-256; no other artifacts
  changed.
