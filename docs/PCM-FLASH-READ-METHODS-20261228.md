# Full SID201/SID204 PCM flash read options

Research date: 2026-12-28. Scope: offline evidence and public vendor material. No ECU access, purchases, account creation, or writes.

## Executive finding

**Most practical route:** obtain a reputable tuner with a supported PCMFlash Module 43 or AutoTuner setup, and have them perform an identified, read-only OBD backup of this exact PCM. Confirm in advance that their tool can save the complete physical read, not only a virtual/VBF file. This is vendor-claimed support, not locally tested.

**Fallback:** direct MPC563 BDM read by an ECU bench specialist, after identifying the exact board revision and debug pads. Do not buy an adapter from processor family alone. The processor BDM can potentially expose internal flash; external flash may require a separate bus-aware read method.

Do not patch the running PCM to widen the 0x23 allowlist as the next step. Existing firmware evidence and the successful limited reads establish an application-level bounded reader, not a safe mechanism to dump all executable storage. The bench's calibration ID differs from the local VBF; do not flash the VBF or a patched copy to resolve that mismatch.

## What the image and local tests establish

- Extracted original: `C:\Users\jcian\AppData\Local\Temp\opencode\d3pcm\NNV505100.original.bin`, 8,388,480 bytes, base `0x80000`, ending address `0x87FFF80` (exclusive). Hash recorded in `BENCH-PCM-VS-IMAGE-CALIBRATION-MATCH-20261228.md`: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- VBF contains six sparse records: `0x80000/0x800`, `0x81400/0xCEC00`, `0x160000/0x20000`, `0x400000/0x80000`, `0x840000/0x3D100`, `0x87FF40/0x40`. These are target addresses, not proof of individual physical chips.
- No VBF bytes cover `0x000000–0x07FFFF`. This is a VBF omission, not evidence that address space is empty or that it contains a bootloader.
- Image strings identify `ERCOSEK V4.1.16 MPC555`; this conflicts with vendor descriptions of SID201/SID204 using MPC563. The local image does not prove the physical bench processor marking. Verify package markings and ECU PCB before selecting a BDM script or memory map.
- `M58BW016DB` is a 16-Mbit (2-Mbyte), 32-bit parallel burst flash part, not SPI. Its presence in aftermarket readout listings is not proof it is fitted to this exact SID201/SID204 board.
- Bench identity is `F188=NNV505100`, `F113=NNW507860`, `F191=NNN501000`, but `F124=NNS505550 - 4269`. Image contains `NNS504500 - 4269`. A full bench read could resolve contents; F188 alone does not prove image equivalence.
- Local 0x23 capture reads only the allowlisted windows `0x150000–0x15FFFF`, `0x7F8000–0x7FE4D4`, and `0x7FE55C–0x7FFFFF`. Earlier probes returned NRC `0x13` for tested conventional ALFIDs; later bench captures demonstrate a custom accepted format. 0x35 returned NRC `0x11`, including in extended session.

## Options

| Method | Coverage potential | What is needed | Assessment |
|---|---|---|---|
| Existing UDS 0x23 | Only known allowlisted ranges | Correct transport, custom wire format, stable bench power | Already useful for allowed windows; cannot provide VBF's full sparse coverage. |
| Other normal UDS services / DID | No known full-image route | Exact undocumented service/DID would need evidence | Static application dispatch lacks 0x34–0x37. 0x35 has been explicitly rejected. No known DID exposes the complete flash. |
| Widen 0x23 allowlist | Maybe, if handler trusts the table and physical ranges are mapped | A valid write/update mechanism, recoverable spare PCM, exact patch procedure, independent dump validation | Technically plausible but high risk and not a read-only experiment. Table at VA `0xAEB90` resides in executable image; changing it means modifying firmware, not a diagnostic setting. |
| MPC563 BDM | Internal processor flash, possibly debug-accessible memory | Board-level BDM access, compatible tool/adapter, exact pinout and device config, stable supply | Best technical fallback for a specialist. Availability and full external-flash coverage remain unverified for this ECU. |
| External M58BW016DB direct read | External 2-Mbyte parallel flash contents | Confirmed component; board-aware access or safe desolder/socket adapter; 32-bit parallel programmer | Not an SPI clip job. In-circuit bus loading/CPU contention can invalidate reads or damage board. |
| PCMFlash Module 43 | Vendor lists SID201/SID204 read/write/checksum | Supported PCMFlash release/module, compatible Scanmatik or approved interface, stable OBD/bench power, exact protocol selection | Strong candidate; published listings state RD/WR/CK, but do not disclose enough to prove full-read completeness or exact bench wiring. |
| AutoTuner | Vendor lists SID201/SID204 MPC563 OBD read/write | AutoTuner interface/subscription and supported vehicle/ECU selection | Strong candidate; OBD operation advertised. Confirm exact L319 year/ECU and read format before booking. |
| KESS / KTAG / FLEX / CMD | Various tools support some SID ECU families | Exact current protocol list and tool-specific cable/adapter | No exact, sufficiently direct public evidence was established here for this specific PCM and full-read mode. Do not treat generic MPC563 support as SID201/SID204 support. |

