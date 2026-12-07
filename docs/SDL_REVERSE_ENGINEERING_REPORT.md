# JLR SDD 130 Reverse Engineering Report
# Focus: L319 calibration plugins, configuration lookup, and security paths

## Executive Summary

We extracted the JLR SDD 130 VirtualBox VM, obtained the diagnostic DLLs, and analyzed them through static analysis (strings, import tables, disassembly). The SA (Service Action) DLLs are native Win32 C++ plugins that handle the UI flow and contain many UDS call sequences directly. The preserved `MDX_RLM.exml` decrypts to a manually created stub containing only DID `0x3B51` and routine `0x0202`; it does not define the detailed calibration calls or acceleration DIDs found in the DLLs. `Security .exml` is a separate security configuration file.

The plugin names do not guarantee that each flow targets the RLM. In particular, `SA_SuspCalib_06.dll` selects `ADCM_SYSTEM_A` before calling the common configuration-driven connect routine. Its diagnostic address is read from XML, so the RLM-only MDX stub does not establish the target or address for this flow.

**Security implementation:** all six inspected suspension calibration plugins use `SECALG_GetSecurityKey` selector `0x20`, but their five-byte AlgData indices vary: `0x22`, `0x42`, and `0x171` are directly observed. Suspension 04 and 05 use `0x22` with a `0x7D3` channel and `0x42` with a `0x786` channel; Suspension 06 passes `0x171` with security level 2. Air Calibration 01 uses `0x22`. `AlgData.dll`, which supplies those five-byte records, is missing from the extracted files. See [the factory and call-path trace](secalg_factory_mapping.txt) and [the suspension index map](security_plugin_index_map.txt).

## Verified Suspension Findings (2026-10-08)

Static decompilation of the suspension calibration plugins identifies two acceleration checks. `SA_SuspCalib_02.dll` and `_04.dll` read `0x2B12` as longitudinal acceleration, scale the two-byte big-endian value by `0.01`, and compare its magnitude with `0.05`; they read `0x2B0C` as lateral acceleration, scale by `0.004`, and use the same limit. `_05.dll` has the lateral check in the inspected call sites. The SDD does not provide physical units in the preserved metadata. Its warning text directs longitudinal-signal correction through the EPB controller and lateral-signal correction through the SCS controller, while the plugin reads both DIDs on its configured RLM channel.

The available `MDX_RLM.exml` decrypts to a manually created stub. Its only data identifier is `0x3B51`, one-byte `ECU Operational Mode`; it also lists routine `0x0202` Self Test. It does not document the calibration DIDs above. The suspension DLLs establish the `0x3B56` request bytes directly: `03 01` is standard/normal height and `03 02` is high/off-road in the inspected flows. See [the detailed suspension notes](SUSPENSION_CALIBRATION_DECOMPILE_NOTES_2026-06-12.md) and the decompilation artifacts alongside it.

In `SA_SuspCalib_05.dll`, the “setting height cal complete” path writes one byte (`01`) to DID `0xD119` using `WriteDataByIdentifier`; success gates the subsequent security stage. This supports calling it a calibration-stage marker in that SDD flow, while its ECU-side definition and persistence remain unknown. See [the D119 call-path note](susp05_d119_stage_marker.md).

## What We Found

### Four corner measurement calibration (`SA_SuspCalib_06.dll`)

Dialog resource 6000 labels its FL/FR/RL/RR operator inputs in mm. Ghidra analysis traces those four float inputs through `%08x` formatting and a byte parser to four-byte writes to DIDs `0x383E`-`0x3841` in matching corner order, before routine `0x301D`. The result DIDs are decoded as big-endian binary32 and checked against ±50.0. Their unit is not labeled in this DLL; mm is plausible but unconfirmed. Before connecting, `MainRoutine` selects the `ADCM_SYSTEM_A` configuration. The common `CSADefine_02::Connect` routine chooses a platform XML from the vehicle/model-year context, reads the diagnostic address and channel properties from XML, then calls ISO14229; this is not evidence that the four-corner flow uses the RLM channel. The available Security `.exml` has an `X150_ADCM` group but no `L319_ADCM` group, a possible association that remains unverified. See [the input-to-DID mapping](susp06_input_output_mapping.txt), [module lookup decompilation](susp06_module_lookup.txt), [configuration path trace](susp06_configuration_path.md), and [detailed suspension notes](SUSPENSION_CALIBRATION_DECOMPILE_NOTES_2026-06-12.md).

