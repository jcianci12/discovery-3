Air Calibration 03 compressor cycle
===================================

Target: `extracted/SA_AirCalibration_03.dll` (PE32 x86)
Evidence: `air03_071d0.txt` (`FUN_100071D0`) and
`air03_3b70_function.txt` (`FUN_100074B0`); payload bytes are cross-checked in
`air03_3b42_payload_disasm.txt`.

Observed control flow
---------------------
When the state field at object offset `+0x1F8` is zero, `FUN_100071D0` reads DID
`0xD11C`, subtracts `0x28`, and compares the result with 150. The result is
treated as Celsius in this path (raw minus 40). At 150 °C or higher, the code
displays `@LR_COMP_TEMP_HIGH_COOL_CONT` and skips its start command.

Below 150 °C, it sends IOControl DID `0x3B42`, length 9, with bytes
`03 01 00 00 00 00 00 00 00`. If that call succeeds, it starts timer 2 for
10 seconds when bytes at object offsets `+0x78`, `+0x79`, `+0x7C`, and `+0x7D`
are all zero; otherwise it starts the timer for 60 seconds. When timer 2 fires,
`FUN_100074B0` kills timer 2 and calls `FUN_100071D0` again. Thus, while the
state remains zero and the temperature gate passes, the same start command is
reissued and another timer is armed.

When the state field is nonzero, the function kills timer 2 and sends
IOControl DID `0x3B42`, length 9, with bytes
`03 00 00 00 00 00 00 00 00`.

Two edge behaviors are visible in the decompile:

- The temperature variable is initialized to zero before reading DID `0xD11C`.
  If the read helper reports failure, control still compares that value with
  150 and can fall through to the start command when the value remains zero.
  The function has no visible fail-closed branch for a failed temperature
  read.
- The high-temperature branch displays the cooling message and skips the
  start branch; it does not send the `03 00` stop payload in that branch.

Limits
------
This establishes SDD's command and timer behavior from static code. It does
not establish the vehicle-side meaning of either `0x3B42` payload, the meaning
of the four timer-selection bytes, or what the ECU does if compressor
temperature rises while a prior start command remains active. No diagnostic
requests were sent.