### 1. UDS and allowlist patch theory

Known service table lists ordinary diagnostics including `0x22`, `0x23`, `0x27`, `0x2F`, `0x31`, and proprietary `0xBA/0xBB`; application dispatch omits `0x34–0x37`. The separately inspected SDD ISO-14229 library supports upload/download APIs, but library capability does not mean this PCM implements those services. The PCM's `0x35` NRC `0x11` is direct negative evidence for normal upload.

Firmware contains an address/range table at VA `0xAEB90` in the extracted executable range. Given the custom `0x23` behavior and observed ranges, it is plausible the handler consults this table at runtime. It is **not yet proven** that this exact table is the active copy, that it can be changed without affecting other checks, or that the handler can read every mapped region. Multiple descriptor-table copies elsewhere in the image warn against assuming a single active copy.

Extending the table to cover `0x80000–0x87FFF80` could expose code and calibration bytes only if:

1. The table is active and entries are start/end bounds in the assumed format.
2. Handler accepts the larger targets and uses a safe memory-copy path.
3. CPU address map maps all those regions to readable storage.
4. Returned chunks can be read without watchdog/reset, access faults, or corrupting live operation.

This would require programming a modified executable/strategy, likely through a separate supported flashing path. It is therefore not a benign OBD-only read test. A bad image, wrong checksum, interrupted write, or table-format error can brick the PCM. Reading code while executing XIP from flash is not inherently impossible, but bus/flash timing, protection, aliasing, and address-map boundaries must be verified; never assume arbitrary addresses are safe. The `0x0–0x7FFFF` boot gap is especially unknown. If pursued later, use an exact spare PCM and a proven independent recovery method first.

No other service is currently evidenced as a full-read alternative. Security access or RoutineControl might gate vendor programming flows, but local SDD DLL evidence establishes only library routines and seed requests, not a read routine, valid key, or safe routine ID. Do not probe candidate keys or unknown routines.

### 2. BDM and external flash

MPC56x BDM is a processor debug interface, distinct from conventional ARM-style JTAG. NXP application note AN2387 documents the MPC56x BDM connector/interface; signals include debug clock/data and reset/reference/ground. Exact pin numbers on this PCM's PCB are **not established**. Do not apply a generic 10-pin pinout to an unidentified header or pads.

Practical specialist workflow:

1. Identify ECU label, board revision, processor top marking, and flash markings from clear photos.
2. Find the board-specific BDM pad/header map and voltage levels. Confirm target reference voltage and ground with an unpowered board.
3. Use a compatible MPC5xx BDM interface (for example, a supported P&E/USBDM-class setup) with the correct target definition and scripts. Compatibility with this specific ECU is not verified.
4. Read processor internal flash to a file; repeat the read and compare hashes. Preserve raw read and tool logs.
5. Separately identify external flash. If M58BW016DB is present, use a programmer/interface that explicitly supports its 32-bit parallel burst protocol and package, or board-aware specialist equipment. Do not use an SPI clip/programmer.
6. Reconcile chip contents against VBF block addresses, processor address map, checksums, and repeated reads. Avoid writing/erase commands.

The 2-Mbyte M58BW016DB cannot alone explain every VBF target address by simple physical offset. VBF addresses may be CPU-mapped/aliased and other blocks may reside in processor flash or other devices. Chip-to-address mapping requires board evidence and a valid target memory map.

Risks: wrong voltage/pin mapping can damage ECU; BDM can halt/reset the processor; an erase/program command can destroy contents; in-circuit external reads may contend with the processor or other bus masters. Opening/sealing the ECU risks moisture ingress. BDM provides no automatic proof that all VBF ranges or identity/calibration storage were captured.

### 3. Aftermarket tools

