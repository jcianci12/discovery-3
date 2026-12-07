ADCM calibration gate: DID 0x2B40
=================================

Target: `extracted/SA_AdcmCalibration_01.dll` (PE32 x86)
Ghidra project: `ghidra_project/AdcmReview`
Evidence: `adcm_uds_caller_context.txt`, `adcm_uds_caller.txt`

Call path
---------
The caller in `MainRoutine` constructs module key `ADCM_SYSTEM_A` and opens a
calibration dialog configured with routine ID `0x3008`. The dialog starts the
routine with `RoutineControl` subfunction `0x01` and polls it with subfunction
`0x03`. Before starting it, the dialog calls `FUN_100057D0`, which tries
extended session `0x03` up to six times, requests a seed at security level 1,
loads five bytes from `ALGDATA_GetData` using the index at object offset
`+0x118`, computes the key with `SECALG_GetSecurityKey` selector `0x20`, and
submits it. The key calculation is only performed when the returned seed is
nonzero.

The routine-result timer calls `RoutineControl` subfunction `0x03`, then
requests default session `0x01`. Response byte zero is handled as: `0` closes
the dialog successfully, `1` displays `@RoutineCompFail$I`, and `2` displays
`@LR_F_ROUTINE_ABORTED`. On successful dialog completion, `MainRoutine`
reconnects to `ADCM_SYSTEM_A` and calls `FUN_100057B0` with DID `0x2B40`. The
wrapper at `0x100057B0` forwards directly to
`ISO14229_ReadDataByIdentifier`; it adds no scaling or interpretation.

The caller treats the returned data as a variant selector. It logs each byte
up to the returned length, then examines byte zero:

| Returned byte 0 | SDD branch / message key |
|---:|---|
| `0` | `@J_I_DEFAULT_CAL_ADCM_DISABLED`; abort this calibration path |
| `1` | `@J_I_SC_FIXED_ROOF_CAL` |
| `2` | `@J_I_SC_FOLDING_ROOF_CAL` |
| `3` | `@J_I_NA_FIXED_ROOF_CAL` |
| `4` | `@J_I_NA_FOLDING_ROOF_CAL` |
| Any other value | `@J_I_PARAM_INVAL_VALUE`; abort this calibration path |

The four nonzero recognized values are then passed to the same message/display
helper. If `ReadDataByIdentifier` reports failure, control goes to the
communication-failure path instead of interpreting the selector.

Limits
------
This is direct evidence that SDD runs security access and routine `0x3008`
before using DID `0x2B40` to choose panoramic-roof calibration handling for
`ADCM_SYSTEM_A`. The property index used for the five-byte security record and
the ECU's physical address depend on platform XML that is absent here. The
decompile uses the returned length for its logging loop, but does not visibly
guard the subsequent byte-zero read with a `length > 0` check. The extract
therefore establishes the expected one-byte selector semantics, but does not
establish response length validation or a live vehicle value.

This plugin contains an active calibration routine before the DID read. Do
not treat the flow as a passive dashboard query or issue its routine/security
operations to reproduce it.

Additional decompilation artifacts: `adcm_calibration_flow.txt`,
`adcm_calibration_dialog_ctor.txt`, `adcm_routine_calls.txt`,
`adcm_routine_callers2.txt`, `adcm_security_helper.txt`, and
`adcm_dialog_base_ctor.txt`.
