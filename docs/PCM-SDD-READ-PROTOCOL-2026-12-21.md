# PCM SDD read/flash protocol: Lane A (2026-12-21)

## Scope and constraints

Offline static analysis only. No vehicle, COM port, SDD execution, flash
operation, ECU write, or relay-file write was used. Extracted SDD 130 artefacts
to `C:\Users\jcian\AppData\Local\Temp\opencode\sdd_pcm_read` for inspection.
Strings, PE exports/imports, and decrypted EXML/XML descriptors were inspected;
no whole-program decompilation was performed.

## Findings

### L319 PCM platform descriptor (pre-2010)

`L319_200400\PCM.exml` decrypts to an SID201-era descriptor with one diesel
entry: `PCM_SYSTEM_A_3`, qualifier `L319 MY05 V6DIESEL` (lines 1-5):
`VERONA` 29-bit, physical, `Fixed`, 500 kbps, `CAN srcId=0x18 targetId=0x10`
(lines 7-11). This matches the live PCM addressing (`0x18DA10F1` request,
`0x18DAF110` response). It declares `securitymethods` `CMD 31` (lines 18-20)
and these `swdl` parameters (lines 21-34):

- `ISO14229_CAN_ID_SIZE=1`, `ISO14229_PROTOCOL_VERSION=2`
- `ISO14229_SERVICE_22_MAX_DATA_ID=1`
- `SWDL_PARAM_SECURITY_ALGORITHM_ID=0`
- `SWDL_PARAM_NUMBER_OF_SECURITY_CONSTANTS=5`
- `SWDL_PARAM_KEY_CONST_REF=26`
- `SWDL_PARAM_READ_ECU_SERIAL_NO=1`
- `ISO14229_ENG_RX_TIMEOUT=5000`, `MAX_RETRY_PERIOD=6000`,
  `MAX_PENDING_PERIOD=60000`

Caveat: this file is the only pre-2010 L319 PCM descriptor in the extracted
XML set and is qualified `MY05`; MY07 selection is inferred, not proven here.
`L319_201000\PCM.exml.decrypted` is MY10 and differs: 11-bit `0x7E0/0x7E8`,
`SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE=3` for the 2.7 diesel, and key const ref 26.
`GetDataXML.dll` contains a `q_xml_reference` SQL lookup by model/year/VIN
(strings at `075fc4`, `0795c8`, `079840`), but the DB rows were not inspected.

### SDD flash protocol chain

Static strings and exports establish this SDD software-download stack:

1. `SWDLInterface.dll`: session/job orchestration. Exports include
   `SWDL_InitialiseSession`, `SWDL_DetermineJob`, `SWDL_EnableJob`,
   `SWDL_StartJob`, `SWDL_EnableUpload`, `SWDL_StartUpload`,
   `SWDL_SetParameter`. Logs include `CheckSBLOrder`,
   `CheckGBLOrder`, `CheckOrderingIsValid`, `GenerateJobFiles`,
   `ValidateDownloadMethods`, `SBL for the assembly is not SWDL Order 1`.
2. `SWDL.dll`: security/config helpers (`ObtainProgSecurityConstantFromAccessLevel`,
   `ObtainDiagSecurityConstantFromAccessLevel`, `ObtainSecurityLevelConstantData`).
3. `SWDL32.dll`: low-level job engine. Exports `SWDL_DownloadFile` and
   `SWDL_UploadBlock`; imports no UDS library directly (dispatch through the
   VCI/protocol layer). Logs prove the UDS download sequence:
   `CISO14229Sequence::DownloadFile - SID 0x34 (Chan, Address, Len, MaxBlockLen)`,
   `SID 0x36 #n (DataLen, Remain)`, `SID 0x37 (CSUM)`, `Controls: DFI, ALFI,
   CSum Method`, and `SWDL Version ... no Block Sequence Counter byte`.
4. `ProtocolAccess32.dll`: exports `ISO14229_DiagnosticSessionControl_10`,
   `ISO14229_SecurityAccess_27_RequestSeed/SubmitKey`,
   `ISO14229_RoutineControl_31`, `ISO14229_RequestDownload_34`,
   `ISO14229_TransferData_36`, `ISO14229_RequestTransferExit_37`,
   `ISO14229_WriteDataByIdentifier_2E`, plus read-side exports
   `ISO14229_ReadMemoryByAddress_23` and `ISO14229_RequestUpload_35`.
5. `VISO14229.dll`: exports `ISO14229_Download`, `ISO14229_Upload`,
   `ISO14229_ReadMemoryByAddress`, `ISO14229_RequestUpload`,
   `ISO14229_RoutineControl`, `ISO14229_SecurityAccessRequestSeed/SubmitKey`.

Thus SDD's PCM flash path is standard UDS: `10` session control, `27`
seed/key, `31` routine control (erase/checksum), `34` RequestDownload, `36`
TransferData, `37` RequestTransferExit, with `22` identity/DTC reads and `2E`
writes where configured. Exact session subfunction, erase/checksum routine IDs,
DFI/ALFI, chunk size, and security level are not exposed in the XML inspected.

### Job files and VBF pairing