- **PCMFlash Module 43:** PCMFlash manual and distributor listings call out Discovery 3 2.7 TDV6 SID201/SID204 with read/write/checksum. Exact listing: <https://ecutools.eu/chip-tuning/pcmflash/module-43/>; module manual: <https://pcmflash.ru/legal/manual.pdf>. Public descriptions label this an ECU protocol/module, but the retrieved material does not expose exact cable pinout, mode, full-vs-virtual read behavior, or exact bench procedure for this ECU. Ask vendor/operator to confirm those points and whether it reads the actual ECU rather than reconstructing from a server/VBF.
- **AutoTuner:** vendor page says SID201/SID203/SID204, MPC563, OBD read/write for Land Rover 2.7 TDV6: <https://autotuner.com/blogs/news/siemens-sid201-sid203-sid204>. This is explicit vendor capability evidence, not independent verification on this bench PCM. Confirm ECU identification and whether saved file is a complete physical read.
- **Magic Motorsport FLEX:** product platform supports OBD/Bench/Boot generally: <https://www.magicmotorsport.com/en/flex/>. Its model-specific vehicle list is the controlling evidence; generic platform description does not prove coverage for this exact SID201/SID204.
- **KESS/KESS3, KTAG, CMD Flash:** no exact model/protocol evidence was strong enough in this research pass to recommend any one as a confirmed solution. Ask for exact ECU family, protocol ID, read coverage, and recovery procedure. Do not infer support from “MPC563” alone.
- **ECU-file seller listings** that divide a dump into `95320 EEPROM + M58BW016DB flash + MPC563 processor flash` suggest multiple storage domains can matter on some MPC563 ECU designs. This is not proof of this ECU's fitment or a complete dump recipe. Treat such listings as seller claims.

For any vendor read, request the raw saved read, tool log, exact ECU ID, protocol/mode, address/size coverage, and whether EEPROM/internal/external flash are included. Repeat read and compare hashes. Keep original untouched.

### 4. BAM / bootloader / serial BSL

The local image is extracted only from `0x80000` upward, so it cannot establish whether the lower region contains BAM, a bootloader, or protected data. The string inventory reports ERCOSEK/MPC555 but no confirmed BAM/BSL signature or serial boot implementation. Absence of a string is weak negative evidence for machine code.

MPC5xx devices have reset/debug and boot-configuration behavior described in processor references, but no board-specific evidence here proves an accessible serial boot-assist path on this PCM, its boot straps, UART pins, or a read-memory command. Siemens/Continental BSL claims from unrelated SID variants must not be transferred to this board. No physical boot-mode experiment is recommended until exact processor and board documentation are found.

## Cost / effort and recommendation

1. **Primary: ask a specialist already equipped with PCMFlash Module 43 or AutoTuner.** Lowest hardware/board risk and most likely quick path. Cost is service-dependent; no price is asserted. Ask for read-only full backup, exact ECU identification, raw binary, mode, and coverage. Do not authorize writing. A laptop alone is not enough; these ecosystems require their licensed interface/software and usually a dedicated stable supply/bench harness.
2. **Fallback: BDM specialist with exact board-specific setup.** Higher effort: ECU opening, pad identification, BDM tool and target script, plus separate external flash handling if applicable. Better control over physical storage, but not guaranteed complete without mapping. Do not buy hardware until PCB/processor and tool support are confirmed.
3. **Keep current 0x23 reader as a bounded supplement.** Capture allowed windows and verify gaps/retries, but do not call this a full dump. No need to alter firmware.
4. **Do not choose the allowlist-patch path now.** It requires a write and recovery capability that the project does not yet possess, and it may still omit hidden/protected flash or non-VBF storage.

## Local evidence index

