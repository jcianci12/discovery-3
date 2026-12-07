# Arc stand-ride height check

Target: `extracted/SA_Arccalibration_01.dll` (PE32 x86)

Primary evidence: `arc_4a80_listing.txt` and `arc_4a80_tail_listing.txt`
(Ghidra listing for `FUN_10004A80`); timer and abort handler references:
`arc_3070_refs.txt`; abort callback listing: `arc_10001c40_listing.txt`;
global-flag references: `arc_1002cb6c_writes.txt`; caller:
`arc_79cd_function.txt` (`FUN_100071E0`).

## Observed sequence

The RLM ODST stage first issues IOControl DID `0xF40C` with payload bytes
`03 1F 40`, then writes `01` to DID `0x3B5A`. It calls
`FUN_10004A80`; a nonzero result sets `@J_I_FAIL_STAND_RIDE_HGHT`.

The helper requests standard height through IOControl DID `0x3B56` with
parameter bytes `03 01`. If that request fails, it returns the API result.
Otherwise it starts timer ID 5 for 60 seconds and polls DID `0x3B3D` until
the first response byte equals `0x2C` or the object's timer flag at offset
`0x3070` becomes nonzero. Ghidra reference tracing found the matching timer
handler, `FUN_10008C50`: event 5 kills the timer and sets that flag. If the
timer flag is set, the helper sleeps three seconds.

Next it reads DID `0x3B08`, sleeping one second between unsuccessful
iterations. A zero first response byte makes the helper return zero. A
nonzero diagnostic API result is returned to the caller; after more than 120
polls, it returns `2`. There is also an exit on global flag
`DAT_1002cb6c`: after a successful `0x3B08` read with a nonzero first byte,
the helper sleeps one second and checks this global flag. If set, it returns
the last API status (`0` for a successful read) without requiring the data
byte to become zero. The surrounding dialog code identifies this as the
user-abort path: `FUN_10008C50` creates the progress dialog with callback
`LAB_10001C40` and the `@PressTkAbort$I` / `@J_I_ABORT_BY_USER` strings; that
callback sets `DAT_1002cb6c` to 1 and `DAT_1002cb68` to `0x63`. Thus the helper
may itself return zero on abort while `0x3B08` is nonzero, but its caller sees
the global abort flag and leaves the calibration flow through its cleanup
path rather than continuing to the next module. This flag is distinct from
the timer flag at object offset `0x3070`.

## Decompiler correction

The saved decompile `arc_4aee_function.txt` labels the helper `void`, but the
instruction listing shows `EAX` carrying a status at the return sites. The
caller stores that return value and tests it against zero. The assembly
therefore resolves a decompiler signature/type-recovery error; it does not
establish the physical meaning or units of either polled DID.

## Limits

This proves the SDD's software polling and success/failure conditions. It does
not define the meaning of `0x3B3D` value `0x2C` or DID `0x3B08`, nor the
vehicle-side effect of the preceding `0xF40C` IOControl and `0x3B5A` write.
The helper's first `0x3B3D` read loop does not visibly check the read API
result; it exits on the byte value or timer flag. Its timer bounds that wait
if the timer event is processed. The second loop checks the user-abort flag
`DAT_1002cb6c`; the helper can return zero on abort, but the caller prevents
that return from advancing the calibration flow. Timer/flag evidence is in
`arc_3070_refs.txt`, and the caller checks are visible in
`arc_79cd_function.txt`.
