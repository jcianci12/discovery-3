# Ghidra Findings: Engine Related SDD Calibration DLL

Date: 2026-10-08
Target: `extracted/SA_Arccalibration_01.dll`
Tool: Ghidra 12.1.4 headless, PE loader `x86:LE:32:default:windows`
Ghidra project: `ghidra_project/SDD_Analysis`
Decompiler evidence: `arccal_ghidra_refs.txt`
Targeted follow-up evidence: `f405_arccalib_refs.txt`, `arc_1ac_refs.txt`, `arc_d450_function.txt`, and `arc_temperature_timer.txt`

Follow-up comparison: `SA_ArcEcuCalibration_01.dll` was imported and analyzed in Ghidra project `ghidra_project_powertrain/Powertrain_Review`; evidence is in `arcecu_powertrain_refs.txt`, `arcecu_f45c_refs.txt`, `arcecu_f405_refs.txt`, `arcecu_f40c_refs.txt`, and `arcecu_3b68_refs.txt`. Channel setup follow-up: `arc_base_channel_function.txt`, `arc_vehicle_variant_function.txt`, `arc_load_properties_function.txt`, and `arc_pcm_config_function.txt`.

## Recovered behavior

The Arc calibration flow uses the SDD ISO-14229 UDS API and contains these engine-related accesses:

| Evidence | Behavior | Confidence / limits |
|---|---|---|
| `ISO14229_ReadDataByIdentifier(..., 0xF40C, ...)`; subsequent `CONCAT11(data[0], data[1])`; log `EngineRpm = 0x%x` | Reads a two-byte big-endian value from DID `0xF40C`, labels it EngineRpm, and checks it against `0x1450` (5200) and `0x1A90` (6800) for a non-MY12 path. | High that DID is used as RPM and bytes are combined big-endian; the threshold is a calibration precondition, not a general conversion specification. |
| `ISO14229_ReadDataByIdentifier(..., 0x3B68, ...)`; combines the first two bytes big-endian; log `Read Pressure[%d] %d`; accepts values below 800 | In the Arc ODST calibration flow, retries this pressure check until the raw value is below 800, then proceeds toward routine `0x3018`. | High that SDD reads the DID and applies the threshold; no response-length check, physical scale, sensor identity, or evidence that it is oil pressure. Treat as raw calibration precondition only. |
| `ISO14229_RoutineControl(channel, 1, 0x4004, ...)` with bytes `0x17,0x70` | Starts UDS routine `0x4004` in the engine calibration flow after an engine operating-temperature precondition; subsequent code logs “Rev engine”. | High that the routine is started; do not replay this calibration operation as part of a read-only dashboard. |
| String `Engine did not reach operating temperature` in the routine path | SDD gates an engine calibration step on an operating-temperature condition. | Does not show an oil-temperature DID or provide a numeric oil-temperature value. |

### Coolant temperature DID `0xF405`

Further Ghidra tracing found that the temperature-dialog constructor (`FUN_1000c0b0`, class `CTemperatureDlg`) stores DID `0xF405` and a `0x4B` (75 °C) threshold. Its timer handler (`FUN_1000c710`) reads the DID once per second through `FUN_1000d450(channel, DID, ...)`; the wrapper decompiles directly to `ISO14229_ReadDataByIdentifier`. The handler converts the first returned data byte with `raw - 0x28` (40 °C), displays it, and ends the dialog when the value reaches the threshold. The dialog labels it with translation key `@J_I_ENG_COOL_TEMP` (“engine coolant temperature”). This confirms a one-byte `A - 40 °C` coolant decode; the 75 °C condition is specific to SDD's operating-temperature wait flow and should not be copied as a display limit.

### SDD channel and address setup

The dialog inherits `CSADefine_02`. Its `Connect` routine (`FUN_1000b870`) logs the diagnostic address, programming address, physical/functional CAN ID prefixes, baud rate, and identifier size as coming “from xml,” then reads the module properties before calling the ISO14229 stack. For 11-bit identifiers it calls `ISO14229_Connect_11_NORM_PHYS` with the configured diagnostic address and diagnostic address + 8 as the response address. For 29-bit identifiers it calls `ISO14229_Connect` with the configured diagnostic address and constant `0xF1`; the exact mapping from that API's arguments to final CAN IDs is not established from this decompile alone. The calibration flow refers to `PCM_SYSTEM_A`; the actual CAN IDs are not hard-coded in the DLL. This is why the PCM ECU definition is required before reproducing SDD UDS addressing on the ESP32.