### Architecture
```
SDD GUI (testman.exe, SDDConfiguration.exe)
  └─ SA_AirCalibration_01.dll (UI plugin, exported MainRoutine)
       └─ ISO14229Comms_* (wrapper layer)
            └─ VISO14229.dll (UDS stack)
                 └─ J2534 Pass-Thru (monpj432.dll)
                     └─ CAN bus → RLM ECU
```

### Security algorithm factory

- `SECALG_ComputeSecurityKey` at `0x100016A0` dispatches through a factory and invokes the resulting algorithm object's first virtual method. Its selectors are `0x04` → `CNDX100Algorithm`, `0x0A` → `CX404_IPAlgorithm`, `0x1F` → `CX404_Diesel_ECMAlgorithm`, and `0x20` → `CFordCommon14229Algorithm`.
- The calibration plugins import `SECALG_GetSecurityKey` at `0x10001690`, which has a separate factory. For selector `0x20`, that factory constructs `CLegacyFordCommon14229Algorithm`.
- The exported `FORD_COMMON_14229_SECURITY` symbol is data holding selector `0x20`, not the callable function itself.
- `SA_AirCalibration_01.dll` calls `FUN_10001B40(channel, 0x20, 0x22)`. That helper loads five bytes using `ALGDATA_GetData(0x22, ..., 5)`, enters UDS session `0x03`, requests a seed, calls `SECALG_GetSecurityKey`, and submits the resulting key. This directly confirms the Air Calibration 01 flow selects the legacy Ford Common class and uses fixed-data index `0x22`.
- The six suspension plugins keep the selector at `0x20` but vary the AlgData index. Suspension 01 and 02 pass `0x22`; 03 passes `0x42`; 04 and 05 pass `0x22` for the channel created from `0x7D3` and `0x42` for the channel created from `0x786`; 06 calls `FUN_10007BC0(channel, 0x171, 0x20, 2)`. In 06, the helper reads five bytes from AlgData index `0x171`, requests a seed, computes the selector-`0x20` key, and submits it at security level 2. See [the call-site map](security_plugin_index_map.txt), [Suspension 06 helper](susp06_key_call.txt), and [its caller](susp06_key_callers.txt).
- Suspension 06 logs its AlgData argument as `PropId`. While decimal `0x22` and `0x42` coincide with Security `.exml` constant suffixes `DC0034` and `DC0066`, `0x171` is decimal 369 and no `DC0369` exists in that file; the `L319_RLM` group instead references `DC0031/DC0032`. This numeric overlap is a lead to test against the provider/schema, not proof of a mapping.
- The first virtual method of that class requires a three-byte seed and a five-byte fixed-data record. It processes a 64-bit input through a 24-bit right-shifting register initialized to `0xC541A9`, uses feedback bit `0x800000` and conditional XOR `0x109028`, then writes a three-byte key. The actual fixed-data record for index `0x22` cannot be identified without `AlgData.dll`.
- `Security .exml-decrypted` has a `L319_RLM` group at decimal index 32 with separate five-byte program and diagnostic references. The index matches selector `0x20`, while the Air 01 plugin's fixed-data index is `0x22`. Suspension 06 uses a different configuration key, `ADCM_SYSTEM_A`, and property ID `0x171`; do not apply the L319_RLM group to that flow without the missing lookup/schema evidence.
- `ModuleSecurityAccess.dll` is a separate implementation used by `SecuritySyscall.dll`; it imports `AlgData.dll`, not `SecAlg.dll`. Its `GetSecurityCodeISO14229` routine uses a five-byte record and a 64-iteration bitwise transform with initial value `0xC541A9` and conditional XOR `0x109028`. Keep this distinct from the SecAlg class path used by Air Calibration 01. See [the factory and call-path trace](secalg_factory_mapping.txt).

### UDS Services Used by Air Calibration 01
| Service | SID | Use |
|---------|-----|-----|
| DiagnosticSessionControl | **0x10** | Enter extended (0x03) or programming (0x02) session |
| SecurityAccess | **0x27** | Request seed (0x01), submit key (0x02) |
| ReadDataByIdentifier | **0x22** | Read height sensors, valve states, pressures |
| IOControlById | **0x2F** | Actuate valves, compressor, exhaust |
| TesterPresent | **0x3E** | Keep diagnostic session alive |

`SA_AirCalibration_01.dll` does not use RoutineControl in the inspected Air 01 flows; its actuator calibration paths use IOControl (0x2F). This is plugin-specific: `SA_SuspCalib_06.dll` does use RoutineControl for routine `0x301D`.

