# Suspension Calibration Decompile Notes - 2026-06-12

Scope: original extracted SDD calibration binaries under `sdd reverse engineering/extracted`, primarily:

- `SA_SuspCalib_05.dll`
- `SA_SuspCalib_06.dll`
- `SA_AirCalibration_03.dll`

These notes are from static disassembly of the original extracted DLLs. They should be validated with the J2534 MITM during a real SDD calibration run.

## High-confidence findings

### `SA_SuspCalib_05.dll` offset calibration

This DLL contains the clearest conventional suspension offset flow.

It reads current values from the RLM:

| DID | Stored field | Notes |
| --- | --- | --- |
| `0x3B03` | `FrontLeftValue` | Read value is decoded then `- 200` |
| `0x3B04` | `FrontRightValue` | Read value is decoded then `- 200` |
| `0x3B05` | `RearLeftValue` | Read value is decoded then `- 200` |
| `0x3B06` | `RearRightValue` | Read value is decoded then `- 200` |
| `0x3B35` | `FrontLeftOffset` | Read value is decoded then `- 200` |
| `0x3B36` | `FrontRightOffset` | Read value is decoded then `- 200` |
| `0x3B37` | `RearLeftOffset` | Read value is decoded then `- 200` |
| `0x3B38` | `RearRightOffset` | Read value is decoded then `- 200` |

It writes corrected offsets back as two-byte big-endian values:

| DID | Corrected field | Evidence |
| --- | --- | --- |
| `0x3B35` | corrected front-left offset | `push 0x3b35`, length `2`, calls `ISO14229Comms_WriteDataByIdentifier` wrapper |
| `0x3B36` | corrected front-right offset | `push 0x3b36`, length `2` |
| `0x3B37` | corrected rear-left offset | `push 0x3b37`, length `2` |
| `0x3B38` | corrected rear-right offset | `push 0x3b38`, length `2` |

The writer wrapper at `0x10006510` calls `SetupAppsComms.dll!ISO14229Comms_WriteDataByIdentifier`.

### Offset value encoding

The DLL treats ECU offset/read values as biased by `+200`.

Read path:

```text
decoded = raw_value - 200
```

Write path:

```text
raw_to_write = corrected_offset + 200
```

The value is written as:

```text
byte0 = raw_to_write >> 8
byte1 = raw_to_write & 0xff
```

### Direct offset calculation path

Function at `SA_SuspCalib_05.dll!0x100079B0` calculates a corrected offset from:

- current ECU offset
- entered/measured wheel height
- current ECU height value

Recovered formula:

```text
corrected_offset_unbiased = round(current_offset_unbiased + measured_height - ecu_height_unbiased)
raw_to_write = corrected_offset_unbiased + 200
```

Rounding is nearest integer using a `0.5` constant at `0x10011130`.

The calling code then checks the resulting residual height errors. If any corner error is greater than `3 mm`, calibration fails and logs:

```text
height error greater than 3mm
```

### CVD offset calculation path

There is a second calculator at `SA_SuspCalib_05.dll!0x100067D0`, logged as `calcCVDofset`.

Recovered formula:

```text
new_offset_unbiased = ecu_offset_unbiased + calculated_error - ecu_error - KCVD
raw_to_write = new_offset_unbiased + 200
```

Before adding the `+200` bias, the DLL enforces:

```text
abs(new_offset_unbiased) <= 50
```

If the check fails, it logs:

```text
CalculateCVDOffset :: The calculated values are not with in the -70 and +70 range
```

The string says `-70 and +70`, but the actual machine code compares against `0x32`, i.e. `50`.

### Tolerance/calibration state

`SA_SuspCalib_05.dll` also writes DID `0x3B5A`, length `1`, via the same write wrapper, for tolerance/calibration state.

Evidence:

```text
push 1
push 0x3b5a
call 0x10006510 -> ISO14229Comms_WriteDataByIdentifier
```

## `SA_SuspCalib_06.dll` newer routine flow

`SA_SuspCalib_06.dll` is not the same classic RLM `3B35-3B38` two-byte write flow.

It uses direct VISO14229 imports:

