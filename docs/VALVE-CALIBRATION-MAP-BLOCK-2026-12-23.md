# Valve calibration block and transient-override candidate (2026-12-23)

Offline Ghidra review of NNV505100 valve functions (`FUN_0045710C`,
`FUN_00457D24`, `FUN_00458FA8`), image base `0x80000`, `r2=0x848230`,
`r13=0x7FFFF0`, SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.

## Where the valve maps are

The VCV/PCV control functions read a dedicated descriptor block at
`0x40D424`-`0x40D55C`. Descriptor order matches the decompiled references:

- `FUN_0045710C`: `0x40D424`.
- `FUN_00457D24` (VCV): `0x40D440`..`0x40D4E8` (includes known `0x40D478`,
  `0x40D480` VCV additive temp, `0x40D4C4`, `0x40D4D0`, `0x40D4DC`, and
  `0x40D440`/`0x40D448`/`0x40D450`/`0x40D458`/`0x40D460`/`0x40D468`/`0x40D470`).
- `FUN_00458FA8` (PCV): `0x40D4F4`..`0x40D55C` (includes known `0x40D4FC`
  and `0x40D514` PCV factors, plus `0x40D504`, `0x40D50C`, `0x40D51C`,
  `0x40D524`, `0x40D52C`, `0x40D53C`, `0x40D544`, `0x40D550`, `0x40D55C`).

Example raw descriptor pointers (first words are big-endian pointers into the
calibration data region; labels only where already established):

| Descriptor | Output data | Axis/data pointers |
|---|---|---|
| `0x40D424` | `0x842F9E` | `0x8414E8`, `0x84344A` |
| `0x40D470` | `0x84387E` | `0x84066C`, `0x84385C` |
| `0x40D480` | `0x84386E` | `0x841003` (VCV additive temp, known) |
| `0x40D4C4` | `0x8560D0` | `0x8417D4`, `0x841DBC` |
| `0x40D4E8` | `0x854500` | `0x8417F4`, `0x8418E2` |
| `0x40D4FC` | `0x842BA8` | `0x841E7F` (PCV factor, known) |
| `0x40D514` | `0x842BB7` | `0x841E7F` (PCV factor, known) |
| `0x40D55C` | `0x842FD2` | `0x841740`, `0x84A480` |

The exact axes/units for most of these tables are not yet decoded; use the
existing map reports for known ones.

## Transient/one-shot override candidate (not proven dither)

`FUN_0045710C` contains a timer path, not a continuously oscillating dither:

- `r13-0x2f3f` is loaded from calibration byte `r2-0x41bb` (`0x844075`, value
  `0x32` = 50) when a condition on `r13-0x416d` versus previous `r13-0x2f3e`
  and threshold `r2-0x465f` is met. The value then decrements each pass.
- While active (`bVar2`), the VCV/PCV output selection substitutes calibration
  words instead of the computed map result: `r2-0x4076` (`0x8441BA`, `0x6666`
  = 26214) or `r2-0x4078` (`0x8441B8`, `0x599A` = 22938), and PCV path
  `r2-0x4334` (`0x843EFC`, `0x599A` = 22938) when a mode flag is set.
- This could be a short pre-position/breakaway-style override (50 cycles) or a
  routine mode transition. It is not a periodic sine/square dither and its
  trigger input `r13-0x416d` is not identified.

## Dither finding

No dither oscillation was found in `FUN_0045710C`/`FUN_00457D24`/
`FUN_00458FA8`: no periodic timer/sign-flip addition to the PWM command in the
decompiled path. A stock dither implementation could still exist elsewhere
(PWM timer/driver layer or another scheduler); not ruled out.

## EGR maps

Not located in this pass. No verified EGR-flow monitor/map address exists yet;
this map block is valve-specific and further EGR-specific Ghidra work is needed.

## Next checks

- Identify `r13-0x416d`, `r13-0x2f3e`, `r13-0x4403/05` and `r2-0x465f` to name the
  50-cycle override and decide if it is breakaway compensation.
- Decode the remaining valve descriptors and axes (many are still unlabelled).
- On car (read-only): compare VCV/PCV duty commands against rail pressure/error
  at cold/warm transitions to see if the 50-cycle substitution produces a short
  pulse at command changes.