- `docs/PCM-OBD-READ-ATTEMPT-2026-12-21.md` — tested 0x23 ALFIDs, NRC 0x13, 0x35 NRC 0x11, transport details.
- `docs/PCM-FLASH-REIMPLEMENTATION-PLAN-2026-12-20.md` — SDD UDS library evidence, security limits, sparse VBF blocks, recovery and safe bench ladder.
- `docs/SDD-RUNTIME-AND-FLASH-RECOVERY-2026-12-19.md` — SDD runtime and flash-stack limitations.
- `docs/BENCH-PCM-VS-IMAGE-CALIBRATION-MATCH-20261228.md` — exact bench/image identifiers and calibration mismatch; 0x23 window capture summary.
- `docs/PCM-SDD-READ-PROTOCOL-2026-12-21.md` — SDD/VBF pairing and protocol notes.
- `docs/PCM-OBD-READ-RUNBOOK-2026-12-21.md` — read-only setup/runbook.
- `docs/README.md` — project evidence index.
- `C:\Users\jcian\AppData\Local\Temp\opencode\d3pcm\NNV505100.original.bin` and adjacent `NNV505100.manifest.json` — local image and block manifest.
- `C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\docs\pcm-evidence-2026-12-21\` — prior focused evidence reports (folder).
- `C:\Users\jcian\OneDrive\Desktop\IT\discovery 3\sdd reverse engineering\` — prior SDD reverse-engineering artifacts, including extracted SDD files; see also the SDD runtime note above.

## Public sources and evidence grade

- **Primary/official technical:** NXP MPC561/MPC563 reference manual, <https://www.nxp.com/docs/en/data-sheet/MPC561RM.pdf>; NXP AN2387, <https://www.nxp.jp/docs/en/application-note/AN2387.pdf>. Establish processor debug/BDM interface principles, not this PCM's board pinout.
- **Manufacturer datasheet copy:** ST/Micron M58BW016DB datasheet, <https://media.digikey.com/pdf/Data%20Sheets/Numonyx/Numonyx_M58BW016DB,DT,FT,FB.pdf> (alternate listing: <https://www.alldatasheet.com/datasheet-pdf/pdf/23169/STMICROELECTRONICS/M58BW016DB.html>). Establishes parallel 16-Mbit, 32-bit burst memory characteristics; exact ECU fitment unverified.
- **Vendor claims:** PCMFlash module listing/manual above; AutoTuner model article above; FLEX platform page above. Treat compatibility and read coverage as vendor claims until a saved bench read proves them.
- **Seller/community claims:** ECU-file listings and generic bench/BDM driver lists are not board-specific validation. No purchase/download was made.

## Unresolved

- Exact processor marking (MPC555 vs MPC563) and ECU PCB revision.
- Exact BDM pads/pinout, voltage levels, compatible interface and board-specific flash algorithm.
- Whether M58BW016DB is physically installed; exact mapping of all VBF addresses to internal/external devices.
- Whether any vendor's “read” returns a complete physical dump including external flash, processor flash, EEPROM/configuration, and any protected boot area.
- Active 0x23 allowlist table identity and whether permitted reads can safely cover executable regions.
- Contents and access method for `0x000000–0x07FFFF`.

## SDD upload/read path: expanded review

### Direct answer

**SDD 130 has generic UDS upload code, but its exposed upload feature is not a PCM flash-backup feature.** Existing reverse-engineering evidence maps the only runtime caller of `SWDL_StartUpload`/`SWDL_EnableUpload` to `SessionCcf.dll` and `CSessionCcf::UploadCCF`. `CCF_Upload.dll`, `SWDLTest.ocx`, and module UMFs describe vehicle configuration/CCF or VID/configuration readback. No PCM runtime plugin or PCM descriptor invokes the generic firmware upload or memory-read APIs. The inspected diesel PCM descriptor has empty `MEMORY_AREAS` and no upload/read-memory routine declaration.

Generic `SWDL32.dll::SWDL_UploadBlock` does implement a `0x35 RequestUpload` → `0x36 TransferData` → `0x37 RequestTransferExit` sequence and checksum handling. `SWDLInterface.dll` exports upload enable/start functions; `VISO14229.dll` and `ProtocolAccess32.dll` expose `0x35` and `0x23` helpers. Those prove reusable protocol machinery exists, not that SDD offers “Read ECU”, “Save ECU data”, “upload all flash”, or that the L319 PCM accepts it.

The PCM-specific job evidence points the other way:

- `SWDOWNLOAD.UMF` chooses its normal per-file direction as **download**. PAG_SWDL's job direction field defaults to download; no L319 PCM job path was found to set upload.
- `MODULE_PROG*.UMF` uses upload/readback for uploaded VID/configuration blocks and comparison, not a raw flash dump.
- `CCF_UPLOAD` and “GetUploadAllOptions” refer to configuration collection. “Upload all” here must not be read as “upload all PCM flash.”
- Current PCM static dispatch lacks `0x34–0x37` in the application service table. Bench requests for `0x35` returned NRC `0x11` in default and extended sessions. Generic SDD `0x35` code does not override the ECU's rejection.
- There is no evidence an SDD programming session or valid security state would make `0x35` available on this exact PCM. The fact SDD can enter programming mode and uses level-1 security for download does not establish upload acceptance.

**Could SDD's “upload” use 0x23 instead?** Generic protocol libraries expose `ISO14229_ReadMemoryByAddress` / service `0x23`, and `CFG_ISO14229.UMF` names `RD_MEM_BY_ADDRESS`. But the traced `SWDL_StartUpload` chain calls generic UDS `ISO14229_Upload`, whose transfer method is `0x35/0x36/0x37`; no PCM SWDL caller was found that substitutes `0x23` to upload a firmware file. Other memory-read API consumers were unrelated runtime modules. Legacy `X2_PCM_DATA_RD.UMF` uses service `0x23`/DMR for older Jaguar strategies, not this L319 SID201/SID204 PCM. The PCM's custom 0x23 reader is its own bounded application path and has the established allowlist; no SDD UMF was found that widens it.

**Can an upload UMF be scripted or triggered?** SDD exports make generic upload callable by an application/job, but no known supported PCM upload job exists. A manually constructed SWDL upload job would still send `0x35` and be rejected under observed conditions; inventing job values or changing session/security would be an unverified diagnostic experiment, not a supported full-read procedure. Do not trigger it on the installed PCM. No write is needed to test the already documented conclusion.

### SDD VBF folder and NNS505550

The SDD VBF directory is a **programming payload library**, not a dump store or a live-PCM readback cache. SDD can select and program applicable SBL/strategy/calibration VBFs. Finding a VBF with the desired calibration identifier could supply a reference file, but would not prove it is the exact bytes currently installed in the bench PCM.

Prior local image-index research records the SDD 130 VMDK VBF listing as 2,897 files and identifies `NNV505100.vbf`; it did not establish `NNS505550.vbf` or `NNS504500.vbf`. The extracted `sw_archive_L319.xml` evidence pairs `NNV505100.vbf` with `NNS505430.vbf` or `NNS505440.vbf` in certain assemblies, not `NNS505550`. Online commercial exact-name listings for `NNS505550-4269` were recorded as seller listings only, not verified VBF contents, hashes, or VIN applicability. The SDD 165 VBF set may be larger/newer, but no inspected local SDD 165 VBF inventory or authoritative index proves that it contains `NNS505550-4269`. Thus **SDD assets may help locate a calibration candidate, but currently do not provide the matching file or verify the PCM's full contents**.

Even if a matching NNS calibration VBF is found, it may be a separate calibration component paired with the NNV executable and possibly an SBL. Preserve the documented SBL ordering and assembly/VIN applicability requirements; do not flash a candidate just to compare it.

### Current artifact availability check

Checked current local paths on 2026-12-28:

- `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files` — **not present**.
- `C:\Users\jcian\OneDrive\Desktop\IT\discovery 3\sdd reverse engineering` — present, but current recursive file listing did not find the named runtime DLL/UMF assets; it holds prior notes and disassembly evidence.
- `\\100.108.197.117\E$\Archive\Data\Operating Systems Utilities Apps\Virtual Box os\WinXPJLR 130 Clone-disk001.vmdk` — **path exists and is reachable**. The VMDK was not mounted or extracted during this pass; therefore current direct inspection of its contents was not performed.
- `C:\Users\jcian\AppData\Local\Temp\opencode` — present, but no matching SDD runtime files were found in the targeted filename search.

Conclusions above rely on durable local documentation of prior offline extraction/static analysis, especially `PCM-SDD-READ-PROTOCOL-2026-12-21.md`; they are not a claim that the missing temp extraction was re-opened now. The share-backed VMDK can support a future offline inventory/extraction if needed, but is not required to answer whether the already-traced SDD upload caller is a PCM dump feature.

### Local SDD evidence references

- `docs/PCM-SDD-READ-PROTOCOL-2026-12-21.md`, especially “Read-back” (lines 115–151), upload call-graph proof (178–250), PAG_SWDL direction/parameters (281 onward), and final conclusions (520 onward).
- `docs/SDD-EXPOSED-CAPABILITIES-2026-12-18.md`, especially flash/programming exposure and VBF folder description (113–129).
- `docs/SDD-RUNTIME-AND-FLASH-RECOVERY-2026-12-19.md` — limits of runtime/VBF evidence and available extraction scope.
- `docs/ECU-WRITE-PATH-REVERSE-ENGINEERING-2026-12-19.md` — SWDL32, VISO14229, ProtocolAccess32, UMF and programming chain.
- `docs/PCM-FLASH-REIMPLEMENTATION-PLAN-2026-12-20.md` — no proven ECU upload path, security limits and safe bench ladder.
- `docs/BENCH-PCM-VS-IMAGE-CALIBRATION-MATCH-20261228.md` — bench F124 mismatch and absent matching VBF evidence.

**Updated recommendation:** SDD is useful as a source of *known-good candidate programming payloads and applicability metadata*, if a verified matching library entry is found. SDD's traced upload APIs do not provide a practical full PCM flash read for this ECU. Keep primary recommendation on an exact-model aftermarket read by a specialist; BDM remains fallback. For resolving `NNS505550`, prioritize authoritative SDD/VBF archive inventory or a verified bench read, not CCF upload or a custom SWDL upload job.