- `ISO14229_WriteDataByIdentifier`
- `ISO14229_RoutineControl`
- `ISO14229_ReadDataByIdentifier`
- `ISO14229_SecurityAccessRequestSeed`
- `ISO14229_SecurityAccessSubmitKey`

Important correction: some error strings say `3B3E`, `3B3F`, `3B40`, `3B41`, but the actual code pushes `0x383E`, `0x383F`, `0x3840`, `0x3841`.

It writes four 4-byte values:

| DID | Length | Notes |
| --- | --- | --- |
| `0x383E` | `4` | error string says `3B3E`, but code says `383E` |
| `0x383F` | `4` | error string says `3B3F`, but code says `383F` |
| `0x3840` | `4` | error string says `3B40`, but code says `3840` |
| `0x3841` | `4` | error string says `3B41`, but code says `3841` |

Then it starts routine:

```text
RoutineControl type 1, routine 0x301D
```

Then it polls/request-results:

```text
RoutineControl type 3, routine 0x301D
```

It expects a response status byte of `0x20`, retries up to 5 times, sleeping `500 ms` between polls.

After success, it reads and logs returned offsets from:

| DID | Logged label |
| --- | --- |
| `0x3824` | `FL Offset = %d` |
| `0x382E` | `FR Offset = %d` |
| `0x3830` | `RL Offset = %d` |
| `0x382F` | `RR Offset = %d` |

It validates returned values against a `50.0` floating-point constant at `0x100164A8`.

This looks like a newer ADCM/height calibration routine path, not the same RLM CVD offset programming flow used by `_05`.

### 2026-10-08 follow-up: returned offset encoding

Ghidra disassembly around `SA_SuspCalib_06.dll!0x100056D8-0x100058E2` confirms each read consumes four response bytes. The code assembles them in network byte order into a 32-bit word, stores that word, then loads the local word with x87 `FLD dword ptr` before logging/comparing it. Thus the four DIDs above return IEEE-754 binary32 values in big-endian byte order. The range check applies `fabs` and compares to the binary64 constant at `0x100164A8`; the DLL bytes at that address are `00 00 00 00 00 00 49 40`, which is exactly `50.0` as little-endian binary64. The SDD flow therefore validates `abs(offset) <= 50.0` for each corner.

These are calibration offsets, not the live corner-height values. This routine requires security access, writes four calibration DIDs, starts routine `0x301D`, clears DTCs, and then reads the result offsets. It is useful for understanding SDD's offset representation, but its active sequence is not a read-only polling path. The code reads the four response bytes after the API call without checking the returned data length first. The operator-entered values are explicitly labeled in mm in dialog resource 6000, and the same code passes the four corner values through `%08x` formatting and a byte parser to write them, in FL/FR/RL/RR order, to `0x383E`, `0x383F`, `0x3840`, `0x3841`. The returned offset values themselves have no unit label in this DLL. Millimetres is plausible because these are offsets computed from the entered mm measurements, but that output unit remains an inference. See `susp06_input_output_mapping.txt` and `susp06_format_0x_refs.txt`.

## Air calibration voltage values

I did not find a literal `amplitude` string in the checked suspension DLLs.

`SA_SuspCalib_04.dll` contains these strings:

```text
CM_QUAL_ADAMP
VAL_ADAMP
```

Those are not connected to a UDS calibration write. They are passed to a qualification/configuration check around `0x10008026-0x1000805B`, probably to branch behavior based on adaptive damping equipment. This looks like "ADAMP = adaptive damping", not amplitude.

`SA_AirCalibration_03.dll` does read additional DIDs and displays/scales values, including:

- `0x3B07`
- `0xD11A`
- `0xD11C`
- `0x3B6E`
- `0x3B70`
- `0x3B71`
- `0x3B72`
- `0x3B73`
- `0x3B03`
- `0x3B04`
- `0x3B05`
- `0x3B06`

