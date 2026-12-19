# SDD ECU write path + TSB LTB00124 / sensitivity correction - 2026-12-19

Scope: static analysis of files extracted from the SDD 130 VMDK
(`\\100.108.197.117\E$\Archive\Data\Operating Systems Utilities Apps\Virtual Box os\WinXPJLR 130 Clone-disk001.vmdk`).
No SDD process was run and no ECU was written.

## TSB LTB00124 - what it actually says

File: `Program Files\JLR\IDS\SDD\data\en\doc-tsb\LTB00124.pdf`
(28 February 2008, Discovery 3/LR3 TDv6 EU4 and Range Rover Sport TDv6 EU4,
VIN LA7A413982-LA8A477541 / LS7A983117-LS8A168884).

- Summary: reduced power, multiple warning lamps (Air Suspension, HDC etc.),
  lowering of suspension, with DTC **P0401 (EGR Low Flow)**. Occurs at
  ambient 0 to +10 C, often after a deceleration of up to 15 s.
- Cause: 88 C thermostat causes higher than expected engine temperature in
  cold ambient. EGR closes, ECM stores P0401 when engine reaches 97 C for
  10 s. **"The engine torque calculation is prevented causing multiple
  warning lamps."**
- Action: install an **82 C thermostat, LR009562** (mechanical fix). No PCM
  reflash. Service instruction: fit thermostat, connect battery conditioner,
  IDS DVD111 Patch File 1 or later, read/clear DTCs.
- Relevance: this TSB documents the same vehicle-wide reaction chain
  (power reduction + multiple warning lamps + suspension lowering) when the
  ECM blocks the torque calculation, but its cause/fix is the thermostat and
  P0401 - not P0087 and not a software sensitivity fix.

## TSBs that DO correct sensitivity by writing the ECU

All extracted from `SDD\data\en\doc-tsb` / `doc-ssm`:

| TSB/SSM | Trigger | Fix |
|---|---|---|
| **LA303-008** (20 Mar 2006) | P006A, limp-home at max speed after throttle/brake snap; "software calibration sensitivity issue" | ECM software update: WDS CD13 Patch File 2 or IDS DVD 100; Vehicle Configuration -> Module Information -> Network Integrity Test -> note software part numbers -> Module Configuration -> Configure Existing Modules -> **Diesel Engine Control Module** -> tune download (operation 12.90.13). If same tune level displayed, abort. |
| **LTB00014** (20 Nov 2006) | Cold start / power reduced / limp home, P0103, ambient -20 C or lower; MAP port iced | Re-configure ECM using IDS: Vehicle Configuration -> **re-configure existing ECM** application. |
| **LTB00271v6** (05 Oct 2010) | P023D-21 restricted performance below -10 C; "previous calibration amendments" | Reconfigure PCM: SDD-DVD121_V6.08 + **Calibration File 37** or later. Symptoms tab: Powertrain/Engine system/Engine performance/Poor acceleration and lack of power (or instrument message path) -> Recommendations -> **Configure existing module - Powertrain control module**. |

So the JLR answer to "over-sensitivity" is never a user threshold setting: it
is a **calibration/VBF download** via the SDD "Configure existing module"
service function, or a hardware fix. For 2.7 TDV6 there is no TSB/SSM for
P0087/P2290 in this SDD 130 set.

## SDD components that write to the ECU (static evidence)