`SWDOWNLOAD.UMF` is the SDD/WDS software-download driver. It reads
`F191` (hardware) and `F188` (software) over ISO 14229
(`SWDL.ReadPartnumber 14229 >pid 0xF191` at `001d69`;
`SWDL.ReadSwnumber 14229 >pid 0xF188` at `001dd0`), selects PCM diesel
security constants (`PCM DIESEL constants used` at `00171a`), sets
`SWDL_PARAM_READ_ECU_SERIAL_NO`, `READ_BOOT_SOFTWARE_ID`,
`READ_ECU_HARDWARE_NO`, `PRE_REQ_SEC_SEED_DELAY`, `SOFTWARE_DOWNLOAD_PHASE`,
`NUMBER_OF_SECURITY_CONSTANTS`, `SECURITY_ALGORITHM_ID`, timing parameters, and
runs `SWDL.SWDL_Go()` (`0021fe`). Job variants logged are `SWDL_GDS3500_A`
(SBL + strategy or SBL + calibration) and `SWDL_GDS3500_B` (SBL + EXE + DATA)
(`002295`-`002568`).

`sw_archive_L319.xml` links `NNV505100.vbf` to:

- assembly `IVS_7H22-12A650-NA` (HW `NNN501000`) — only `NNV505100.vbf`
  listed as sw (lines 4478-4489);
- assemblies `NNW509060` and `NNW509070` (HW `NNN501000`) — `NNV505100.vbf`
  plus `NNB500480.vbf` (type `SBL`) and `NNS505430.vbf` / `NNS505440.vbf`
  (lines 5414-5425, 5479-5490 and surrounding parts).

This proves SBL ordering matters for at least some `NNV505100` assemblies and
that the archive contains an SBL (`NNB500480.vbf`) paired with this EXE. It
does not prove which assembly matches the vehicle VIN.

### Security descriptor evidence

`discovery 3\sdd reverse engineering\extracted\Security .exml-decrypted`:

- line 30: `DC0027` = `08 30 61 55 AA` (5 bytes)
- line 300: `SecDataGroup Index="26" Title="L319_PCM_DV6" ProgDataRef="DC0027" DiagDataRef="DC0027"`
- lines 415-420: generic `Module="PCM"` group `Index="120"` lists
  `SecLevel 0x01/0x03/0x05/0x11/0x13`; levels `0x03`, `0x05`, `0x13` use
  `DC0027`, level `0x11` uses `DC0111`.

`SA_PcmSecurityWrite_01.dll` logs requests to the PCM for `27 13`, `27 11`,
and `27 05` and reads `F18C` (serial) before security (`strings 012b28`,
`012b78`, `012be0`, `012d60`). The exact level SWDL uses for programming is not
proven; `SWDL_PARAM_KEY_CONST_REF=26` and 5 constants are consistent with the
`L319_PCM_DV6` group, not proof of the AlgData lookup or key algorithm. Do not
send seed requests or claim an unlock key from this evidence.

### Read-back: generic upload exists, PCM firmware read-back is not established

Generic UDS read-side capability is present:

- `SWDL32.dll` export #8 `SWDL_UploadBlock` (RVA `0x15E0`); logs show
  `CISO14229Sequence::UploadBlock` issuing `SID 0x35` RequestUpload with
  `(Chan, Address, Len, MaxBlockLen)`, then `SID 0x36` TransferData blocks,
  then `SID 0x37` RequestTransferExit and checksum
  (`W 01a500`-`W 01ab18` in `SWDL32.dll` strings).