For `0x3B70-0x3B73`, Air Calibration 01 and 03 multiply the returned integer by `0.025` and format it as `%.02f V`, so the UI unit is volts. Air 01 maps the readouts to controls `0x40A`, `0x408`, `0x40B`, and `0x40C` for DIDs `0x3B70`, `0x3B71`, `0x3B72`, and `0x3B73` respectively. Resource positions put these at the top-left, top-right, bottom-left, and bottom-right of the height display. Air 03 has corresponding bound controls. The DLLs do not label the DID-to-corner relationship or the physical sensors; identifying these as corner height-sensor voltages is based on adjacent height readouts and the screen layout, not DID metadata.

### 2026-10-08 Air Calibration 03 resource and read-path follow-up

The embedded dialog resource (dialog ID 4023) confirms this is a compressor/air-suspension calibration screen. Its captions include `Height`, `Pressure`, `Reservoir Valve.`, `Exhaust Valve.`, `Compressor`, `Motor Temperature`, `Compressor Temperature`, `Rear Left Valve.`, and `Rear Right Valve.` The four `0x3B70-0x3B73` reads go to distinct auxiliary value controls identified in the DDX map below. There is no amplitude caption.

The Air 03 constant at VA `0x100134A8` has bytes `9A 99 99 99 99 99 99 3F`, IEEE-754 binary64 `0.025`. Cross-references from the Air 03 `%.02f V` format string lead into the timer handler that reads `0x3B70-0x3B73`; Air 01 disassembly independently shows each DID multiplied by `0.025` and passed to that same format string. The helper (`FUN_100065B0`) initializes its response length to zero, calls `ISO14229_ReadDataByIdentifier`, and folds all returned data bytes into a big-endian integer. It does not enforce a per-DID byte width. This proves the SDD display scale and unit, but not the payload width, sensor identity, or corner-to-DID mapping.

### Air Calibration 01 DDX binding map

Decompiling the dialog's `DDX_Control` method (`FUN_100061D0`) maps the data handler's `CWnd` member offsets to concrete dialog resource IDs. The embedded dialog resource is ID 4000; positions below are resource coordinates.

| DID | Handler conversion/display | Air 01 control | Air 03 control | Dialog layout context |
| --- | --- | --- | --- |
| `0x3B03` | subtract 200; display mm | `0x401` | `0xFCF` | Left/top Height value (`0x400` label) |
| `0x3B04` | subtract 200; display mm | `0x403` | `0xFD3` | Right/top Height value (`0x402` label) |
| `0x3B05` | subtract 200; display mm | `0x405` | `0xFE8` | Left/bottom Height value (`0x404` label) |
| `0x3B06` | subtract 200; display mm | `0x407` | `0xFF1` | Right/bottom Height value (`0x406` label) |
| `0x3B70` | multiply by 0.025; display V | `0x40A` | `0xFDA` | Left/top auxiliary value, beside the front-left group |
| `0x3B71` | multiply by 0.025; display V | `0x408` | `0xFD5` | Right/top auxiliary value, beside the front-right group |
| `0x3B72` | multiply by 0.025; display V | `0x40B` | `0xFF3` | Left/bottom auxiliary value, beside the rear-left group |
| `0x3B73` | multiply by 0.025; display V | `0x40C` | `0xFEA` | Right/bottom auxiliary value, beside the rear-right group |
| `0x3B07` | direct integer; `%d kPa` | `0x3F1` | — | Value immediately under the `Pressure` label (`0x3F0`) |
| `0x3B6E` | multiply by 0.005; display V | `0x40D` | — | Second value in the Pressure panel |

The DID-to-control bindings are direct from `FUN_100061D0` and `FUN_10006880`; coordinates and captions are exported in `air01_dialog_4000_controls.txt` from embedded dialog resource 4000. The cross-variant control and corner-position mapping is summarized in `air01_air03_voltage_did_control_map.txt`. The position-based front/rear and left/right grouping is strongly suggested by the neighboring labels (`Front Left Valve`, `Front Right Valve`, `Rear Left Valve`, `Rear Right Valve`) and the four Height readouts, but the DIDs are not explicitly named with corner labels in code. The 3B70-3B73 values are therefore best described as corner-position voltage values, likely height-sensor signal voltages; their exact sensor wiring/identity remains unproven. `0x3B6E` is explicitly displayed in volts within the Pressure panel, consistent with a pressure-sensor voltage, but SDD does not name the physical transducer.
### Air Calibration 01 slider actuation map

