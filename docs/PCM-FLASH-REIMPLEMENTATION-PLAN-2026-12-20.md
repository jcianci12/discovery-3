# SID201/SID204 flash reimplementation: evidence and plan

Date: 2026-12-20. Static/offline analysis only. No vehicle contact, ECU write,
purchase, or proprietary binary reuse. Target is a clean-room Python tool for a
spare/bench PCM, not a replacement for safety approvals.

## Conclusion

SDD 130 proves a UDS software-download stack exists. Its components expose
0x10, 0x27, 0x34–0x37 and 0x31, plus request-upload 0x35. SDD workflow also
checks VBF identity, orders an SBL first when required, and carries erase and
security parameters. Available evidence does **not** establish exact request
payloads, erase routine IDs, transfer chunk size, usable read access, or a
SID201/SID204 key. Do not implement writes until these are verified on a spare
PCM and the exact ECU variant.

## Evidence inventory

- Image: `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files\Program Files\JLR\IDS\Flash\Vbf\NNV505100.vbf`
  (1,755,556 bytes); `sw_part_number=NNV505100`, ECU address `0x10`, six data
  blocks, EXE. Parsed image:
  `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin`,
  base `0x80000`, size `0x7fff80`, SHA-256
  `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- VBF SHA-256:
  `0A2E8A8930F1AB98FEFCCFED033D7F84DDBFFBB2959C802B616A67BA29112F74`.
- Parsed VBF block descriptors (address, length): `0x80000/0x800`,
  `0x81400/0xCEC00`, `0x160000/0x20000`, `0x400000/0x80000`,
  `0x840000/0x3D100`, `0x87FF40/0x40`. All recorded block CRCs match
  CRC-16/CCITT-FALSE. Header file checksum `0x30EC1E0C` is reported by prior
  parser evidence; its calculation has not been independently reproduced here.
- Low-level extracted files under
  `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files\Program Files\JLR\IDS\Runtime\`.
  SHA-256: `VISO14229.dll`
  `4d81b5dbdc8d120a42ff73f49aebb46e1a588ec23fbc61373d0a3a3b1cd45612`;
  `SWDLInterface.dll`
  `b77a7ee8606b0670e493eed9db4da1904659feafe40b8907e3262c04645bf869`;
  `SWDL.dll`
  `8b6c070a1df435325506a6ec358337935f93d0584d31ec61b084d87b063ee97b`;
  `ModuleSecurityAccess.dll`
  `5b84719a0bd328c819ed7f858ebf44ad6d5ec1f2d7fc71a3576921a486be3e16`;
  `SA_PcmSecurityWrite_01.dll`
  `183f09cd419c2f5cc79e0833eb6eeabef8260843f3016cf7b9da7b39f9495f6c`;
  `AlgData.dll`
  `fee7a76eff0fdde6f241c5000c89a2651e96ebd22c59a3e7486fd83cec21730c`.
- Related existing analysis: `ECU-WRITE-PATH-REVERSE-ENGINEERING-2026-12-19.md`,
  `SDD-SECURITY-ANALYSIS-2026-12-19.md`,
  `SDD-RUNTIME-AND-FLASH-RECOVERY-2026-12-19.md`, and
  `PCM-CALIBRATION-IMAGE-SEARCH-2026-12-20.md` in this directory.

## Static protocol evidence

| Item | Evidence | What remains unknown |
|---|---|---|
| Session | `VISO14229.dll` has DiagnosticSessionControl export/log strings; SWDL call path uses 0x10. | Exact session subfunction/order for this calibration job. |
| Security | `SA_PcmSecurityWrite_01.dll` logs PCM seed requests for `27 05`, `27 11`, `27 13`, reads `F18C`, and calls `ALGDATA_GetData` and `SECALG_GetSecurityKey`. | Which level gates programming; seed/key lengths and algorithm inputs. |
| Download | `VISO14229.dll` exports RequestDownload, TransferData, RequestTransferExit, RequestUpload, RoutineControl. Strings name 0x34, 0x35, 0x36, 0x37, 0x31. | Address/length encoding, data format, max block length, sequence counter behavior, routine IDs/options, responses and timings. |
| SBL/order | `SWDLInterface.dll` contains `GenerateJobFiles`, `OrderSWDLFiles`, `CheckSBLOrder`, `ValidateDownloadMethods`; string says SBL must be SWDL Order 1. | Whether this NNV505100 job needs separate SBL; this VBF itself is EXE and has no separately identified SBL block. |
| Erase | SWDL parameters include `SWDL_PARAM_ERASE_OPTION`; VBF strings include `VBF_SBL_ERASE_DATA`, `VBF_ERASE_DATA_ONLY`. | No erase-range mapping or routine identifier recovered. Do not infer address gaps as erase commands. |
| Job metadata | `SWDOWNLOAD.UMF`, `FLASH.UMF`, `FLASHFILE.UMF` include checksum and file start/size/checksum messages, module `PCM_SYSTEM_A`, and calibration-download labels. | UMF job branches and exact applicable job for this PCM remain to be traced. |

The VBF provides sparse address/length/data/CRC records, not a contiguous
programming prescription. The parsed BIN fills the range from `0x80000` to
`0x87FFF80` as represented by the parser; preserve original block boundaries
and gaps. Do not transmit the flattened BIN as one region. Existing analysis
identifies no VBF bytes below `0x80000`, but this does not prove boot contents
or recovery behavior.

## Security analysis limits

`AlgData.dll` exports `ALGDATA_GetData` and `ALGDATA_MaxDataLen`; it contains
little readable plaintext. `ModuleSecurityAccess.dll` exposes
`CSecurityAccess::GetSecurityCodePCM`, `SEC_ISO14229SecurityAccess`, and many
platform-specific routines. Strings include “Using X204 Diesel ECM Security
Algorithm” and `SA_PcmSecurityWrite_01.dll` demonstrably calls the security
provider. This establishes a callable security path in SDD, **not** that its
constants or algorithm apply to this L319 SID201/SID204. No seed/key, constants,
or validated key algorithm are claimed here. Record algorithms and inputs only
after independent static evidence pins them to the exact PCM; never brute-force
or send candidate keys.

## Read versus write capability

UDS library support for 0x35 is not proof the PCM accepts it. Likewise, 0x23
ReadMemoryByAddress support is not established by the current evidence. Known
read-only PCM services include `22 F188` and `22 2B40`; existing live DIDs
include `22 1297`, `22 1298`, and `22 168E`. Firmware image has no readable
service-hook map yet. No 0x23/0x35 probe should run on the installed vehicle
until documented address/length formats and safe bounds exist.

“Virtual read” and VBF-to-BIN conversion are not proven by local evidence.
Treat virtual read as a vendor feature claim, not proof of physical readback.
The SDD DLL supports RequestUpload 0x35 at library level, but operational
availability may be restricted, unsupported, or require security/boot mode.

## Clean-room converter and verification prototype

Implement parser/validator separately from transport:

1. Parse VBF header and block records with strict length, address overflow,
   duplicate/overlap, truncation, and trailing-data checks.
2. Retain each `(address, bytes, crc16)` tuple. Verify each block with
   CRC-16/CCITT-FALSE against known records. Preserve header identity and raw
   header checksum as opaque until its algorithm is confirmed.
3. Emit deterministic JSON manifest and sparse Intel HEX or address-tagged
   binary. Never silently fill address gaps or discard block boundaries.
4. Round-trip generated output against source records; compare SHA-256 and
   report every gap. Require explicit target part-number match.
5. Keep file CRC, block CRC, and ECU-side routine/checksum validation distinct.
   ECU-side checksum routine and expected result are unknown.

## Safe probe and bench plan

Probe script created, not executed:
`C:\Users\jcian\lilygo-can-sniffer\scripts\probe_pcm_flash_services.py`.
It uses python-can/python-can-isotp and configured 29-bit ISO-TP addressing.
It can request `10 03` only when explicitly enabled, read F188/F18C/2B40, and
request one seed for each of 27 05/11/13. It never submits a key or sends
0x34/0x36/0x37/erase/program. Seed requests can count toward ECU lockout; use
only with authorization and at most once per level. Do not run on vehicle now.

After a separate approval for a read-only car session: first retain existing
baseline identity/DIDs; then optionally request extended session and the three
seed levels once, with ignition/power stable and no retries. Do not issue
0x31 without a known routine identifier. Do not issue 0x23 or 0x35 until exact
read parameters are established on bench. Log raw CAN/ISO-TP, timestamps,
addressing, NRCs, and PCM identity; stop after timeout or NRC.

Bench acceptance ladder:

1. Obtain a spare, exact-match PCM and stable current-limited supply. Verify
   label, hardware/software IDs, connector pinout, and independent recovery
   method before power-up.
2. Implement offline VBF parser and fixtures. Validate each block CRC and
   generated manifest; no ECU attached.
3. Add read-only transport discovery on the spare: identity, DIDs, session
   support, seed lengths only. No key submission.
4. Determine genuine readback/upload support and backup completeness. A backup
   is acceptable only after repeat reads hash identically and address coverage
   is independently understood.
5. Reverse engineer security/session and erase/download parameters from static
   evidence and benign bench observations. No programming attempt until a
   recovery image and recovery procedure have passed a separate test.
6. Only then design write engine: per-block requests, response validation,
   sequence handling, keepalive/timing, power-loss stop conditions, final
   ECU-side validation, and post-write identity/readback.
7. Any car write requires explicit user approval, confirmed applicability,
   verified backup, stable power, and recovery plan. Default remains bench only.

Current next work: inspect UMF branching and SDD security configuration to map
the NNV505100 job and applicable access-level metadata; then test read-only
service support on a spare PCM. Do not infer flash protocol details from API
exports alone.
