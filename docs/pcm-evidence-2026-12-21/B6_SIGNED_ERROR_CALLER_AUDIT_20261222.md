# Lane B6: pressure-error caller signedness audit

Date: 2026-12-22  
Scope: offline static analysis only. No PCM, vehicle, network, or email access.

## Result

The signed-extension concern raised in `LUNA_RAIL_CALC_BUG_REPORT_20261222.md` is resolved at the caller.

At `FUN_00457648` (`0x00457648`), each operand passed to `FUN_00407A70` is loaded with PowerPC `lhz` (load halfword zero). The register arguments are therefore zero-extended before the call, including when normalized values exceed `0x7FFF`.

Exact disassembly, image base `0x00080000`:

```text
00457670: lhz r3, -0x5b48(r13)
00457674: lhz r4, -0x5b3c(r13)
00457678: bl  0x407a70
00457680: lhz r3, -0x5b46(r13)
00457684: lhz r4, -0x5b3c(r13)
00457688: bl  0x407a70
00457694: lhz r3, -0x5b48(r13)
00457698: lhz r4, -0x5b42(r13)
0045769C: bl  0x407a70
004576A4: lhz r3, -0x5b46(r13)
004576A8: lhz r4, -0x5b42(r13)
004576AC: bl  0x407a70
004576B4: sth r31, -0x5b84(r13)
```

With `r13 = 0x007FFFF0`, relevant addresses are:

- `r13-0x5B46 = 0x007FA4AA` — selected target input.
- `r13-0x5B42 = 0x007FA4AE` — pressure-sensor input.
- `r13-0x5B84 = 0x007FA46C` — stored target-minus-sensor result.

Thus the routine's intended target and sensor operands reach the helper as unsigned 16-bit values. Sign extension of those two inputs does not explain a false pressure-error polarity above `0x7FFF`.

## Limits

- Other branches compare against `0x7FA4A8` and alternate sensor-side input `0x7FA4B4` (`r13-0x5B3C`). This audit establishes their `lhz` loads too, but does not resolve their runtime selection semantics.
- `FUN_00407A70` still returns signed-saturated difference in `[-32768, 32767]`. A mathematically positive difference greater than 32767 clamps to `+32767`; a negative difference below -32768 clamps to `-32768`. This is intentional saturation behavior, not operand sign-extension.
- This finding does not establish monitor units, task period, or the complete P0087 qualification path.

## Reproduction and integrity

`b6_disasm.py` disassembles the image bytes with Capstone in PowerPC 32-bit big-endian mode. It is a read-only script stored in this lane.

Image: `NNV505100.bin`  
SHA-256: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`

Hash rechecked after analysis; image unchanged.