The dialog message handler maps slider control IDs through a lookup table and dispatches eight 2-byte IOControl commands. The slider labels and controls map directly to eight DIDs: FL `0x3B29`, FR `0x3B2A`, RL `0x3B2B`, RR `0x3B2C`, reservoir `0x3B2D`, exhaust `0x3B2E`, front cross-link `0x3B2F`, and rear cross-link `0x3B30`. Each command payload is `[0x03, slider_position_low_byte]`. The handler gets the current trackbar position with `SendMessageA(..., 0x400, 0, 0)` and copies the low byte into the payload; `FUN_10005A30` forwards it to `ISO14229_IOControlById`. This establishes the SDD command bytes and control mapping, but not the ECU-side meaning of mode byte `0x03` or the engineering scale/range of the slider. See `air01_slider_ioc_mapping.txt`, `air01_slider_control_handler_disasm.txt`, `air01_ioc_wrapper.txt`, and `air01_slider_value_helper.txt`.

The `0x3B03-0x3B06` path is the strongest read-only height candidate found so far. The timer handler reads each DID via `ISO14229_ReadDataByIdentifier`, subtracts 200, formats the result as `%d mm`, and writes it to one of four Height controls. Air 03 has matching DDX/layout positions with its own resource IDs: `0x3B03 -> 0xFCF` (top-left), `0x3B04 -> 0xFD3` (top-right), `0x3B05 -> 0xFE8` (bottom-left), `0x3B06 -> 0xFF1` (bottom-right). Its four voltage fields bind to `0xFDA`, `0xFD5`, `0xFEA`, and `0xFF3` in matching positions. In both variants the position order aligns with the labeled front-left/front-right/rear-left/rear-right groups, so the likely mapping is FL/FR/RL/RR respectively; this directional naming is inferred from UI placement, while the mm conversion and control binding are direct. The read path does not establish a DID payload width: the helper folds all returned bytes into a big-endian integer without a DID-specific size check. These values are distinct from the calibration offset DIDs in `SA_SuspCalib_05/06.dll`. Reusing the height reads alone is read-only; the calibration dialog's timer function also contains separate compressor IOControl logic, which should not be copied as a bundle. Air 03 cross-reference evidence is in `air03_voltage_refs.txt` and dialog resource controls are in the embedded resource table of `SA_AirCalibration_03.dll` (dialog 4023).

A separate plausibility check comes from the archived passive CAN height captures, not from paired UDS data. The recorded quick-byte medians for the four sensor lanes are: FL `157/204/247`, FR `144/190/240`, RL `149/202/246`, RR `153/202/250` for Access/Normal/Offroad. Subtracting the SDD bias of 200 gives FL `-43/+4/+47 mm`, FR `-56/-10/+40 mm`, RL `-51/+2/+46 mm`, and RR `-47/+2/+50 mm`. This lines up with Normal mode near zero and Access/Offroad near +/-50 mm, supporting the interpretation that the SDD values are ride-height offsets in millimetres. The UDS DIDs have not been captured alongside these CAN samples, so identity with the passive CAN lanes and the exact conversion remain unconfirmed. The source table is `..\Archive\height_sensor_findings.md`; source captures are `..\Archive\access-height.txt`, `normal-height.txt`, and `offroad-height.txt`.

The temperature controls have a similarly concrete binding. In Air 01, `0xD11C` is written to DDX member `+0x978` (`0x3EE`, the `C` field beside `Motor Temperature`); `0xD11A` is written to `+0xA50` (`0x3EC`, the `C` field beside `Compressor Temperature`). Air 03 maps `0xD11C` to `+0x97C` (`0xFE4`, `C` beside `Motor Temperature`) and `0xD11A` to `+0xA54` (`0xFE5`, `C` beside `Compressor Temperature`). Air 03 subtracts 40 from both readings; Air 01 subtracts 40 from `0xD11C` but displays `0xD11A` without that subtraction. The compressor-high warning is attached to the `0xD11C` motor-temperature row, so describe `0xD11C` as the motor-temperature display/interlock input, rather than simply calling it the compressor-temperature field. The Air 01/Air 03 discrepancy for `0xD11A` should be treated as variant-specific until confirmed against live SDD traffic. DDX evidence: `air01_bindings.txt` and `air03_tempcontrol_fe4.txt`.