Suspension 06's routine sequence also calls `ClearDiagnosticInformation(channel, 0xFFFFFF)` after a successful poll API response, including when its expected result marker is absent. It then reads result DIDs only when the marker is present. See [the routine and DTC handling trace](susp06_routine_dtc_behavior.md). This is an active diagnostic operation; the call was identified in static decompilation and was not sent to a vehicle.

### RLM Valve / Sensor Identifiers (from DLL strings)
```
@J_I_FRONT_RIGHT_VALVE        @J_I_FRONT_LEFT_VALVE
@J_I_REAR_RIGHT_VALVE         @J_I_REAR_LEFT_VALVE
@J_I_FRONT_CROSS_LINK         @J_I_REAR_CROSS_LINK
@J_I_RESERVOIR_VALVE          @J_I_EXHAUST_VALVE
@J_I_COMPRESSOR               @J_I_COMPRESSOR_TEMP
@J_I_MOTOR_TEMP               @J_I_HEIGHT
@J_I_14229_M_DESC_RLM         (RLM module description)
```

Air Calibration 01 maps its eight sliders to IOControl DIDs `0x3B29`–`0x3B30`: FL/FR/RL/RR valves use `0x3B29`/`0x3B2A`/`0x3B2B`/`0x3B2C`, reservoir/exhaust use `0x3B2D`/`0x3B2E`, and front/rear cross-links use `0x3B2F`/`0x3B30`. Each sends `[0x03, low byte of slider position]` as a two-byte IOControl payload. The mapping is traced from slider control IDs through the DLL's dispatch table to `ISO14229_IOControlById`; see [the detailed actuator map](air01_slider_ioc_mapping.txt). The compressor `0x3B42` path is separate and sends a nine-byte buffer; Air 03 changes byte 1 between its timer-start (`01`) and timer-stop (`00`) branches. See [the payload trace](air01_air03_3b42_payloads.txt).

### Calibration Procedures
```
@J_I_COMP_10SEC_VLV_CLO_60SEC_OP  - Compressor test: close valve 10s, open 60s
@J_I_COMP_EXH_OPEN_GALL_PRES      - Open exhaust, measure gallery pressure
@J_I_CAU_GALL_PRES_AIR_DEL        - Gallery pressure air delivery calibration
```

### Diagnostic addressing observed in calibration code
The earlier `0x740/0x748` RLM suggestion was a guess based on constants in `.rdata`; calibration call sites do not support it. Suspension 04 and 05 directly create channels using `0x7D3` and `0x786`. Their surrounding calls associate security-data indices `0x22` with the `0x7D3` channel and `0x42` with the `0x786` channel. Air Calibration 01 directly calls `ISO14229_Connect_11_NORM_PHYS` with `0x7D3` and `0x7DB`. Arc code derives the paired address as configured diagnostic address plus 8. These are address arguments passed to the ISO14229 API; loose `.rdata` constants are not evidence of active targets.

### DID Candidates
Found in DLL: `0xF100` .. `0xF1F3` (Ford engineering DIDs), `0xE400` .. `0xE5E9`, `0xD900` .. `0xD9F0`, `0xE000` .. `0xE0D0`

## What You Already Have
- Working CAN capture hardware (LilyGO ESP32 at 500 kbps)
- CAN broadcast message mapping (DBC file)
- Python analysis tools (d3can.py, signal viewer)
- Height sensor data, pressure data, compressor state

## Critical Next Steps

### Step 1: Resolve AlgData index mapping
The calibration call sites now establish the requested indices, including `0x171` in Suspension 06. Determine how `ALGDATA_GetData` maps these indices to the constants in `Security .exml`. The current files do not prove a direct `DCxxxx` mapping: for example, selector `0x20` identifies the algorithm class, while the AlgData argument is a separate value. Locate `AlgData.dll` or its replacement/provider and trace that lookup before attributing any XML constant to these calls.

### Step 2: Confirm diagnostic addressing statically
The calibration plugins provide concrete address arguments: Air Calibration 01 passes `0x7D3/0x7DB`; Suspension 04 and 05 construct channels from `0x7D3` and `0x786`. Do not infer a target from the unrelated `.rdata` values `0x720`, `0x740`, `0x760`, and `0x7E0`.

