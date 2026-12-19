# SDD exposed capabilities - goodies inventory (2026-12-18)

Scope: static analysis of the extracted SDD 130-era files under
`discovery 3/sdd reverse engineering/extracted/`. No diagnostic requests were
sent. Active controls below are write/IOControl operations; do not send them
without a controlled bench test. REA was used for PE/import evidence; the
function-level details come from the earlier Ghidra decompile notes in
`discovery 3/sdd reverse engineering/`.

## Highest-value items

| Capability | What SDD knows | Evidence |
|---|---|---|
| Manual EAS valve control | 8 IOControl commands: FL 0x3B29, FR 0x3B2A, RL 0x3B2B, RR 0x3B2C, reservoir 0x3B2D, exhaust 0x3B2E, cross-link front 0x3B2F, cross-link rear 0x3B30. Payload `[0x03, slider_byte]` | `air01_slider_ioc_mapping.txt`, `air01_slider_control_handler_disasm.txt` |
| Compressor command | IOControl 0x3B42, 9 bytes: `03 01 00 00 00 01 00 00 00` (run) / `03 00 00 00 00 01 00 00 00` (stop) in Air 03; Air 01 high-pressure branch uses `03 00 00 00 00 01 00 00 00` | `air01_air03_3b42_payloads.txt`, `air03_compressor_cycle.md` |
| Ride-height demand | IOControl 0x3B56, 2 bytes: `03 02` = high/off-road, `03 01` = standard/normal. (`00/01` appears only in a conflicting log string) | `SUSPENSION_CALIBRATION_DECOMPILE_NOTES_2026-06-12.md` |
| Corner height readout | DIDs 0x3B03-0x3B06 -> FL/FR/RL/RR (layout-derived); display `raw - 200` mm | `SUSPENSION_CALIBRATION_DECOMPILE_NOTES_2026-06-12.md` |
| Corner sensor voltage readout | DIDs 0x3B70-0x3B73 -> corners; `raw * 0.025 V` | same notes, `air01_air03_voltage_did_control_map.txt` |
| EAS pressure readout | DID 0x3B07 -> `%d kPa`; threshold 0x708 (1800 kPa) in Air 01; 0x12C (300) in Air 03 | `air01_kpa_call_disasm.txt` |
| Height calibration writes | Old flow: 0x3B35-0x3B38 (2-byte corrected offsets, FL/FR/RL/RR). New flow: 0x383E-0x3841 (4-byte big-endian float mm input), then routine 0x301D, read results 0x3824/0x382E/0x3830/0x382F | `susp06_input_output_mapping.txt`, `susp06_routine_dtc_behavior.md` |
| Engine identity reads | PCM DID 0xF188 software data, 0x2B40 variant data, 0xF40C RPM, 0xF405 coolant (`A-40 C`), 0x3B68 raw pressure | `GHIDRA_ENGINE_DLL_FINDINGS.md`, `arcecu_ghidra_refs.txt` |
| Module security data | 238 SecDataGroups covering L322/L319/X206/...; L319_PCM_DV6 group index 26 uses DC0027 = `08 30 61 55 AA`; L319_RLM index 32 DC0031/DC0032; L319_ARC index 45 DC0044/DC0045 | `Security .exml-decrypted`, `security_plugin_index_map.txt` |
| Security algorithms | SecAlg selector 0x04 NDX100, 0x0A X404_IP, 0x1F X404_Diesel_ECM, 0x20 Ford Common 14229 (legacy and compute variants) | `secalg_factory_mapping.txt` |
| Hidden SDD modes | Registry `OPERATINGMODES`: engineeringMode (off/on), validationMode, modePTU, modeTraining; Hotline/PC/Training session paths; J2534 path; SWDLTest | `Registry.XML` |

## 1. EAS / air suspension capabilities

Active controls (write / IOControl):

- Air valve trackbar sliders: every valve (front/rear left/right, reservoir,
  exhaust, front/rear cross-link) sent as IOControl with DID 0x3B29-0x3B30,
  length 2, payload mode byte 0x03 plus slider position.
- Compressor: IOControl 0x3B42, length 9. Air 03 arms a 10 s or 60 s timer and
  re-sends the start payload while state is zero; high motor temperature
  (0xD11C - 40 >= 150 C) shows a cooling warning and skips the start command.