The timer handler reads `0xD11C`, subtracts `0x28` (40), and if the result is above `0x95` (149), shows `@LR_COMP_TEMP_HIGH_COOL_CONT`; otherwise it attempts IOControl `0x3B42` with the compressor command data. The threshold therefore trips at a displayed value of 150 deg C or above. DDX bindings map this reading to the `Motor Temperature` row in both Air 01 and Air 03; the compressor cooling warning/interlock is associated with that motor-temperature value. The response width is not checked. This is control logic, not a suitable passive polling recipe.

Air Calibration 01 has a related, but nonidentical, compressor path. In timer handler `FUN_10006880`, SDD reads `0x3B07` and formats the returned integer with `%d kPa` for display, directly identifying this value as pressure in kPa in this SDD UI. Disassembly at `0x10006C74-0x10006CA4` confirms `3B07` is the value passed to that formatter, then compared to `0x708`; the branch is taken at values of 1800 kPa or above. SDD then sends IOControl `0x3B42` with a 9-byte buffer; on a successful response it raises a localized warning using key `@LR_GALL_TEMP_HIGH_VENT_SYS`. The same handler separately reads `0x3B6E`, multiplies the raw integer by `0.005`, and formats the result with `%0.02f V`. Air Calibration 03 also reads `0x3B07` and `0x3B6E`; the field's sensor/source meaning is not established.

Air Calibration 03 has a separate error branch: if compressor IOControl `0x3B42` fails, it reads `0x3B07` and, at values `>= 300`, shows `@LR_EX_GAL_COMP_START`. This is a fallback warning condition, not an alternate pressure limit comparable to Air 01's `1800 kPa` threshold. Do not copy the compressor control sequence into passive polling. Evidence is in `air01_kpa_format_refs.txt`, `air01_kpa_call_disasm.txt`, `air01_3b70_disasm.txt`, `air01_3b70_73_disasm.txt`, `air01_3b72_73_disasm.txt`, `air01_d11_3b6e_disasm.txt`, `air03_voltage_refs.txt`, `air01_bindings.txt`, and `air03_tempcontrol_fe4.txt`; Air 01 resource coordinates are in `air01_dialog_4000_controls.txt`. UI label initialization is in `air01_pressure_strings.txt`.
### `0x3B42` compressor IOControl payloads

Both Air 01 and Air 03 pass length 9 to IOControl `0x3B42`. Air 01's high-pressure branch sends `03 00 00 00 00 01 00 00 00`. Air 03's branch that arms timer 2 sends `03 01 00 00 00 01 00 00 00`; its alternate branch, which kills timer 2, sends `03 00 00 00 00 01 00 00 00`. The timer branch context supports a likely run/stop interpretation, but the ECU-side semantics of the bytes are not defined by these DLLs. Full buffer construction is recorded in `air01_air03_3b42_payloads.txt`.

Other non-offset read/display values in `SA_AirCalibration_03.dll`:

| DID | Static behavior |
| --- | --- |
| `0xD11C` | read, subtracts `0x28` / 40, displayed beside Motor Temperature; compressor cooling interlock at >=150 deg C |
| `0xD11A` | Air 03 subtracts `0x28` / 40 and displays beside Compressor Temperature; Air 01 displays raw without bias |
| `0x3B07` | read, compared against `0x708` / 1800; if high enough, sends IOControl `0x3B42` |
| `0x3B6E` | Air 01/03 read, multiply by `0.005`, format as volts; sensor meaning unknown |

`0x3B70-0x3B73` are four corner-position voltage fields in the Air Calibration 01/03 dialogs, each scaled by `0.025`. Air 01 DDX bindings place them beside the four corner Height/valve groups, supporting a likely height-sensor-voltage interpretation. The corner order is layout-derived, and the exact sensor wiring remains unproven.

## Practical live-test target

### Height movement sequence

The "jack it up to off-road, then drop to normal" behavior is present in the calibration DLLs.

