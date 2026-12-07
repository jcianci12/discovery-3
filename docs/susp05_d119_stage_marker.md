Suspension 05 DID 0xD119 write
==============================

Target: `extracted/SA_SuspCalib_05.dll` (PE32 x86)
Primary evidence: `susp05_2b0c_refs.txt` and
`susp05_security_callers.txt` (`FUN_10008270`)
Wrapper evidence: `susp05_write_wrapper.txt`

The call at the “setting height cal complete” log is a one-byte
`WriteDataByIdentifier`, not a read: `FUN_10006510` forwards to
`ISO14229Comms_WriteDataByIdentifier`. Its caller clears a buffer, sets byte 0
to `0x01`, and writes length 1 to DID `0xD119` on the channel object created
from configured address `0x7D3`.

Sequence context
----------------
In this path, the write follows the suspension freeze/height stage, a
one-byte IOControl to DID `0x3B55`, a one-byte zero write to DID `0x3B51`, and
a read of DID `0x2B0C`. The latter is scaled and checked against the existing
`0.05` lateral-acceleration threshold. An out-of-range value displays the
SCS-controller warning, but the decompiled branch does not visibly change the
success flag before reaching the `0xD119` write. The status write itself gates
the subsequent security request on the second channel object created from
configured address `0x786` (AlgData index `0x42`). A failed `0xD119` write
clears the continuation flag.

What the evidence establishes
-----------------------------
The DLL log names this write “height cal complete,” writes the value `1`, and
only advances to the next channel stage if the write helper reports success.
This supports describing `0xD119` as a calibration-stage marker in this SDD
flow. The ECU-side data definition and persistence semantics are not present
in the extracted XML, so do not assign a broader meaning to DID `0xD119`.

The Arc calibration plugin separately writes `0x01` to DID `0xD119` on its
ARCM path. The same numeric DID on a different module does not establish a
shared definition or meaning.