The preceding `GetXMLConfigFile` routine (`FUN_1000a9a0`) obtains the selected vehicle model/year/type/subtype from `CContextVehicle`, asks it to `DetermineXMLFiles` and `GetSchemaFilePath`, and passes config keys `XML_CONFIG_MODEL` and `XML_MODULE_DATA_PATH` to `CConfigCheck`. More detailed tracing of `FUN_1000b2f0` (`SetXmlPlatform`) shows it selects a platform filename from model/year (including year-specific aliases) and logs the resulting path as `<schema path>\<platform>.xml`. In this function, the `L319` aliases are for MY10 and MY12; MY07 has no alias, so a 2007 L319 is expected to use `L319.xml` (inference from the branch table). It then calls `FUN_10012bf0` to parse that file. The parser selects an entry under `//network_architecture/network` by matching its `net_id` to the selected module's network ID, then reads `main_net`, `protocol`, `type`, `can/rate`, `can/identifier`, and `addressing/can_iso15765/normal_fixed/can_id_prefix`. This is the concrete source of the communication settings passed into the ISO14229 channel. A profile filename search finds no `L319.xml`; the only similarly named extracted file is `L319_Service_Errant_File.xml`, a build/features list without this network definition.

The imported `GetDataXML.dll` provides `CContextVehicle::GetSchemaFilePath`, `DetermineXMLFiles`, and vehicle/session path methods, but `GetDataXML.dll` is not present in the extracted directory or current local file search. `VISO14229.dll`, which implements the imported ISO14229 calls, is also missing. `Registry.XML` contains a `SchemaPath` value of `C:\Program Files\JLR\IDS\Xml` under the `IDS\SWDLTest\Settings` key; this is a path clue only, not proof that the Arc plugin's `GetSchemaFilePath` returns it. The missing dependency and vehicle XML are needed to confirm the live path and ECU address values.

The extracted `L319_Service_Errant_File.xml` is a 2007 service-action BOD: its ECU records are for DSM, HCM, PAM, PBM, SASM, TMC, TMCM, and Z-CP. It contains some `NodeAddr` and bus `Protocol` fields for those service-action parts, but no PCM/ECM record or `network_architecture` definition. Those node addresses are not evidence for the PCM's SDD diagnostic CAN IDs. `Security .exml-decrypted` has `L319_PCM_DV6` security-group references, but not the PCM's network address or live-data DID definitions.

The repository has a J2534 MITM shim prepared to capture SDD `PassThruWriteMsgs`, but no `C:\j2534_mitm_log.txt` exists on this host. A scan of the archived CAN text captures finds no UDS positive replies for `F405`, `F40C`, or `3B68`, nor Mode 01 oil PID `5C`. Thus current captures do not provide the missing address or a live oil-temperature response.

### Arc ODST multi-module calibration flow

Decompilation of `FUN_100071E0` in `SA_Arccalibration_01.dll` uncovered a staged sequence across `ARCM_SYSTEM_A`, `RLM_SYSTEM_A`, and `PCM_SYSTEM_A`. The ARCM stage reads DTCs through UDS `ReadDTCInformation` subfunction `0x0C`, enters step 2 only for exactly one DTC (`0x5A0052` or `0x5A0054`), writes `0x01` to DID `0xD119`, runs routine `0x0406`, and then resets the ECU. The common routine wrapper polls pending responses (`0x901`) but has no routine-specific interpretation of `0x0406` result bytes; the SDD advances on wrapper success. A second ARCM DTC check gates the RLM stage; that stage uses IOControl DIDs `0xF40C` and `0x3B55` plus a write to `0x3B5A`, with UI text requiring normal suspension height on a flat, level surface and an empty vehicle with doors closed. Its stand-ride helper requests standard height, waits on `0x3B3D`, then polls `0x3B08`. The helper can return zero on the user-abort flag while `0x3B08` remains nonzero, but the outer caller checks that flag and exits through cleanup instead of advancing. The underlying DID meanings remain unknown. It then returns to ARCM and later hands off to PCM for an engine-dependent step. The exact codes' fault descriptions and physical meaning of the RLM `0xF40C` IOControl payload remain unresolved. See [the cross-module stage trace](arc_odst_multimodule_flow.md), based on `arc_79cd_function.txt`, `arc_dtc_list_helper.txt`, and `arc_routine_wrapper.txt`.