In `SA_SuspCalib_01.dll`, the main calibration flow calls the height-change helper at `0x10009180` like this:

```text
call ChangeHeight(..., ..., value=2)  ; helper places 02 in the second 3B56 parameter byte
...
call ChangeHeight(..., ..., value=1)  ; helper places 01 in the second 3B56 parameter byte
```

The helper writes DID `0x3B56` using `ISO14229Comms_IOControlById`:

```text
IOControl 0x3B56, length 2, data: 03 <height_mode>
```

Then it reads DID `0x3B3C` and treats nonzero status as target reached. The log string is:

```text
Changeheight -> target height reached ok
```

In `SA_SuspCalib_05.dll`, the equivalent `CX351_Suspension::RideHeight` path starts at `0x10007430`. It reads `0x3B3B` as the ride-height/status DID, then uses the same `0x3B56` IO-control demand path from the UI/timer handler around `0x10005D30`.

The height movement helper is separate from the offset calculation. In `_05`, the calibration driver calls:

```text
0x100078E0  ; read 3B03-3B06 and 3B35-3B38
0x10007A30  ; calculate/validate direct corrected offsets
```

For the CVD comparison path, it reads two snapshots with `0x100078E0` and then calls:

```text
0x10007D70  ; calculate CVD-derived offsets and range-check them
```

Relevant commands to watch in the MITM:

```text
2F 3B 56 03 02   ; demand off-road/high height
22 3B 3C         ; older status/target-reached poll
22 3B 3B         ; _05/CX351 ride-height status poll
2F 3B 56 03 01   ; demand normal height
```

There is also a pre/control-state write path using `0x3B55`:

```text
2F 3B 55 03 xx
```

That appears to set height-control/ECU-control state before requesting height movement.

### `0x3B56` request-byte cross-check

Decompiling the `_05` timer handler at `0x10005CA0` resolves the byte selection more clearly than the old shorthand above. For timer 1, it builds a two-byte IOControl parameter with byte 0 fixed to `0x03`; byte 1 is `0x02` when the displayed action matches the high-ride-height label (`@VEH_TO_HIGH_RIDE_HEIGHT` on X351, `@VehToOffRoad$M` otherwise), and `0x01` otherwise. The wrapper at `0x10005900` passes that buffer to `ISO14229Comms_IOControlById` for DID `0x3B56` with parameter length 2. This directly supports `2F 3B 56 03 02` for the high-ride-height action and `2F 3B 56 03 01` for the other/standard-height action in these flows.

An independent Arc Calibration path at `0x10004A80` logs `Request standard ride hght` and calls IOControl for `0x3B56` with the little-endian local word `0x0103`, i.e. parameter bytes `03 01`. Together with the `_05` label comparison, this supports `03 01` = standard/normal and `03 02` = high/off-road in the inspected SDD flows. The `_01` calibration driver also calls its helper with matching values 2 then 1; the helper copies that value into the second parameter byte.

There is a conflicting diagnostic string in `_05` at `0x10011D38`: `X351 vehicle, hence sending 00 for normal and 01 for offroad height`. The decompiled timer handler still constructs literal parameter bytes `03 01` / `03 02`; the string may describe an internal zero-based mode or another layer, so it is not evidence that the transmitted second byte is 00/01. The archived `0x3B56 (Normal=0, Offroad=1, Access=3)` note is not supported by these inspected call sites. No inspected `0x3B56` call establishes an Access value of 3; treat that value as unverified until another direct SDD path or capture confirms it.

Evidence artifacts: `susp05_3b56_handler_decompile.txt`, `susp05_ioc_wrapper_decompile.txt`, `arc_4aee_function.txt`, and `_disasm_susp01_height.txt`.

### Neighboring `0x3B55` control-state request

The `_05` wrapper at `0x100065E0` sends DID `0x3B55` with a two-byte parameter `[0x03, state]`; its caller supplies `state`. In the `CX351_Suspension` constructor (`0x10008270`), the log text `FreezeLeveling nstate=3` immediately precedes a call with state 3. The same function later logs `FreezeLeveling nstate=0` and calls it with state 0. `CalibrationCorrect` also emits these named states around its correction flow. This establishes that 0 and 3 are used as `0x3B55` control-state values in suspension calibration. It does not establish that those values are target-height positions for `0x3B56`; conflating the adjacent DIDs is a plausible source of the legacy `0x3B56` mapping, but the origin of that archive entry is not proven.