Extracted to `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files\Program Files\JLR\IDS\Runtime\`:

| File | Role / evidence |
|---|---|
| `SWDLInterface.dll` | Orchestrator. Strings: `CSWDLCommand::GenerateJobFiles`, `OrderSWDLFiles`, `CheckSBLOrder` ("SBL for the assembly is not SWDL Order 1"), `ValidateDownloadMethods`, VBF errors (`VBF_CAN_MISMATCH`, `VBF_SW_NUM_MISMATCH`, `VBF_SBL_ERASE_DATA`, `VBF_NO_CALL_DATA`, `VBF_VERSION_CONTENT_MISMATCH`), security params `SWDL_PARAM_PRE_REQ_SEC_SEED_D100_READ`, `SWDL_PARAM_PHASE1_SBL_ACTIVATION`, `SWDL_PARAM_ERASE_OPTION`, `SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE`. Imports `SWDL.dll`, `Connectivity.dll`, `PlatformData.dll`. |
| `SWDL.dll` | Config/qualifier/security helpers. Exports `CConfigCheck`, `CQualifierCheck`, `CSWDLUtils::ObtainProgSecurityConstantFromAccessLevel`, `ObtainProgSecurityConstantFromDriverLevel`, `ObtainDiagSecurityConstantFromAccessLevel`, `FormatSecurityLevelToDriverLevel`. |
| `SWDL32.dll` (VCI) | Low-level software-download transport; exports `SWDL_DownloadFile` (mangled, listed in strings), imports `ProtocolAccess32.dll`. |
| `ProtocolAccess32.dll` (VCI) | Protocol layer. Strings include `ISO14229_RequestDownload_34`, `ISO14229_TransferData_36`, `ISO14229_RequestTransferExit_37`, `ISO14229_RoutineControl_31`, `ISO14229_SecurityAccess_27_RequestSeed/SubmitKey`, `ISO14229_DiagnosticSessionControl_10`, `ISO14229_WriteDataByIdentifier_2E`, plus ISO14230/GMLAN/DCX equivalents. |
| `VISO14229.dll` | UDS service implementation. Exports `ISO14229_DiagnosticSessionControl`, `ISO14229_SecurityAccessRequestSeed/SubmitKey`, `ISO14229_WriteDataByIdentifier`, `ISO14229_RoutineControl`, `ISO14229_RequestDownload`, `ISO14229_TransferData`, `ISO14229_RequestTransferExit`, `CISO14229Channel::Download`. Log strings for 0x10, 0x2E, 0x27, 0x22, 0x2A, 0x34, 0x35, 0x36, 0x37, 0x31. |
| `Apps\SWDOWNLOAD.UMF` | WDS/SDD script (UMF). Strings: `SWDownload.AbortSWDL`, `SwitchIgnitionOff$A`, `Add File %s JOB %d Fileno. %d Reply = 0x%x`, `MODULE_REC` `PCM_SYSTEM_A`, `REPLACE_MOD`, `J_I_CalFileDownload$I`, `J_I_FLASH_REVISED_PART_NUM`, `J_I_MOD_PART_NUM`, `SWDOWNLOAD.checkBypass`. |
| `Apps\FLASH.UMF` | Script: BreakConnectors, CheckCheckSum, ClearDtcs, VIN checks, etc. |
| `Apps\COMBFLASH.UMF` | Combined ECM/TCM flash variant (`ECM_SYSTEM_A`, `TCM_SYSTEM_A`, `Ecm_Flash continue`, `J_F_FAILED_PROG_ECM`). |
| `Apps\FLASHFILE.UMF` | Reads the flash file: start address, size, checksum (`FLASHFILE.Init: ... StartAddr 0x%x giFileSize %d giFileCheckSum 0x%x`). |
| `LegacyFlash.dll` | Old WDS/legacy path (`FLASH_Go`, `FLASH_AJ27ECM`, FTP file transfer, `ModuleSecurityAccess.dll`). Not the ISO14229 VBF path. |
| `ModuleSecurityAccess.dll`, `AlgData.dll` | Present in the VMDK Runtime folder (the full image has AlgData.dll that the earlier local extract lacked) - the security key provider for the flash/diag sessions. |

### Call chain (inferred from strings/exports, not yet decompiled)

1. SDD session builds a session XML with VBF file names and download method.
2. `SWDLInterface` (`CSWDLCommand::GenerateJobFiles`, `OrderSWDLFiles`,
   `CheckSBLOrder`) validates ordering - secondary bootloader (SBL) first, then
   calibration/software VBFs - and generates job files.
3. `SWDL32!SWDL_DownloadFile` -> `ProtocolAccess32` -> `VISO14229` ->
   `VISO14229_DiagnosticSessionControl(0x10)` -> `SecurityAccess(0x27)` seed/key
   -> `RequestDownload(0x34)` -> `TransferData(0x36)` -> `RequestTransferExit(0x37)`,
   plus `RoutineControl(0x31)` for erase/checksum and `WriteDataByIdentifier(0x2E)`.
4. `FLASH.UMF` verifies checksum and clears DTCs; `COMBFLASH.UMF` handles
   combined ECM+TCM cases.

## Direct PCM config read/write leads from runtime plugins

Extracted from the VMDK `Runtime` folder:

- `SA_ArcEcuCalibration_01.dll` (143,360 bytes): strings show it reads DID
  `0xF188` (software data), reads DID `0x2B40` `szVariantData[%d]`, and writes
  DID `0xD119` to 0 or 2 (`WriteStatusPid - About to write 0xD119 to %d`).
  Logs `Entry requirements incorrect 0xD119`. Imports `SecAlg.dll`,
  `AlgData.dll`, `VISO14229.dll`. This is the SDD PCM variant/config read and
  status-write app.
- `SA_PcmSecurityWrite_01.dll` (139,264 bytes): strings show PCM security
  accesses `27 05`, `27 11`, `27 13` ("About to request security with PCM.
  27 13/11/05"), reads `F18C` (and logs ABS `27 01`, BCM `27 11`), calls
  `ALGDATA_GetData`, `SECALG_GetSecurityKey`,
  `ISO14229_SecurityAccessRequestSeed/SubmitKey`, `WriteDataByIdentifier`.
  Imports `AlgData.dll`, `SecAlg.dll`, `SWDL.dll`.
- `ModuleSecurityAccess.dll` (65,536 bytes): exports `CSecurityAccess::GetSecurityCodePCM`,
  `SEC_ISO14229SecurityAccess`, `GetSecurityKeyByProperty`,
  `GetSecurityKeyLegacyFlashAccess`; imports `AlgData.dll`.
- `AlgData.dll` (94,208 bytes): exports `ALGDATA_GetData` and
  `ALGDATA_MaxDataLen`; no readable plaintext table in strings; may be
  MSIL/CLR ("MSIL-compiled" string present) - needs decompile.
- `SecAlg.dll` is also present in the VMDK runtime (earlier local extract had
  it in the reverse-engineering folder).

Direct probe candidates on COM27 PCM (`18DA10F1`):
`22 2B 40` (variant/config data), `22 F1 88`, `22 F1 8C` (serial),
`22 D1 19` (status), and security `27 05` / `27 11` / `27 13` seed requests.
Dongle was unplugged when checked, so these are untested.

Next reverse-engineering step if needed: Ghidra decompile of
`VISO14229!ISO14229_RequestDownload/TransferData` and
`SWDLInterface!CSWDLCommand::GenerateJobFiles` to get the exact request
payload layout and VBF block mapping, and inspect `AlgData.dll` /
`ModuleSecurityAccess.dll` for the L319 PCM seed/key path.