### Corrected UDS caller scan

`scan_uds_read_calls.py` scans executable sections for imports through the DLL's local `jmp [IAT]` stubs, which the earlier scanner missed. It reports five apparent `ReadDataByIdentifier` callers in `SA_Arccalibration_01.dll`: `0x10004B6C`, `0x10004BF9`, `0x10008058`, `0x10008139`, and the generic wrapper at `0x1000D464`. Ghidra decompilation validates these: the first two read DIDs `0x3B3D` and `0x3B08` inside `FUN_10004A80`, a ride-height calibration flow preceded by `IOControlById(0x3B56)`; they are not engine vitals. The next two read `0xF40C` (EngineRpm) and `0x3B68` (Pressure) in the Arc engine calibration flow. The wrapper forwards its DID argument and has no fixed DID. Treat scanner immediate pushes as leads only; Ghidra decompilation establishes the actual call arguments.

Across all extracted DLLs, the corrected scan reports 28 apparent callers. Its immediate-push leads include `0x3B08`, `0x2B12`, and `0x2B0C` in suspension calibration DLLs, plus `0x3824`, `0x382E`, `0x3830`, and `0x382F` in `SA_SuspCalib_06`. Those are plausible suspension-plugin leads, not Ghidra-validated DID assignments or evidence for oil temperature. No `0xF45C` oil-temperature read was found in the extracted DLL code. Other generic/wrapper calls need their own Ghidra argument tracing before assigning a DID.

An ASCII and UTF-16 string scan of the extracted calibration DLLs found no oil-temperature or lubricant label. The temperature strings are `Compressor Temperature` and `Motor Temperature` in the two Air calibration DLLs, and `Temperature Display`, `Temperature message`, and the engine calibration precondition in the Arc DLL. This supports the function-level result: the extracted modules do not provide an SDD oil-temperature screen or mapping.

For a complete UDS response PDU, the expected shape is `62 F4 05 A`, followed by `temperature_C = A - 40`; the header `d3_signal_decode.h` now has a receive-only decoder for that shape. The vehicle's actual ECU response and DID support still need a read-only live capture.

An earlier hypothesis extended the observed `F405` DID pattern to `F45C` based on the standard OBD PID `5C`. That extension is not established by SDD code and has been removed from the dashboard and firmware. The extracted DLLs contain no confirmed SDD oil-temperature read; the raw-byte `F45C` hit in `SA_SuspCalib_03.dll` is an imported function pointer, not a DID. Standard OBD PID `5C` remains a separate supported-only path.

### ECU calibration DLL comparison

I also analyzed `SA_ArcEcuCalibration_01.dll` to check whether it contains a separate powertrain live-data page. Its engine-related strings and decompiled callers concern engine variant/size selection (`CM_ENGINE_TYPE`, “Request Engine Type”, and `m_szEngineVariant`); the DLL references generic `CServiceLayerChannel::GetEngineeringParameter` and setter APIs. Ghidra found no instruction immediates for DIDs `F405`, `F40C`, or `3B68`, and the string-reference scan found no oil, coolant, or temperature UI labels. This DLL is a vehicle/engine configuration selector, not evidence for engine live-data scaling. The targeted Arc calibration plugin remains the stronger source for actual engine measurements.

### Follow-up analysis of extracted `testman.exe`

I imported `extracted/testman.exe` into the same Ghidra project and ran auto-analysis plus the string-reference decompiler script. The program contains generic `Temperature`, `Pressure`, `BatteryVoltage`, and `\\Testman\\RPM` labels, but the references lead to data-table entries rather than a directly identified PCM measurement routine. It contains no oil/coolant-specific label or directly referenced instruction immediate for DIDs `F405`, `F40C`, or `F45C`; the raw byte-pattern hits for these values were data, not code references. Therefore this executable does not currently add an oil-temperature DID or conversion to the evidence. Artifacts: `testman_string_refs.txt`, `testman_f405_refs.txt`, `testman_f40c_refs.txt`, and `testman_f45c_refs.txt`.

### Follow-up analysis of `SDDConfiguration.exe`