Evidence: `susp05_3b55_caller_decompile.txt`, `susp05_3b55_wrapper_decompile.txt`, and `susp05_3b55_callers.txt`.

### `0x2B0C` lateral-acceleration calibration gate

The same `_05` constructor reads DID `0x2B0C` after the `0x3B55` state-0 request. The code combines the first two response bytes as an unsigned big-endian integer, multiplies by the double constant at `0x10012298` (`0.004`), takes the absolute value, and compares against the double constant at `0x10012450` (`0.05`). Values at or above `0.05` trigger the warning that the lateral-acceleration signal is outside range and may cause unacceptable vehicle lean; the other branch logs `Lateral acceleration within 0.05`. With the implemented scale, raw values 12 and 13 yield `0.048` and `0.052`, respectively, so the integer threshold begins at 13 counts.

The call initializes its response buffer and length, calls `ReadDataByIdentifier`, and logs the return code, but the decompiled control flow does not branch on that return code before converting and evaluating the two bytes. Thus this is the SDD's code path and cutoff, not proof that a failed or short ECU response is handled correctly. The code calls the measured value lateral acceleration but does not label its physical unit; interpreting `0.05` as g or another unit would require an external DID definition or captured validated response.

Evidence: `susp05_2b0c_refs.txt` contains the decompilation; `susp05_2b0c_listing.txt` shows the two `MOVZX` byte loads, big-endian combine, `FMUL` by `0x10012298`, `FABS`, and compare with `0x10012450`. The constants were read from the corresponding addresses in `SA_SuspCalib_05.dll` as little-endian IEEE-754 doubles.

`SA_SuspCalib_02.dll` contains both axis checks in the same main calibration flow (`FUN_10009120`): DID `0x2B12` is labeled longitudinal acceleration and DID `0x2B0C` lateral acceleration. Both are converted by `FUN_10008790` from the first two response bytes using the same `0.05` magnitude threshold; the helper uses scale `0.01` when called for `0x2B12` and `0.004` for `0x2B0C`. That gives raw integer cutoffs of 5 and 13 counts respectively, at which the SDD shows the corresponding pitch or lean warning. The text does not identify the physical unit for either scale. Its longitudinal warning directs correction through the broadcasting ECU (identified as the EPB controller on current vehicles); its lateral warning identifies the SCS controller. These strings are service guidance, not proof that the UDS DID is sourced directly from those ECUs: the code reads both DIDs from its configured RLM diagnostic channel. The archived vehicle notes report longitudinal acceleration/deceleration appearing on CAN after EPB replacement, but the CAN ID and relationship to DID `0x2B12` remain unconfirmed (`../Archive/NEXT_STEPS.md`).

This `_02` flow also makes the neighboring control sequence explicit: it logs `un freeze vehicle movement` before calling the `0x3B55` helper with parameter `[03,00]`; then logs `return vehicle movement to ecu control` before writing `0x3B55` with a one-byte `[00]` parameter; then logs `set operational mode to normal` and calls the `0x3B51` helper with state `0`. The `0x3B51` helper writes one byte and its error strings distinguish state `2` as calibration from the normal path; its caller uses `2` while entering calibration and `0` when returning to normal. Thus `0x3B51` is the SDD's ECU operational-state control in this plugin, separate from target-height DID `0x3B56`.

The `_04` main routine (`FUN_10007EF0`) independently reads both DIDs and applies the same conversions and `0.05` threshold. Its double constants decode as `0.01` for `0x2B12`, `0.004` for `0x2B0C`, and `0.05` for the limit. This verifies the paired acceleration check in both `_02` and `_04`; `_05` has the lateral check only in the inspected call sites. In both `_02` and `_04`, the read return code is logged but the code proceeds to convert the buffer without a success or length check; the buffers are zeroed before each read, so a failed read can fall through as a zero-valued measurement. A raw-byte search appeared to find `0x2B12` in `_01`, but that byte pattern at file offset `0xFDBA` belongs to a relative `CALL` displacement (`E8 12 2B 00 00`), not a DID argument; Ghidra found no `0x2B12` immediate reference in `_01`.

