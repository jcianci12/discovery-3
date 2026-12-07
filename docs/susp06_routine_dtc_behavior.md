Suspension 06 routine and DTC handling
=====================================

Target: `extracted/SA_SuspCalib_06.dll` (PE32 x86)
Evidence: `susp06_key_callers.txt` around `ISO14229_RoutineControl` and
`ISO14229_ClearDiagnosticInformation`; corroborating UI text in the same
decompile.

Observed sequence
-----------------
1. The routine writes four four-byte values to DIDs `0x383E`–`0x3841`.
2. It starts routine `0x301D` with subfunction `0x01`.
3. If that call succeeds, it polls routine `0x301D` with subfunction `0x03`.
   Each poll is followed by a 500 ms sleep. The code makes at most six polls
   and recognizes `abStack_140[0] == 0x20` as the result-ready condition.
4. After a poll call returns success, the code calls
   `ISO14229_ClearDiagnosticInformation(channel, 0xFFFFFF)`. This call is on
   the successful-poll-API path whether or not the `0x20` result marker was
   observed. If the marker was observed, it then reads four result DIDs;
   otherwise, it shows “Routine started but failed to return results.”
5. When values are out of range, the UI says to “clear all DTC's before
   rerunning the application.”

Interpretation and limits
-------------------------
The `0xFFFFFF` argument is the all-DTC group selector used by UDS
ClearDiagnosticInformation. Together with the explicit UI instruction, this
shows that the calibration flow issues a clear-all-DTC request in the
successful-poll-API path before it displays the result values. It can issue
that request even when the poll response does not contain the expected
result-ready marker. A failed `RoutineControl` poll API call does not enter
this clear-and-result block. A failed initial start call also skips it.
NI's UDS API reference independently identifies `0xFFFFFF` as “All DTCs” in
the ClearDiagnosticInformation group parameter:
https://www.ni.com/docs/sw-UG/bundle/automotive-diagnostic-command-set-toolkit-labview-api-ref/page/uds-cleardiagnosticinformation-vi.html

This is static code evidence only; no request was sent to a vehicle. The
RoutineControl operation and DTC clear are active diagnostic actions, not
passive reads. The decompile also does not visibly check the return status of
the four subsequent result-DID reads before interpreting their buffers.