Ghidra auto-analysis and string-reference decompilation show this executable is an installer/bootstrapper: its relevant code retrieves installer properties such as `ENGINEDIR` and `ENGINECOMMONDIR`, installs or removes the engine type library, and its resources include a missing Windows Installer engine message. It does not contain PCM/ECM live-data configuration or a useful oil-temperature path. The extracted archive contains no matching PCM XML, and a filename scan of the large OneDrive export found no SDD/JLR/VMDK/PCM/ECU entries. Artifact: `sddconfig_string_refs.txt`.

### Recovered local EXML decryptor

Static analysis of the local `exml.exe` recovered its `-decrypt file` path, embedded 24-byte `CALG_3DES` plaintext key blob, and ECB mode setting. The independent `decrypt_exml_re.py` implementation exactly matches the existing decrypted Security/MDX files. The only additional local EXML decrypted during this pass, `session_authentication.exml`, is a Java user-authentication snapshot rather than an ECU profile. The nearby file inventory still contains no `AlgData.dll` or L319 platform XML. See [the EXML decryptor trace](EXML_DECRYPTOR_REVERSE_ENGINEERING.md).

### Follow-up analysis of `SA_AdcmCalibration_01.dll`

Ghidra analysis confirmed the DLL's apparent `ReadDataByIdentifier` site is a generic wrapper at `0x100057B0`. Its caller at `0x10002720` reads DID `0x2B40` while initializing `ADCM_SYSTEM_A`, then maps the first returned byte to panoramic-roof calibration variants and error strings (`@J_I_SC_FIXED_ROOF_CAL`, `@J_I_SC_FOLDING_ROOF_CAL`, and related states). This is configuration gating for the ADCM calibration flow, not a PCM live-engine measurement. Decompile artifacts: `adcm_uds_caller.txt` and `adcm_uds_caller_context.txt`; project: `ghidra_project/AdcmReview`.

Tracing the actual `MainRoutine` shows an active stage before the DID read: the `ADCM_SYSTEM_A` progress dialog requests security with selector `0x20` at level 1 and starts routine `0x3008`. Its result polling distinguishes complete (`0`), failed (`1`), and aborted (`2`) outcomes. Only a successful dialog result proceeds to the `0x2B40` read. See [the full ADCM routine and selector trace](adcm_2b40_analysis.md) and decompiles `adcm_calibration_flow.txt`, `adcm_calibration_dialog_ctor.txt`, `adcm_routine_calls.txt`, `adcm_routine_callers2.txt`, and `adcm_security_helper.txt`.

The explicit byte values and branch outcomes are documented in [the DID 0x2B40 trace](adcm_2b40_analysis.md). The code logs the returned length but does not visibly guard its subsequent byte-zero read when the length is zero.

### Follow-up analysis of the Air calibration DLLs

The UDS reads in `SA_AirCalibration_01.dll` and `SA_AirCalibration_03.dll` resolve to calibration flows, not engine vitals. Both read DID `0xD11C`, convert the returned integer by subtracting `0x28` (40), and compare it to 150 °C; the associated translation key is `@LR_COMP_TEMP_HIGH_COOL_CONT`. This identifies a compressor-temperature protection check in the air-suspension calibration flow. The same function sends `0x3B42` through a write/control helper to command the compressor, so this flow must not be copied as a passive dashboard poll. The helper accumulates all response data bytes as a big-endian integer; the code shown does not establish the response length for DID `0xD11C`. Other read DIDs in the Air 01/03 calibration routines serve suspension calibration fields. Artifacts: `air01_uds_caller.txt`, `air01_live_dids.txt`, `air03_uds_caller.txt`, and `air03_temp_gate.txt`.

Further tracing of Air 03's timer handler shows that a successful `0x3B42` start payload (`03 01` followed by seven zero bytes) schedules a 10- or 60-second timer; the timer calls the same temperature-gated function again, which reissues the start payload while its state remains zero and the gate passes. The explicit stop branch sends `03 00` followed by seven zeros. The high-temperature path only displays the cooling message and skips the start branch; it does not send that stop payload. Also, the temperature variable starts at zero, so a failed `0xD11C` read can fall through to the start branch if it remains zero. Details and caveats: [Air 03 compressor cycle trace](air03_compressor_cycle.md).