- Ride-height request: 0x3B56 with `03 01` normal or `03 02` high.
- Control-state action: 0x3B55 one-byte IOControl to start/stop movement; 0x3B5A
  and 0xD119 status writes appear in the Arc/ODST sequence.
- Calibration workflow: freeze/unfreeze vehicle movement, open air spring
  valves, set ECU operational state (0x3B51 = 0/1/2), set tolerance state,
  set lateral/longitudinal acceleration checks (0x2B0C, 0x2B12 limit 0.05),
  write corrected offsets, start calibration routine, mark height calibration
  complete (0xD119 = 1), return control to ECU.
- Old calibration (SA_SuspCalib_01..05) uses DIDs 0x3B03-0x3B06 (heights),
  0x3B35-0x3B38 (offsets), 0x3B5A/0x3B51/0x3B55/0x3B56, 0x2B0C, 0x3B3B/3B3C/3B3D.
- New calibration (SA_SuspCalib_06) writes 0x383E-0x3841, runs routine 0x301D,
  clears DTCs, reads 0x3824/0x382E/0x3830/0x382F, rejects |value| > 50.0.
- ADCM plugin reads 0x2B40, runs routine 0x3008, writes 0xD119; imports
  `SA_PwrIgnition_01.dll` (ignition control).

Read-only values (candidate, live response not yet captured):

| DID | SDD meaning / scaling | Notes |
|---|---|---|
| 0x3B03-0x3B06 | Corner heights; raw - 200 mm | FL/FR/RL/RR order inferred from UI layout |
| 0x3B70-0x3B73 | Corner voltages; raw * 0.025 V | likely height-sensor signals, unproven identity |
| 0x3B07 | Pressure, `%d kPa` | 1800 kPa warning threshold in Air 01 |
| 0x3B6E | `raw * 0.005 V` | pressure-panel voltage, sensor unknown |
| 0xD11A | Compressor temperature | Air 03 subtracts 40; Air 01 displays raw |
| 0xD11C | Motor temperature | subtract 40; 150 C compressor interlock |
| 0x3B3D / 0x3B08 | Height/status poll | values 0x2C and 0 observed in SDD checks |
| 0x3B51 | ECU operational mode | read/compare |
| 0x3B55 | Control-state DID | used with IOControl/write |
| 0x3B5A | Tolerance/calibration state | byte write 0x01 |

## 2. Engine / PCM-related capabilities

From `SA_Arccalibration_01.dll`, `SA_ArcEcuCalibration_01.dll`, and
`GHIDRA_ENGINE_DLL_FINDINGS.md`:

- `SA_ArcEcuCalibration_01.dll`: reads PCM DID 0xF188 (software data) and
  0x2B40 (variant), writes 0xD119, reads engine variant/size/model-year
  properties and uses XML qualifier matching (`CM_ENGINE_TYPE`,
  request engine type, properties 6001-6030). Static strings show
  `WriteStatusPid`, `About to write 0xD119`, `szSoftwareData`. Whether this
  plugin writes any engine configuration beyond 0xD119 is not yet proven;
  next RE target.
- `SA_Arccalibration_01.dll` (Arc ODST): engine checks read 0xF40C RPM
  (thresholds 5200/6800), 0x3B68 pressure (<800 precondition), coolant via
  SDD temp flow, and require "Rev engine"; routines 0x4004, 0x3010, 0x3018;
  ARCM DTC gate codes 0x5A0052/0x5A0054; writes 0xD119; IOControl 0xF40C with
  bytes 03 1F 40; IOControl 0x3B55; writes 0x3B5A; reads 0x3B08/0x3B3D.
- Engine live data candidates: 0xF40C RPM (big-endian 2 bytes), 0xF405 coolant
  (A - 40 C), 0x3B68 raw pressure, plus 0xF188 software string.
- `SA_AdcmCalibration_01.dll`: 0x2B40 variant selection, routine 0x3008,
  0xD119 write, ignores engine path (ADCM).
- SDD module XML/platform resolution: physical + functional CAN prefix, baud,
  identifier length, diagnostic/programming addresses, module code name/data ID
  come from `<platform>.xml` (L319 expected to use `L319.xml`); that file is
  absent from the extract.

## 3. Security exposure