- `SWDLInterface.dll` exports `SWDL_EnableUpload` (#149) and
  `SWDL_StartUpload` (#155), plus `CCF_UPLOAD` and `GetUploadAllOptions`.
- `CFG_ISO14229.UMF` defines names `REQUEST_UPLOAD`, `TRANSFER_DATA`,
  `REQ_TRANSFER_EXIT`, and `RD_MEM_BY_ADDRESS` (`A 0038a3`-`0039d7`).
- `VISO14229.dll` exports `ISO14229_RequestUpload`, `ISO14229_Upload`, and
  `ISO14229_ReadMemoryByAddress`; `ProtocolAccess32.dll` exports
  `ISO14229_RequestUpload_35` and `ISO14229_ReadMemoryByAddress_23`.

But evidence does not establish a PCM firmware read-back path:

- `CCF_Upload.dll` describes upload as configuration collection:
  `Uploading the car configuration from the vehicle` (`01ada0`),
  `CCFUPLOAD`/`CCF_UPLOAD`, `ReadDataById` and block reads; `SWDLTest.ocx`
  contains many `CCF_UPLOAD`/`CCF_DOWNLOAD` and `CCFMAN_BACKUP` strings but no
  `Read ECU` / `Save ECU data` / firmware-dump action.
- `MODULE_PROG*.UMF` `checkDownload` compares downloaded and uploaded VID-block
  bytes (`UploadedData`, `UploadBuffer`, `ALL VID Downloaded data`); this is
  verify/readback of programmed config, not a flash image dump.
- `MDX_PCM_D.exml.decrypted` (diesel PCM diagnostic descriptor) has
  `MEMORY_AREAS` empty (line 547) and only DIDs `0xD100`, `0x0500` (`22`,
  default/extended) plus selected routines `0x400C`, `0x4003`, `0x4063`,
  `0x4026` in extended session (lines 522-545). No memory-read or upload
  routine is declared for PCM.
- Live car results (`PCM-OBD-READ-ATTEMPT-2026-12-21.md`): `0x23` returned
  NRC `0x13` in default and extended sessions; `0x35` returned NRC `0x11` in
  default and extended sessions. `0x35` is exactly the service SDD
  `UploadBlock` needs; until a programming session/security state is shown to
  accept it, SDD upload cannot read PCM memory on this car.

## Proven / inferred / unknown

Proven (static artefacts): 29-bit fixed addressing and SWDL parameters in the
pre-2010 L319 diesel descriptor; SDD download and upload code paths and UDS
service names; `NNV505100.vbf` archive pairing with `NNB500480.vbf` SBL;
security constant `DC0027` in `L319_PCM_DV6`; live PCM rejects `0x23`/`0x35`
in default and extended sessions.

Inferred: MY07 uses the `L319_200400` PCM descriptor; SDD's programming flow
uses SBL `NNB500480.vbf` for the applicable assembly; `SWDL_StartUpload` is
primarily CCF/configuration upload. Not proven: exact MY07 descriptor mapping,
exact SWDL session/security/routine IDs and DFI/ALFI/chunk size, PCM
programming-session response to `0x35`, and any firmware read-back route.

## Next question

Can a spare/bench PCM or explicitly authorized read-only car session confirm
`10 02` programming-session entry and then test the exact `0x35`/`0x36`/`0x37`
SDD upload sequence with the VBF block address/length and DFI/ALFI? Do not send
`27` seeds or programming/erase requests without separate authorization; the
currently documented car evidence rejects `0x35` (`0x11`) and `0x23` (`0x13`)
outside those conditions. A parallel offline check can inspect the `SWDL`
runtime logs/callers of `SWDL_StartUpload` to confirm whether its sole use is
CCF/VID upload rather than calibration read-back.

## Upload call-graph proof: no runtime PCM firmware read-back (2026-12-21 round 2)

### Scope and artefacts

Offline PE import/disassembly analysis only. No ECU, COM port, network service,
or network car access. Extracted all 753 root runtime PE files from the SDD VMDK
to `C:\Users\jcian\AppData\Local\Temp\opencode\sdd_pcm_read\extra_runtime`
(101,552,387 bytes). Also extracted `PAG_SWDL.dll`, `SessionCcf.dll` and
`VbfConversion.dll` to `...\sdd_pcm_read\extra`.

SHA-256 of extracted files:

- `PAG_SWDL.dll` `32106F648698FA51D97D53F9C3A81D7C91214EE817C11E694AFFF69471BE5E09`
- `SessionCcf.dll` `94BA20435F8B27690CF02E48F04B19E373060941F0C889FFBC0F228B3336CB5F`
- `VbfConversion.dll` `2D3B950CC0AF7453FA1BE4E218C8CF5242C68AC5ECDBAE788F591E74D43435D9`

Analysis scripts are in `...\sdd_pcm_read`: `scan_imports.py`,
`scan_v14229.py`, `upload_refs.py`, `disasm_upload.py`, `disasm_6390.py`,
`iat_name.py`.

### Proven findings

1. `SWDLInterface.dll` exports are thin wrappers:
   - `SWDL_StartUpload` RVA `0x67A0` forwards `(jobHandle, arg1, arg2)` to
     `PAG_SWDL.dll` ordinal 9 via thunk `0x100142AC` -> IAT `0x1001A518`.
   - `PAG_SWDL.dll` ordinal 9 is `PAG_SWDL_Upload` (export RVA `0x2850`).
     Its log string is `PAG_SWDL_Upload : Job No %d Reply = 0x%X`.
   - `PAG_SWDL.dll` imports the generic UDS upload helper
     `ISO14229_Upload` from `VISO14229.dll`; it does not import
     `ISO14229_RequestUpload`, `ISO14229_UploadBlock` or
     `SWDL_UploadBlock`.
2. Import scan over all 753 extracted runtime PE files found **only one**
   consumer of `SWDL_StartUpload` and `SWDL_EnableUpload`: `SessionCcf.dll`.
   `SessionCcf.dll` symbols/logs identify the path as
   `CSessionCcf::UploadCCF`, `InitiateUploadProcess`, `SetUploadParameters`,
   `CCF_UPLOAD` and `CCF_UPLOAD_DATESTAMP`. `CCF_Upload.dll` imports
   `SessionCcf.dll::UploadCCF` (and not `SWDL_StartUpload`).
3. Import scan found no PCM-named runtime plugin importing
   `SWDL_StartUpload`, `SWDL_EnableUpload`, `SWDL_UploadBlock`,
   `ISO14229_Upload`, `ISO14229_RequestUpload`, `RequestUpload_35`,
   `PAG_SWDL_Upload`, or `ReadMemoryByAddress`.
4. The only runtime consumers of UDS memory-read APIs are outside the PCM
   path: `CommsUtilities.dll`, `Datalogger.dll`, `GA_ZF_TX_ADAPT_01.dll`
   (through `CCommsUtilities::V14229_ReadMemoryByAddress`), and
   `VISO14229Layer.dll` (generic protocol-layer implementation). KWP
   `ReadMemoryByAddress` appears only in DDE4/EGR/idle-speed SA plugins.
   `SA_ZF_TX_ADAPT` is a transmission adaptation plugin, not a PCM read path.
5. The PCM diagnostic descriptor `MDX_PCM_D.exml.decrypted` still declares
   `<MEMORY_AREAS/>` empty, one diagnostic session reference for four service
   routines (`0x400C` lift pump reset, `0x4003` vehicle speed limit, `0x4063`
   oil market counter reset, `0x4026` component replacement), and only DIDs
   `0xD100`/`0x0500`; it declares no upload, download, read-memory or
   read-ECU routine.

### Conclusions (proven vs inferred)

Proven: within the SDD 130 runtime PE set, the SWDL `Upload` entry point is
used solely by the CCF upload path. There is no PCM-specific plugin or
descriptor that invokes firmware upload or memory read. The previously live-tested
PCM rejection of `0x35` (`NRC 0x11`) and `0x23` (`NRC 0x13`) in default and
extended sessions therefore has no contradicting SDD hidden read path in these
artifacts.

Inferred: the generic `ISO14229_Upload` support in `PAG_SWDL`/`VISO14229` is
shared infrastructure for modules whose CCF/configuration upload jobs request
it. It is not evidence that the PCM SID201/204 accepts upload for flash or that
SDD exposes a "read ECU" firmware backup.

Unknown: exact PCM programming-session subfunction/security level, erase and
checksum routine IDs/options, DFI/ALFI and chunk sizes remain unresolved; they
are not exposed in the inspected descriptors. A firmware read-back route would
require a different transport/protocol (bench/BDM/SPI or a dedicated tool), not
an SDD runtime action.

## Next question

Trace the PCM flash job's exact `0x10`/`0x27`/`0x31`/`0x34`/`0x36`/`0x37`
parameters (session subfunction, security level/order, routine IDs/options,
DFI/ALFI, chunk size) from `PAG_SWDL.dll`/`SA_PcmSecurityWrite_01.dll` and the
applicable SWDL job files, without sending any request. Keep any bench probe
plan read-only and behind explicit user approval; do not use `0x23`/`0x35`
on the car.

## PAG_SWDL flash request template (2026-12-21 round 3)

### Scope and artefacts

Offline static analysis only; no vehicle, COM port, network service, or ECU
request. Scripts/outputs are in
`C:\Users\jcian\AppData\Local\Temp\opencode\sdd_pcm_read`:
`pag_iat_xrefs.py`, `pag_call_sites.py`/`.txt`, `pag_str_xrefs.py`,
`pag_objdump.asm`, `pag_setparam.txt`, `setparam_map.txt`,
`swdl_param_table_dump.py`/`.txt`, `pag_5380.txt`, `pag_6E40.txt`,
`pag_7120.txt`, `pag_7A60.txt`, `pag_7C60.txt`, `pag_5E00.txt`,
`pag_download_call.txt`, `viso_key.txt`, `viso_builders.txt`,
`viso_download.txt`, `viso_rc.txt`.

`SWDLInterface.dll` imports `PAG_SWDL.dll` (`PAG_SWDL_SetParameter`,
`PAG_SWDL_SetByteStream`, `PAG_SWDL_GoExternalMedia`, etc.; indirect calls via
IAT `0x1001a500`/`0x1001a504`; `swdliface.asm`), confirming `PAG_SWDL` is the
active UDS software-download engine, while `SA_PcmSecurityWrite_01.dll` is a
separate service-action path.

### Proven from PAG_SWDL.dll and VISO14229.dll

1. **Diagnostic session is 0x10 0x02 (programming), not 0x10 0x03.**
   `PAG_SWDL.dll` calls `ISO14229_DiagnosticSessionControl` with literal
   subfunction `2` at `0x100065E4`, `0x10006B89`, `0x10007C8A`,
   `0x10007D35`, `0x10008409`, `0x100084D4`, `0x100085DE`.
   Before security, helper `0x10005100` polls DID `0xD100`
   (`ISO14229_ReadDataByIdentifier` call at `0x10005174`) and continues only
   when the first returned byte is `0x02`; it retries up to 100 times with
   100 ms sleeps and logs "Active Diagnostic Session Is [Programming] -
   Continue" at `0x100161E8`.
2. **TesterPresent / stay-awake.** `PAG_SWDL` broadcasts functional messages
   using `ISO14229_TxOnlyBroadcast` and calls
   `ISO14229_SWDL_BroadcastStayawake` after entering programming session
   (`0x10007CCC`, `0x10007D18`, `0x10007D58`, `0x10007DBE`, `0x10007DEF`,
   `0x10007D18`). `PAG_SWDL` data bytes for the `0x3E 0x80` form are supplied
   by the `TxOnlyBroadcast` helper; exact broadcast CAN ID is set by the
   descriptor (`0x18DA10F1` physical request ID for PCM diag; broadcast wake-up
   ID not recovered here).
3. **Security is RequestSeed level 1, SubmitKey level 1.**
   `PAG_SWDL` calls `ISO14229_SecurityAccessRequestSeed` with fourth argument
   literal `1` at `0x10005B03`/`0x10005B14`, `0x10006D8F`/`0x10006DA0`, and
   `0x10007FBE`/`0x10007FCF`. `VISO14229.dll` builder `0x10007500` encodes
   `0x27`, then `2*level-1`; level 1 therefore emits **`27 01`**.
   `ISO14229_SecurityAccessSubmitKey` is called with level literal `1`
   (`0x10005B47`/`0x10005B52`, `0x10006DD9`/`0x10006DE4`,
   `0x10008016`/`0x10008021`); builder `0x10007560` encodes `0x27` then
   `2*level`; therefore **`27 02 <key bytes>`**.
   The seed length/buffer are stored at job offsets `+0x11a8`/`+0x11ac`; the
   computed key length/buffer are at `+0x1198`/`+0x119c`. Key calculation is
   `PAG_SWDL` routine `0x10005570` using the configured algorithm ID/number of
   security constants/constant bytes. The `27 05`/`27 11`/`27 13` strings in
   `SA_PcmSecurityWrite_01.dll` belong to a different SDD service-action path,
   not to the PAG_SWDL programming sequence.
4. **RoutineControl uses hard-coded flash routine IDs.**
   - `0x0300`: start routine (`type=1`) before security, with a 2-byte option
     (`0x10007B30` sets length `2` at job `+0x164`, option bytes at
     `+0x168..+0x169` from job fields `+0x110`/`+0x114` low bytes, or file
     fields `+0x100c`/`+0x1010` when job `+0x108` is nonzero; call through
     wrapper `0x10007120`). A `type=2` request-results call for `0x0300` is at
     `0x10005FCE`.
   - `0x0203`: start routine (`type=1`) at `0x10005EED` with a 26-byte
     (`0x1A`) option payload; polled via `type=3` request-results at
     `0x10005F28` until response byte is `0x30` or `0x32`. Payload builder is
     `0x10005D90` (includes date/time-style fields, job/file values; exact
     field semantics not yet proven).
   - `0x0301`: start routine (`type=1`) via wrapper `0x10007120`, option
     length `4` (big-endian 32-bit value) from the per-file list at
     `file+0xfcc` (count at `file+0xfc8`), loop at `0x10007E30`. Role
     (pre-program/erase/check) is not yet proven.
   - **Erase-memory routine ID is phase-dependent:** `PAG_SWDL` init
     `0x100053F0`/`0x10005453` sets job `+0x160` to `0x0302` when
     `[job+0x3c]==0` (SOFTWARE_DOWNLOAD_PHASE zero/default), or `0xFF00`
     when nonzero. The erase loop at `0x10007A60` calls this routine with
     `type=1`, option length `8` (at `+0x164`), and option bytes
     `[start_be32][length_be32]` (at `+0x168`/`+0x16c`) taken from each VBF
     erase table pair (VBF `NNV505100.vbf` has six `{start,length}` pairs).
     For the extracted `L319_200400\PCM.exml`, `SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE`
     is absent, so the default branch would be `0x0302`; `L319_201000` was
     previously documented as using phase 3, which would select `0xFF00`.
     MY07 descriptor selection remains unresolved.
5. **Download/Transfer sequence.**
   - `PAG_SWDL` `0x10007F60` is the per-file comms routine. If job `+0x66`
     (number of security constants) is nonzero it performs `27 01`/`27 02`;
     then it calls `ISO14229_Upload` (PAG_SWDL_Upload path) or
     `ISO14229_Download` (PAG_SWDL_Download path) at `0x1000808F`/`0x10008060`.
   - `VISO14229.dll` `CISO14229Channel::RequestDownload` builder `0x10007960`
     emits: `34 <DFI> <ALFI> <address bytes> <length bytes>`, where ALFI high
     nibble gives length byte count and low nibble gives address byte count.
     `PAG_SWDL` passes DFI from job `+0x72`, ALFI from job `+0x73`, address
     bytes from job `+0x74`. These map to the SWDL parameter table (below):
     `SWDL_PARAM_DATA_FORMAT_ID` -> param `0x1000` -> job `+0x72`,
     `SWDL_PARAM_ADDR_LEN_FORMAT_ID` -> param `0x1001` -> job `+0x73`, and
     `SWDL_PARAM_ADDRESS_BYTES` -> stream `0x1002` -> job `+0x74`.
   - After `0x34`, `VISO14229` `Download` (`0x1000AD80`) loops `0x36`
     TransferData: chunk length is `min(remaining, maxBlockLen-2)`, where
     `maxBlockLen` is parsed from the `0x34` response; block sequence counter
     is optional per channel config (`[channel+0xc478]`), and builder
     `0x10007BC0` encodes `36 [seq] <data>`. Then `0x37`
     RequestTransferExit (builder `0x10007C10`: `37 [checksum bytes]`) is
     sent. The UDS `0x34` positive response therefore sets chunk size, not a
     fixed SDD constant.
6. **Named parameter map from `SWDLInterface.dll` (`0x10026428` region).**
   `swdl_param_table.txt` records the runtime table. Key entries:
   `ISO14229_PROTOCOL_VERSION`->`0x400`, `ISO14229_CAN_BAUD_RATE`->`0x406`,
   `ISO14229_CAN_ID_SIZE`->`0x408`,
   `SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE`->`0x40A`,
   `SWDL_PARAM_AUTO_TESTER_PRESENT`->`0x500`,
   `SWDL_PARAM_NUMBER_OF_SECURITY_CONSTANTS`->`0x501`,
   `SWDL_PARAM_SECURITY_ALGORITHM_ID`->`0x502`,
   `SWDL_SECURITY_CONSTANTS`->`0x503`,
   `SWDL_PARAM_ACCESS_TIMING_PARAMS`->`0x504`,
   `SWDL_PARAM_DATA_FORMAT_ID`->`0x1000`,
   `SWDL_PARAM_ADDR_LEN_FORMAT_ID`->`0x1001`,
   `SWDL_PARAM_ADDRESS_BYTES`->`0x1002`,
   `SWDL_PARAM_OPTIONAL_EXIT_BYTES`->`0x1003`,
   `SWDL_PARAM_NUMBER_OF_TR_OPTIONAL_BYTES`->`0x1004`.
   This table is a name-to-parameter-ID mapping, not proof of the values
   supplied for a specific L319 job.

### Inferred / not yet proven

- The actual values of `SWDL_PARAM_DATA_FORMAT_ID`,
  `SWDL_PARAM_ADDR_LEN_FORMAT_ID`, `SWDL_PARAM_ADDRESS_BYTES` and
  `SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE` used for a 2007 L319 PCM job are not
  recovered from `SWDOWNLOAD.UMF`/the job bytecode yet.
- `0x0301` and `0x0203` option payloads are decoded at the byte-construction
  level only; their ECU semantics are not proven.
- `0x36` block sequence counter inclusion depends on the VISO channel
  configuration/parameter (`[channel+0xc478]`); the value used for the PCM
  channel is not yet proven.
- No PCM service request was sent in this round; this remains an offline
  protocol reconstruction, not a live capability claim.

### Next offline question

Recover the concrete L319 MY07 job parameter values (DFI, ALFI, address bytes,
software download phase) from `SWDOWNLOAD.UMF`/`SWDLInterface` callers or the
MY10-era `L319_201000\PCM.exml` descriptor, and decode the `0x0300`/`0x0301`/`0x0203`
payload fields. Then turn the proven request template into a read-only bench
probe plan that never sends `0x27` seeds or `0x31`/`0x34`/`0x36`/`0x37`
without separate approval.

## Concrete L319 MY07 job defaults: DFI/ALFI/address/phase (2026-12-21 round 4)

### Scope and artefacts

Offline static analysis only. No PCM request sent, no COM port, no ECU or
relay state changed. Re-read `PAG_SWDL.dll` (SHA-256
`32106F648698FA51D97D53F9C3A81D7C91214EE817C11E694AFFF69471BE5E09`),
`..\sdd_pcm_read\PCM.exml.decrypted`, `..\sdd_pcm_read\pag_objdump.asm`,
`..\sdd_pcm_read\SWDOWNLOAD.UMF`, and `..\sdd130_vmdk_list.txt`. Extracted
`L319_201000\PCM.exml` from the SDD VMDK to
`..\sdd_pcm_read\x2010\PCM.exml` (still encrypted, not decrypted this round).

### Proven findings

1. **The SWDL parameter block is embedded at `job+0x38`.** `PAG_SWDL.dll`
   job constructor `0x10004e40` area does `lea edx,[esi+0x38]` at
   `0x10004e65`, pushes `edx` at `0x10004e68`, and calls `0x10002960`
   at `0x10004e87`. Addresses below are offsets in that block; add
   `0x38` for the job object offset.
2. **Defaults in the parameter-block constructor `0x10002960`:**
   - `0x100029b7: mov BYTE PTR [ecx+0x3a],dl` — `dl=0` (`xor edx,edx`
     at `0x10002964`), so **DFI default = `0x00`**.
   - `0x100029ba: mov BYTE PTR [ecx+0x3b],0x44` — **ALFI default =
     `0x44`**, i.e. 4-byte address and 4-byte length.
   - `0x100029be: mov DWORD PTR [ecx+0x3c],eax` with `eax=0` at
     `0x10002973` — inline address-bytes buffer default zero.
   - `[ecx+0x4]` (software-download phase) is zeroed by the same
     constructor (`0x10002977`), so **phase default = 0**.
3. **The `SetParameter` handlers write that same block:**
   - param `0x1000` (`SWDL_PARAM_DATA_FORMAT_ID`) -> handler
     `0x10002e48`: `mov BYTE PTR [edx+0x3a],cl`.
   - param `0x1001` (`SWDL_PARAM_ADDR_LEN_FORMAT_ID`) -> handler
     `0x10002e73`: `mov BYTE PTR [edx+0x3b],cl`.
   - param `0x1004` -> handler `0x10002e67`: `mov DWORD PTR [edx+0x4c],ecx`.
   - param `0x1002` (`SWDL_PARAM_ADDRESS_BYTES`) has no scalar
     `SetParameter` handler (falls to `0x10002e61` return `0x801`); it
     is the byte-stream parameter that fills the inline buffer at
     block `+0x3c` (= job `+0x74`). This matches the builder reading
     `lea eax,[esi+0x74]` at `0x10008053`.
4. **The download call reads the block through the job pointer:**
   `0x10008046: movzx ecx,[esi+0x73]` (ALFI),
   `0x1000804f: movzx edx,[esi+0x72]` (DFI),
   `0x10008053: lea eax,[esi+0x74]` (address bytes), then
   `0x10008060: call 0x10011336` (`PAG_SWDL_Download`). Since
   `job+0x72 = block+0x3a`, `job+0x73 = block+0x3b`,
   `job+0x74 = block+0x3c`, the calls agree with the defaults above.
   This corrects the round-3 shorthand: params `0x1000`/`0x1001` do not
   write `job+0x72`/`+0x73` directly; they write the embedded block at
   `job+0x38+0x3a/0x3b`.
5. **The pre-2010 L319 PCM descriptor does not override DFI/ALFI/phase.**
   `..\sdd_pcm_read\PCM.exml.decrypted` (`L319_200400\PCM.exml`, diesel
   `PCM_SYSTEM_A_3`, `L319 MY05 V6DIESEL`) lists only the SWDL properties
   in lines 21-30: baud rate, CAN ID size, protocol version, max data ID,
   security algorithm ID 0, number of security constants 5, key const ref
   26, RX timeout 5000, max retry period 6000, read ECU serial no 1,
   max pending period 60000. It has no `SWDL_PARAM_DATA_FORMAT_ID`, no
   `SWDL_PARAM_ADDR_LEN_FORMAT_ID`, no `SWDL_PARAM_ADDRESS_BYTES`, and no
   `SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE`. Therefore the constructor
   defaults apply for this descriptor: **DFI `0x00`, ALFI `0x44`,
   phase 0**. The address bytes for each `34` request are supplied per
   download file, naturally the 4-byte big-endian VBF block start.
6. **Do not carry MY10 values back to MY07.** Prior lane evidence records
   `L319_201000\PCM.exml.decrypted` as MY10, 11-bit `0x7E0/0x7E8`,
   `SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE=3` for the 2.7 diesel. That phase
   selects the phase-3 erase routine branch (`0xFF00`), while the old
   descriptor's absent phase takes the default branch (`0x0302`).

### Resulting PCM flash request template (for offline/bench design only)

For the pre-2010 L319 MY05/MY07 diesel descriptor, the reconstruction is:

- `10 02` programming session; poll `22 D1 00` until first data byte `02`.
- `3E 80` stay-awake as broadcast per `PAG_SWDL`.
- `27 01` / `27 02 <key>` level 1 in `PAG_SWDL` (`SA_PcmSecurityWrite_01`
  levels `0x05/0x11/0x13` are a different service-action path).
- `31 01 03 00 <2-byte option>` before security (role unproven).
- `31 01 02 03 <26-byte option>` polled by `31 03 02 03` until status
  `0x30`/`0x32` (payload semantics unproven).
- `31 01 03 01 <4-byte option>` per file list entry (role unproven).
- `31 01 03 02 <start_be32><len_be32>` erase per VBF erase pair, under
  phase 0 default.
- `34 00 44 <start_be32> <length_be32>` RequestDownload.
- `36 <seq?> <data>` chunks bounded by `maxBlockLen` from the `34`
  response; sequence-counter inclusion still unproven.
- `37` RequestTransferExit, optional checksum bytes.

This is a static template, not a live capability claim. The car already
rejected `0x23` (`0x13`) and `0x35` (`0x11`) in default/extended sessions;
no read-back route is established.

### Proven / inferred / unknown

Proven: constructor defaults DFI `0x00` / ALFI `0x44` / phase 0 in
`PAG_SWDL.dll`; parameter block at `job+0x38`; no DFI/ALFI/phase
override in the extracted pre-2010 L319 diesel `PCM.exml`; MY10
descriptor sets phase 3.

Inferred: MY07 uses the same pre-2010 descriptor (VIN/DB mapping not
inspected); `SWDOWNLOAD.UMF` at run time does not override absent
descriptor values with a nonzero phase; each download file uses its VBF
block start as the 4-byte address; `SWDL_PARAM_ADDRESS_BYTES` stream
fills block `+0x3c`.

Unknown: whether `SWDOWNLOAD.UMF` supplies a nonzero `SW_DLOAD_PHASE` for
MY07 through another source, exact meaning of `31 01 03 00`/`03 01`/`02 03`,
and whether a PCM in programming session + level-1 security accepts
`0x35` upload. No PCM request was sent.

### Next offline question

Inspect `SWDOWNLOAD.UMF` bytecode around the `Set SW_DLOAD_PHASE to %d`
call and the descriptor property lookup to prove whether an absent
`SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE` leaves phase 0 or is overwritten by
`SWDOWNLOAD`; then check whether the `NNV505100` VBF block start addresses
are passed unchanged as `SWDL_PARAM_ADDRESS_BYTES` to `34 00 44`.

## Round 5: PAG_SWDL call mapping, phase logic, legacy read apps (2026-12-21)

### Scope and artefacts

Offline static analysis only; no PCM request, COM port, ECU or relay state
changed. Reused `..\sdd_pcm_read\pag_objdump.asm`, the extracted
`extra\PAG_SWDL.dll` (SHA-256 `32106F648698FA51D97D53F9C3A81D7C91214EE817C11E694AFFF69471BE5E09`),
`strings\X2_PCM_DATA_RD.UMF.txt`, `strings\ECM_DATA_RD.UMF.txt`, and the
L319 MY07 SPA descriptor `sdd130_files\...\SPA\JLR5E\WORKING\L319MY07\pids\PCM.xml`.

### Proven findings

1. **Upload/download call-target mapping corrected by IAT lookup.**
   `PAG_SWDL.dll` thunk `0x10011336` -> IAT `0x100153f0` ->
   `VISO14229.dll ?ISO14229_Upload@@...`; thunk `0x10011330` ->
   IAT `0x100153ec` -> `?ISO14229_Download@@...`.
   The per-file comms routine `0x10007f60` reads dword `[job+0x84]`
   at `0x10007f6c` and tests its low byte at `0x1000802f`
   (`cmp BYTE PTR [esp+0x10],0; je 0x10008067`). Zero selects the call
   at `0x1000808f` (`ISO14229_Download`); nonzero selects `0x10008060`
   (`ISO14229_Upload`). The job/param constructor `0x100029ce` zeroes
   block `+0x4c` = `job+0x84`, so the default direction is **Download**.
   The upload path is generic PAG_SWDL code reachable only if a job sets
   that field; no L319 PCM descriptor or SWDOWNLOAD flow was found to set it.
2. **Phase 0 selects erase routine `0x0302`; nonzero selects `0xFF00`.**
   `PAG_SWDL.dll 0x100053f0` tests dword `[job+0x3c]` (param block `+4`).
   Phase `0`: `job+0x38 = 0`, `job+0x160 = 0x0302`, timings `0x3e8`.
   Phase nonzero: `job+0x38 = 3`, `job+0x160 = 0xFF00`, timings `0x96/0x4b`.
   The per-file routine `0x10007f60` repeats the guard at `0x10007f68`:
   if `[job+0x3c] == 0` it forces `[job+0x38] = 0`.
3. **Address-bytes buffer is written only through the parameter API.**
   SetParameter stream handler for param `0x1002` (`SWDL_PARAM_ADDRESS_BYTES`)
   at `0x100030b4`-`0x100030e2` copies up to 10 bytes into param block
   `+0x3c` = `job+0x74`. DFI param `0x1000` handler `0x10002e48` writes
   block `+0x3a` = `job+0x72`; ALFI param `0x1001` handler `0x10002e73`
   writes block `+0x3b` = `job+0x73`. No other PAG_SWDL code writes those
   job bytes. At `0x10008082` the buffer address `job+0x74` is passed to
   `ISO14229_Download` together with ALFI `[job+0x73]` and DFI `[job+0x72]`.
4. **SWDOWNLOAD.UMF sets parameters per descriptor key.** Embedded strings
   in `SWDOWNLOAD.UMF`: key `PARAMETERS 14229 SW DOWNLOAD PHASE` at
   `0xe5b`, log `Set SW_DLOAD_PHASE to %d Parameter Reply = 0x%x` at
   `0x1f79`, and external symbols `SWDL.SWDL_SetByteStream` /
   `SWDL.SWDL_SetParameter` in the symbol table around `0x8cfe`/`0x8d1e`.
   Descriptor check: `L319_200400\PCM.exml` (L319 MY05 V6DIESEL) has no
   `SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE`; `L319_201000\PCM.exml.decrypted`
   sets it to `3`. The SPA `L319MY07\pids\PCM.xml` has no L319 MY07
   V6DIESEL entry (last L319 V6DIESEL 29-bit entry is MY05) and its
   `<swdl>` block carries only protocol/CAN-ID properties; it is a
   diagnostics descriptor, not the flash descriptor.
5. **Legacy data-recorder apps do not give a PCM read-back route.**
   `X2_PCM_DATA_RD.UMF` (strings at `0x4d3`, `0x7e9`, `0x871`-`0x8d2`,
   `0x957`) reads Mode `0x22` PIDs and Mode `0x23` DMR memory blocks for
   legacy Jaguar strategy names (`XAAS1`, `XBAR9`, `XBAS1/2/4`, `XAAR8`).
   `ECM_DATA_RD.UMF` reads DMR/freeze-frame data for older ECMs. Neither
   is a SID201/204 L319 descriptor path, and the car already rejects
   `0x23` with NRC `0x13`.

### Proven / inferred / unknown

Proven: PAG_SWDL IAT mapping (Upload = `0x100153f0`, Download =
`0x100153ec`); default direction Download (`job+0x84 = 0`); phase 0 ->
routine `0x0302` and nonzero -> `0xFF00` (`0x100053f0`, `0x10007f68`);
address-bytes buffer job+0x74 filled only via SetParameter stream `0x1002`;
absence of phase property in L319_200400 descriptor; legacy apps are
non-L319.

Inferred: an absent `SWDL_PARAM_SOFTWARE_DOWNLOAD_PHASE` yields phase 0
(SDD supplies defaults for absent SWDL properties such as
`SWDL_PARAM_READ_ECU_HARDWARE_NO` and `SWDL_PARAM_PRE_REQ_SEC_SEED_DELAY`,
which are also missing from L319_200400); `SWDOWNLOAD.UMF` passes each
VBF block start unchanged to `SWDL_SetByteStream(0x1002)`.

Unknown: bytecode-level proof that `SWDOWNLOAD.UMF` writes 0 (not garbage)
when the property is absent; the exact UMF routine that reads the
`PARAMETERS 14229 ...` key and how it maps to descriptor properties; the
exact caller of `SWDL_SetByteStream(0x1002)` in the SWDOWNLOAD flow.
No PCM request was sent.

### Next offline question

If more precision is wanted: decode UMF bytecode references to the
`PARAMETERS 14229 ...` keys and `SWDL.SWDL_SetByteStream` to confirm the
missing-property default and the per-file address source. Otherwise the
SDD read/flash route is fully mapped: UDS `22`/`10 02`/`27`/`31`/`34`/`36`/`37`
only, generic CCF upload only, no PCM firmware read-back path, and live car
rejects `0x23`/`0x35`.