### Imported measurement and diagnostic APIs

I also inventoried imports across the extracted PE DLLs and executables. The calibration plugins expose the already traced UDS read APIs and the generic `CEngParameter` type; `testman.exe` imports generic TabComm measurement-card/value-store APIs. The import names add no oil- or lubricant-specific measurement API. This is only an import-table finding: it does not rule out XML-driven or dynamically resolved parameters, and the required support DLLs and PCM XML are not in this extraction.

### VM and Defender check

The registered VirtualBox entries still point to `C:\Users\jcian\VirtualBox VMs\JLR_SDD\JLR_SDD.vbox` and `C:\Users\jcian\VirtualBox VMs\JLR_SDD_130\JLR_SDD_130.vbox`; both directories are absent, and VBoxManage currently reports both registrations as inaccessible. The available Defender detection records do not name either VM folder or a VMDK; the historical `DTLite1230-2358.exe` entries point to a downloaded installer. Current evidence therefore does not establish that Defender removed the VM images.

Older VBoxSVC history records the SDD 130 source disk as `C:\Users\jcian\AppData\Local\Temp\opencode\sdd_extract\WinXPJLR 130 Clone-disk001.vmdk`; that temporary directory is now absent. The same log records a writable-clone attempt failing with `VERR_DISK_FULL`. This gives the former disk location and a separate VM-cloning failure, but still does not identify why `AlgData.dll` is absent from the extracted files.

## What this establishes for the dashboard

- Ghidra headless analysis works on the extracted SDD DLLs in this workspace.
- The adjacent Arc ECU calibration DLL does not expose oil/coolant live-data definitions; it selects engine variant/size through generic service-layer parameters.
- The ADCM calibration DLL's UDS read is DID `0x2B40`, used to select panoramic-roof calibration handling; it adds no engine-vitals signal.
- Air calibration uses DID `0xD11C` to guard compressor cooling at about 150 °C, but the routine also commands the compressor through a calibration write/control, so this is not a passive engine-temperature feed.
- The Arc calibration DLL confirms the PCM channel and CAN addressing fields are read from ECU XML. The actual PCM definition is absent from the extracted files, so its configured request/response IDs remain unknown.
- The DLL imports `VISO14229.DLL`, confirming that this is a UDS diagnostic path.
- It provides useful leads: `0xF40C` engine RPM, `0xF405` engine coolant temperature, and `0x3B68` pressure. It does not identify an oil-temperature signal.
- Do not send the discovered `RoutineControl 0x4004` request from the ESP32. It belongs to an active calibration flow and is not needed to display vitals.
- The files currently extracted here include RLM `MDX_RLM.exml` and generic security configuration, but no powertrain/engine ECU definition or live-data configuration. A current profile filename search finds no VM disks or matching PCM/ECM XML; previous VirtualBox logs point to the missing `JLR_SDD` and `JLR_SDD_130` VM paths but do not prove Defender removed them. The ESP32 touch browser has manual, allow-listed reads for DIDs `F405` (coolant), `F40C` (RPM), and `3B68` (raw pressure), with a configurable 11-bit request ID and the SDD-derived response-ID rule (request ID + 8). The request-ID field is blank until the correct value is recovered from the vehicle XML. `F40C` is shown as a separate SDD RPM tile using the two-byte big-endian value. DID `3B68` is shown only as a raw integer because its pressure sensor and units are unknown. No SDD oil-temperature DID is shown. Recovering the PCM/ECM definition or capturing a read-only SDD session through the J2534 proxy will establish the actual address. The firmware has not been compiled/flashed and live responses remain unconfirmed.
- The current PlatformIO project targets generic `esp32dev` and uses `WebServer`/Wi-Fi; there is no onboard TFT or touch-controller driver in that project. Its current touch UI is a browser page, so an attached-screen implementation still needs the exact LilyGO display model if that is the intended target.

## Reproduction

```powershell
& 'C:\Users\jcian\AppData\Local\ConquerorTools\ghidra\ghidra_12.1.4_PUBLIC\support\analyzeHeadless.bat' `
  '.\ghidra_project' SDD_Analysis `
  -process SA_Arccalibration_01.dll -noanalysis `
  -scriptPath '.\ghidra_scripts' `
  -postScript FindStringRefs.java '.\arccal_ghidra_refs.txt'
```