Evidence: `susp02_2b0c_refs.txt`, `susp02_accel_conversion.txt`, `susp02_ioc_wrapper.txt`, `susp02_unfreeze_request.txt`, `susp02_normal_mode_request.txt`, `susp02_3b51_callers.txt`, `susp04_2b0c_refs.txt`, and `susp01_2b12_false_positive.txt`.

### RLM MDX metadata cross-check

The extracted JLR `CipherTool` (`CipherTool.class`) decrypts `MDX_RLM.exml` to `MDX_RLM.exml-decrypted`. That XML identifies itself as `RCM MANUALLY CREATED MDX FILE`; its complete `DATA_IDENTIFIERS` list contains only DID `0x3B51`, named `ECU Operational Mode`, with `BYTE_SIZE` 1. It also lists routine `0x0202` as `Self Test`. This independently confirms the one-byte name and size for `0x3B51` used by the `_02` plugin. It is a minimal manual stub, so its failure to list `0x2B0C`, `0x2B12`, `0x3B55`, or `0x3B56` is not evidence those IDs are absent from the ECU or a complete SDD profile; those IDs are established by DLL call sites above.

The current workspace contains only a few decrypted EXML outputs, not the 2,033-file set claimed in `Archive/SESSION_STATUS_2026-06-12.md`. `MDX_RLM_test.exml-decrypted` is byte-identical to the encrypted `MDX_RLM.exml` layer; decrypting that layer yields the same manual stub. The actual physical units and authoritative definitions for the acceleration DIDs remain unavailable in the preserved RLM MDX files.

Evidence: `extracted/MDX_RLM.exml-decrypted`, `extracted/MDX_RLM_test.exml-decrypted`, and SHA-256 comparison of the encrypted/intermediate/decrypted files.

For a classic RLM offset calibration, the MITM should look for:

```text
22 3B 03
22 3B 04
22 3B 05
22 3B 06
22 3B 35
22 3B 36
22 3B 37
22 3B 38
2E 3B 35 xx xx
2E 3B 36 xx xx
2E 3B 37 xx xx
2E 3B 38 xx xx
2E 3B 5A xx
```

For the newer `_06` flow, the MITM should look for:

```text
2E 38 3E xx xx xx xx
2E 38 3F xx xx xx xx
2E 38 40 xx xx xx xx
2E 38 41 xx xx xx xx
31 01 30 1D ...
31 03 30 1D ...
22 38 24
22 38 2E
22 38 30
22 38 2F
```

For voltage display candidates with physical source still unconfirmed:

```text
22 3B 70
22 3B 71
22 3B 72
22 3B 73
```

## Confidence

- High: Air Calibration 01/03 periodically read `0x3B03-0x3B06`, subtract 200, and display four corner-position heights in mm. Exact response width and physical corner names are not encoded in the caller.
- High: `_05` offset read/write DIDs, +200 bias, two-byte big-endian writes, 3 mm residual check.
- High: `_06` routine `0x301D`, write DIDs `0x383E-0x3841`, read DIDs `0x3824/382E/3830/382F`, +/-50 validation.
- High: SDD converts `3B70-3B73` to volts using `0.025` per raw count in both Air Calibration 01 and 03; Air 01 DDX maps these fields to four corner-position controls. Medium: they are likely height-sensor voltages; exact sensor/wiring and corner-to-DID order remain layout-based rather than explicitly named.
- Low: vehicle/model applicability without SDD selecting the actual DLL during a live session. The MITM trace is the deciding evidence.
A cross-check of `SA_AdcmCalibration_01.dll` found no Ghidra scalar/immediate references to result DID `0x3824`; a raw hit at file offset `0x257c` is an x86 stack displacement (`LEA EDX,[ESP + 0x38]`), and its sole dialog resource is a generic progress screen. This neighboring plugin does not resolve the output unit. See `adcm01_3824_crosscheck.txt`.