- `Security .exml-decrypted`: 263 DataConstants, 238 SecDataGroups, 210 SecData
  entries. Groups cover L322, L319 (AAM, ACM_HI/LO, AHCM, ATCM, BCM, CCM, FEM,
  FLM, HVAC, IPC, PAM, PBM, PCM_PV6, PCM_DV6, PCM_PV8, RCM, RDCM, RDUM, REM,
  RLM, SASM, SRM, TCCM, TCM, TEL, TMC, TPM, TVM, VDM, ARC) and other platforms.
- L319_PCM_DV6 (diesel V6) group index 26: ProgDataRef = DiagDataRef = DC0027
  (`08 30 61 55 AA`). L319_PCM_PV6/PV8 use DC0025/DC0026. L319_RLM DC0031/32;
  L319_ARC DC0044/45.
- Calibration plugins call `ALGDATA_GetData(index, buf, 5)` then
  `SECALG_GetSecurityKey(selector, seed, fixeddata, ...)`. Observed pairs:
  Air01/Susp01-02 index 0x22 selector 0x20; Susp03 index 0x42 selector 0x20;
  Susp04-05 index 0x22 and 0x42 selector 0x20; Susp06 index 0x171 selector
  0x20; Arc uses same helper. `AlgData.dll` is missing, so index->DataConstant
  mapping is unproven (do not equate numerically).
- `SecAlg.dll` algorithms: selector 0x04 NDX100, 0x0A X404_IP, 0x1F
  X404_Diesel_ECM, 0x20 Ford Common 14229. `SECALG_GetSecurityKey` selects
  legacy classes; `SECALG_ComputeSecurityKey` selects compute classes.
- `ModuleSecurityAccess.dll` imports `ALGDATA_MaxDataLen/GetData` and uses a
  separate `CONFIG.dll`; not yet fully traced.

## 4. Flash / programming exposure

- Extracted plugins import `VISO14229.dll`, `SecAlg.dll`, `AlgData.dll`,
  `GetDataXML.dll`, and some `SWDL.dll` (CConfigCheck) and `SA_PwrIgnition_01.dll`.
  No RequestDownload/Upload/TransferData/RequestFileTransfer imports appear in
  the plugin layer.
- `SWDL.dll` presence:
  SA_Arccalibration_01, SA_ArcEcuCalibration_01, SA_AdcmCalibration_01,
  SA_SuspCalib_06 (from imports; only CConfigCheck usage seen in static
  strings). REA PE-import Evidence IDs are listed below.
- Flash path in SDD VCI runtime is `SWDL32.dll` (software download layer) per
  `j2534_emulator_plan.md`; not extracted. VBF files are Strategy, Secondary
  Bootloader and Calibration blocks; F188 is the software part number PID used
  in `L319_Service_Errant_File.xml` (`FilePNPid`).
- `SDDConfiguration.exe` contains VBF/F18E/download strings; `testman.exe`
  contains FLASH/SWDL/download strings and Testman/TABCOMM runtime labels.
- SDD is a VBF writer/programming tool, not a raw flash dump/readback tool.

## 5. Registry / hidden operating modes

`Registry.XML` (HKLM\SOFTWARE\JLR\IDS...) includes:

- `IDENT_ENGINEERING_MODE` (title IDST_ENGINEERING_TOGGLE) with `OPERATINGMODES`
  bitmask 15; `IDENT_TRAINING_MODE`, `IDENT_UPDATE`, `IDENT_NETWORK_OPTIONS`,
  `IDENT_NETWORK_SETTINGS`, `IDENT_TEST_OVERRIDE`, `IDENT_VCM_SETUP`.
- `MODES\Eng\Mode1` = IDENT_ENGMODE_OFF (engineeringMode);
  `Mode2` = IDENT_ENGMODE_ENG (engineeringMode);
  `Mode3` = IDENT_ENGMODE_VAL (validationMode);
  `MODES\OP` includes modePTU, modeTraining.
- Session paths: NormalModePath, HotlineModePath (`SMGR_HOTLINE`),
  TrainingModePath (`SMGR_TRAIN`), PCModePath.
- `SWDLTest\Settings`: FlashFilePath `C:\Program Files\JLR\IDS\Flash\Vbf`,
  SchemaPath `C:\Program Files\JLR\IDS\Xml`.
- SoftwareManagement: background downloads/auto update enabled; HTTP download
  and upload URLs at `nsapp.dc.jlrext.com/vdirs/wds/filetran/...`.