### Step 3: Trace configuration and dependency paths
The `CSADefine_02` path is now traced to vehicle/model-year-specific XML files. A local `exml.exe` decryptor has been reverse engineered and reproduced in `decrypt_exml_re.py`; the decrypted files currently available do not include the L319/PCM/ADCM network profile. Locate that profile and trace how it supplies the diagnostic address and property ID. The missing `AlgData.dll` or its provider remains necessary to resolve property ID `0x171` to five bytes. See [the EXML decryptor trace](EXML_DECRYPTOR_REVERSE_ENGINEERING.md) for the exact method and current file search results.

## J2534 Emulator Option
For capturing a live SDD session without hardware, we identified the target DLL:
`C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR\monpj432.dll`

A proxy DLL that logs all PassThruWriteMsgs calls would reveal the exact UDS bytes SDD sends. This requires a C compiler (MinGW recommended).

## Files Extracted
All critical DLLs and config files are at:
`sdd reverse engineering/extracted/`

Key files:
- `SA_AirCalibration_01.dll` - Main calibration plugin
- `SA_AirCalibration_03.dll` - Variant
- `SA_AirCalibration_01.rtf` - Template documentation
- `SecAlg.dll` - Security algorithms
- `ModuleSecurityAccess.dll` - Module security wrapper
- `Security .exml` - Security configuration (encrypted)
- `MDX_RLM.exml` - RLM MDX file (encrypted, ~1KB); decrypts to a manually created stub, not a complete SDD ECU definition
- `MDX_RLM.exml-decrypted` - verified XML stub: DID `0x3B51` is one-byte `ECU Operational Mode`; only DID in its data-identifier list
- `session_authentication.exml` - Encrypted Java user-authentication snapshot; not ECU configuration
- `session_authentication.exml-decrypted` - Decrypted `UserAuthenticationDTO` snapshot; user identifier omitted from the analysis note
- `L319_Service_Errant_File.xml` - Service action data (plain text)

## 2026-06-11 Update

### LILYGO status

The plugged-in LILYGO board is visible as:

```text
USB-Enhanced-SERIAL CH9102 (COM23)
```

The current firmware streams CAN frames at `1000000` serial baud using this format:

```text
1614576 - 4c1f6b0 X 0 6 f 42 6 0 2e 87
```

This is not the older command-friendly firmware documented earlier. It appears to ignore `help`,
`stop`, `status`, and `tx ...` commands while streaming, so direct UDS transmit through this
firmware is not currently reliable.

Passive capture works:

```powershell
python .\d3can.py capture --port COM23 --baud 1000000 --duration 20 --out .\capture-lillygo-2026-06-11-1mbaud.txt --progress --no-status
python .\d3can.py stats .\capture-lillygo-2026-06-11-1mbaud.txt --limit 15
```

Result from the test capture:

```text
frames: 26162
unique_ids: 27
duration_ms: 20035
frames_per_sec: 1305.8
```

`d3can.py` now supports both the older `ID=... DATA=...` format and the current
`timestamp - id X ...` format, including filtering malformed short timestamp records.

### Direct UDS scan result

`uds_rlm.py` was updated for `1000000` baud and the current frame format. A harmless
TesterPresent scan was attempted:

```powershell
python .\uds_rlm.py --port COM23 --scan
```

No responses were received on the current candidate IDs:

```text
0x18DA2B33 / 0x18DA332B
0x742 / 0x74A at 125 kbps
0x740 / 0x748
0x7E0 / 0x7E8
0x720 / 0x728
0x760 / 0x768
0x18DA00F1 / 0x18DAF100
```

This was an earlier exploratory scan, not confirmation that these candidates came from the
SDD configuration. Because the firmware did not confirm command/TX handling, the result is
inconclusive. Later static analysis found direct calibration address arguments `0x7D3` and
`0x786`; the earlier `0x740/0x748` guess is unsupported by those call sites.

### J2534 proxy scaffold

A drop-in logging proxy has been created:

```text
sdd reverse engineering/j2534_proxy/
  monpj432.c
  monpj432.def
  j2534_types.h
  build.bat
  README.md
```

Purpose: replace the SDD VM's MongoosePro JLR `monpj432.dll` with a proxy that logs
`PassThruConnect`, `PassThruIoctl`, filters, periodic messages, and especially
`PassThruWriteMsgs` to:

```text
C:\j2534_proxy_log.txt
```

Build currently requires a 32-bit Windows C compiler. This host only has CMake installed,
so `build.bat` cannot produce the DLL here yet.

Parser for the eventual proxy log:

```powershell
python ".\sdd reverse engineering\parse_j2534_log.py" C:\j2534_proxy_log.txt
```
