Arc ODST calibration: multi-module stage flow
=============================================

Target: `extracted/SA_Arccalibration_01.dll` (PE32 x86)
Ghidra project: `ghidra_project/SDD_Analysis`
Primary decompile: `arc_79cd_function.txt` (`FUN_100071E0`)
Helper decompiles: `arc_dtc_list_helper.txt`, `arc_routine_wrapper.txt`

This is an active calibration procedure, not a passive live-data path. The
following describes static code behavior; no diagnostic requests were sent.

ARCM gate and routine 0x406
--------------------------
The ODST flow connects to `ARCM_SYSTEM_A` and calls `FUN_1000D650` to obtain a
DTC list. That helper calls `ISO14229_ReadDTCInformation_01` and
`ISO14229_ReadDTCInformation_02` with subfunction `0x0C`. The caller proceeds
only when the list contains exactly one record and its code is `0x5A0052` or
`0x5A0054`. These numeric codes are directly observed; their fault descriptions
were not recovered in the analyzed artifacts.

For either accepted code, the flow:

1. Calls the security helper on the ARCM channel with selector `0x20` and
   argument `1`.
2. Writes byte `0x01` to DID `0xD119`.
3. Runs routine `0x0406` through `FUN_10003040`. That wrapper starts the
   routine with subfunction `0x01`, then polls with subfunction `0x03` until a
   non-pending response/result or an error; it treats `0x901` as a response
   that should be polled again and retries when the API returns `0x21`. The
   wrapper interprets result bytes `0x01` and
   `0x02` specially for routine `0x3010` (as failure returns) and `0x02`
   specially for `0x3018`. It contains no corresponding result-byte branch
   for `0x0406`; for that routine, a successful non-pending response returns
   success from the wrapper. This identifies the SDD's software gate, not the
   ECU routine's underlying effect or result semantics.
4. If the preceding calls succeed, issues ECU Reset subfunction `0x01` and
   sleeps for 1500 ms.

The code then reconnects to ARCM and reads DTCs again. It continues to the
next stage only when exactly one record remains and its code is `0x5A0054`.

RLM height stage
----------------
The next stage's operator text includes keys for flat/level ground, normal
air-suspension height, and an empty vehicle with doors closed. It connects to
`RLM_SYSTEM_A`, calls the same security helper with selector `0x20` and
argument `1`, then starts TesterPresent.

The DLL sends IOControlById for DID `0xF40C` with a three-byte payload whose
memory-order bytes are `03 1F 40`, then writes byte `0x01` to DID `0x3B5A`.
It calls `FUN_10004A80`, which issues IOControl DID `0x3B56` with bytes
`03 01` (the standard-height request in the inspected Arc and suspension
flows). After a successful request, the helper starts a 60-second timer and
polls DID `0x3B3D` until its first response byte is `0x2C` or a timer flag is
set. `FUN_10008C50` handles timer event 5 by killing the timer and setting
that flag, providing a 60-second exit path when the timer event is processed.
If the flag is set, it waits another three seconds. It then polls DID
`0x3B08` once per second: a zero first response byte ends the poll with status
zero; a nonzero diagnostic API return is passed back; and more than 120 polls
returns status `2`. The user-abort flag `DAT_1002cb6c` also exits this second
poll after its one-second sleep. The helper can return the last API status
(`0` after a successful read) even if `0x3B08` is nonzero, but the outer
caller checks the abort flag and branches to cleanup instead of advancing.
The abort callback is wired into a dialog labeled `@PressTkAbort$I` /
`@J_I_ABORT_BY_USER`; it sets `DAT_1002cb6c` to 1 and `DAT_1002cb68` to
`0x63`. This is distinct from the timer flag at object offset `0x3070`. The
caller records `@J_I_FAIL_STAND_RIDE_HGHT` only for nonzero helper status. It
then sends IOControl DID `0x3B55` with bytes `03 03`, and logs “Stop
Movement.”

The helper's decompiled C artifact has an incorrect `void` return annotation;
its Ghidra instruction listing shows it returns the status in `EAX`, which is
consumed by the caller's nonzero check. This does not identify the physical
meaning of `0x3B3D` byte `0x2C`, `0x3B08`, or the `0xF40C` IOControl payload.
See [the stand-ride helper trace](arc_stand_ride_helper.md), its
[`FUN_10004A80` instruction listing](arc_4a80_listing.txt) and
[function tail](arc_4a80_tail_listing.txt), and the timer handler references
in `arc_3070_refs.txt`; the abort callback is shown in
[`arc_10001c40_listing.txt`](arc_10001c40_listing.txt).

Return to ARCM and PCM branch
-----------------------------
After the RLM stage, the procedure reconnects to `ARCM_SYSTEM_A`, calls the
security helper again, runs routine `0x3010`, and checks the ARCM DTC list for
exactly one `0x5A0054` record before continuing. The later branch connects to
`PCM_SYSTEM_A`; depending on a UI option, it either waits for engine operating
temperature and starts routine `0x4004` with bytes `17 70`, or uses IOControl
DID `0x096E` with bytes `03 17 70` on the non-MY12 path. These are active
calibration commands, so their presence is evidence about the workflow, not a
recommendation to replay them.

What remains unresolved
-----------------------
The analyzed artifacts do not identify the service calibration names for DTCs
`0x5A0052` and `0x5A0054`, the platform-specific ECU addresses, or the
vehicle-side effects of the `0xF40C` and `0x3B5A` commands. The address and
module properties come from absent vehicle XML. Treat any assignment of those
DTCs or command payloads to a physical fault/function as unverified.