- Testman/Testman keys: `\Testman\RPM`, `\Technicians`, `\Calibrations`,
  `\RegressionScripter`, `\Testman\CD Info`, etc.

## 6. Service action / flash metadata

`L319_Service_Errant_File.xml` is an IVS BOD for the MY2007 L319 baseline
service action (`SRV0000025`, J1 baseline), 04 Dec 2007. It includes
`CoordinatedFlashList` (`CFLName = No CFL`), `ECUFlashSequence`,
`SoftwareComponentPart` with `PartType` Strategy / Secondary Bootloader /
Calibration, FilePN, FilePNPid F188, FlashInManufacturing. Modules present:
DSM, HCM, PAM, PBM, SASM, TMC, TMCM, Z-CP. No PCM/ECM record.

## 7. Missing pieces blocking the next unlock

- Runtime DLLs and data absent from extract: `VISO14229.dll`, `AlgData.dll`,
  `SWDL.dll`/`SWDL32.dll`, `GetDataXML.dll`, `SetupAppsComms.dll`,
  `SA_PwrIgnition_01.dll`, `VCI` protocol DLLs.
- Vehicle/platform XML: `L319.xml` (network addressing, module properties,
  live-data definitions, programming addresses) is absent. `Registry.XML`
  expecting `C:\Program Files\JLR\IDS\Xml`; extraction has only a build/feature
  list.
- VBF library and SPA tests: `C:\Program Files\JLR\IDS\Flash\Vbf` and
  `C:/Program Files/JLR/IDS/SPA/JLR5E/ArcTest.xml` / `ArcTest.html` are
  referenced, absent locally.
- Security fixed-data source: `AlgData.dll` missing; numeric coincidence with
  Security exml constants is not proof of lookup.

## 8. Suggested next RE targets

1. Decompile `SA_ArcEcuCalibration_01.dll.MainRoutine` fully: confirm every write
   to PCM (0xD119 and any variant/config write) and the engine qualifier logic.
2. Trace `SA_Arccalibration_01.dll` routines 0x3010/0x3018/0x4004 and DIDs
   0x3B68/0xF40C/0xF405 to see whether any engine live data path is reusable.
3. Recover `AlgData.dll`/VCI runtime or install media to resolve security
   constants and flash sequence.
4. Recover `L319.xml` and `ArcTest.xml`/SPA files: likely named engine live
   data (requested rail pressure candidates) and diagnostic procedures.
5. Test `SDD` engineering/validation mode toggles on a VM only; record any
   extra menus/functions before vehicle use.

## REA evidence (PE imports)

- SA_Arccalibration_01.dll: `ev_c462490ba96213072f6c9bc90146fd5c589bb367768712d11f463d826584a19d`
- SA_AirCalibration_01.dll: `ev_5928003d2db62abfce3805634fa1401a500b18a3509916bf078de18b08730c04`
- SA_AirCalibration_03.dll: `ev_73c577b8b4d31ae50652a376e666c00085f1814a2126a37493d6dc5d904e4ab6`
- SA_SuspCalib_05.dll: `ev_47bfba00f07bb599288ee5cc888c012fa40f6903b63630c4faf058b1ce30814e`
- SA_SuspCalib_06.dll: `ev_6207b78b5c669c2d0a1d8ed7d884caed095f916f203f56bdb78abb9d02e3f7d4`
- SA_AdcmCalibration_01.dll: `ev_4a85c05ed2c2ca2953c0ec780f4d35a73fe4444d7926e4fcaa461d5633567eff`
- SA_ArcEcuCalibration_01.dll: `ev_f4e86fdb3517bcff6c691e2a855a0a0588f48048fa167b95a2918b3f36e750ec`
- ModuleSecurityAccess.dll: `ev_4224271b4c6766f70fa4620d064d60a715b3cfd5ce6fd879975642af59d83c54`
- SecAlg.dll: `ev_6cd0e474e9c26f6e770210da537c80a402df38e5c2fe84d038adfdae2420bd7a`
- testman.exe: `ev_3d051721822cd589b6676d983a641329cf8b8aff80659191878f092dd922f9d0`
- SDDConfiguration.exe: `ev_fc1645231fa28e120d3fafebafb864206704b08cb5bbe5c6ffc36099a19a7271`

Static evidence only. No live vehicle commands or writes were performed.
