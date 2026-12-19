# PCM calibration/software image search (2026-12-20)

## Result

**Strong exact-software candidate found in the SDD 130 VMDK:** `NNV505100.vbf`. The vehicle PCM returned F188 `NNV505100`; the VBF header names its software part number `NNV505100`. This is a direct identifier match, not yet proof that the file is correct for the vehicle's hardware, VIN, engine variant, or current flash state.

The file is an `EXE` VBF with six verified data blocks (1,754,432 payload bytes). It is not labeled `CAL`, `SBL`, or `DATA`; do not assume it is a standalone calibration-only payload. It may be a combined/monolithic executable component. No programming was attempted.

## Methods and local evidence

- Read prior SDD write-path, runtime, calibration-image, and CCF notes in `docs/operations/vehicles/discovery-3/`.
- Searched all 2,897 `.vbf` entries in `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_vmdk_list.txt`.
- Extracted only these VMDK files to the existing derived-evidence folder:
  - `Program Files\JLR\IDS\Flash\Vbf\NNV505100.vbf`
  - `Program Files\JLR\IDS\Flash\Vbf\NNV505190.vbf`
  - `Program Files\JLR\IDS\Flash\Vbf\NNV505210.vbf`
  - `Program Files\JLR\IDS\Flash\Vbf\L319_PCM_DIESEL_CCF.vbf`
- Original VMDK and original extracted evidence were not modified. No vehicle contact, SDD execution, payment, or download from a supplier.

### VMDK candidates

| VMDK path | Header / size | Interpretation |
|---|---|---|
| `Program Files\JLR\IDS\Flash\Vbf\NNV505100.vbf` | 1,755,556 bytes; `sw_part_number="NNV505100"`; `sw_part_type=EXE`; `ecu_address=0x10`; 6 blocks; 1,754,432 payload bytes; checksum `0x30EC1E0C`; VMDK timestamp 2006-07-21 | **Exact F188-named match**, highest-priority candidate. VBF contains embedded strings `LP1404400...` and `10102304AA`, consistent with the SID201-era part/software lead in the existing firmware search note. This string evidence is suggestive, not a full proven module/vehicle cross-reference. |
| `Program Files\JLR\IDS\Flash\Vbf\NNV505190.vbf` | 824,199 bytes; `sw_part_number="NNV505190"`; `EXE`; ECU `0x80`; 2 blocks; checksum `0x6DC6525E`; timestamp 2006-08-24 | Not F188 match and different target ECU address. Do not treat as PCM candidate. |
| `Program Files\JLR\IDS\Flash\Vbf\NNV505210.vbf` | 1,757,038 bytes; `sw_part_number="NNV505210"`; `EXE`; ECU `0x10`; 7 blocks; checksum `0x60F7CC4D`; timestamp 2007-07-17 | Same address and approximate image size, but **different software part number**. Candidate only if a JLR supersession/compatibility record maps it to this vehicle; that mapping was not found. |
| `Program Files\JLR\IDS\Flash\Vbf\L319_PCM_DIESEL_CCF.vbf` | 1,175 bytes; CCF asset | PCM CCF/configuration payload, not PCM engine strategy/calibration. |
| `Program Files\JLR\IDS\Flash\Vbf\L319_201000_PCM_DIESEL_2_7L_CCF.vbf` | 1,725 bytes; CCF asset | Later MY10 CCF asset, not a MY07 engine calibration. |

Other files in VMDK are numerous (2,897 total VBFs); exact F188 filename search found `NNV505100.vbf`. Search also found many other `NNV*.vbf` files, but without a matching software number or an authoritative applicability record they are not represented as PCM matches. The full 2,897-name listing remains the source for exhaustive filename review.

Extracted candidate path and SHA-256:

```text
C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files\Program Files\JLR\IDS\Flash\Vbf\NNV505100.vbf
SHA-256 0A2E8A8930F1AB98FEFCCFED033D7F84DDBFFBB2959C802B616A67BA29112F74
```

## VBF header and block verification

`NNV505100.vbf` is a readable ASCII VBF 2.0 header followed by binary blocks. Header fields observed:

- `sw_part_number = "NNV505100"`
- `sw_part_type = EXE`
- `network = CAN_HS`
- `ecu_address = 0x10`
- erase ranges: `0x00080000/0x00080000`, `0x00100000/0x00050000`, `0x00160000/0x00010000`, `0x00170000/0x00010000`, `0x00400000/0x00080000`, `0x00840000/0x00040000`
- `file_checksum = 0x30EC1E0C`

Parsed block layout (big-endian address and length; data followed by CRC-16/CCITT):

| Block | Start address | Data length | Stored CRC16 | Independently computed CRC16 |
|---:|---:|---:|---:|---:|
| 1 | `0x00080000` | `0x800` | `0x4B87` | `0x4B87` |
| 2 | `0x00081400` | `0xCEC00` | `0x0822` | `0x0822` |
| 3 | `0x00160000` | `0x20000` | `0xA202` | `0xA202` |
| 4 | `0x00400000` | `0x80000` | `0xB283` | `0xB283` |
| 5 | `0x00840000` | `0x3D100` | `0x75ED` | `0x75ED` |
| 6 | `0x0087FF40` | `0x40` | `0x9CE1` | `0x9CE1` |

The parser consumed the complete file, matched header block count/byte total, and verified every block CRC. Header `file_checksum` is observed but was not independently recomputed in this pass. Block addresses and erase ranges are recorded only; they are not write instructions.

Format description is cross-checked against public parser documentation: `https://github.com/dsch/vbftool` (VBF parser source) and `https://icanhack.nl/knowledge-base/reverse-engineering/oem-update-files/` (ASCII header, block framing and checksum overview). Implementations and VBF versions can add compression/signature fields; do not generalize this sample to every VBF.

## What SDD expects and where it gets files

Observed in SDD 130 artifacts and prior static analysis:

- Registry configuration names `C:\Program Files\JLR\IDS\Flash\Vbf` as flash file directory and `C:\Program Files\JLR\IDS\Xml` as schema directory.
- `SWDLInterface.dll`, `SWDL32.dll`, `VISO14229.dll`, `ProtocolAccess32.dll`, and `Apps\SWDOWNLOAD.UMF` form the identified download path. Strings/exports reference job ordering, SBL ordering, VBF compatibility checks, checksum checks, UDS session/security/download/transfer/exit/routine-control services.
- SDD flash metadata can identify software part number by PCM F188 (`FilePNPid=F188` in the L319 service-action format). F188 is therefore a key part-selection identity, but filename equality alone does not prove all required conditions.
- The MY07 `L319_Service_Errant_File.xml` contains no PCM software record. It cannot tell us whether `NNV505100` was the prescribed MY07 image or whether a newer superseding part exists.
- VMDK holds an SDD Flash VBF directory, including executable software VBFs; therefore the prior assumption that it contained only CCF VBFs was false. The targeted hit `NNV505100.vbf` is material new evidence.

**Likely download selection (inference):** SDD uses vehicle/module identity, software part number(s), module metadata and update applicability to select an ordered VBF job, potentially including SBL plus software/calibration components. This aligns with `PartType` values Strategy / Secondary Bootloader / Calibration in the service-action format and `CheckSBLOrder`/`FilePNPid` strings. The exact MY07 PCM job and any component dependency list were not recovered.

## Acquisition routes

| Route | Current evidence | Assessment for this target |
|---|---|---|
| Existing SDD 130 VMDK | Exact `NNV505100.vbf` found locally. | Best no-cost, offline candidate. Preserve its SHA-256 and compare header, embedded part strings, module hardware and official applicability before any use. It may be a historical level, not a safe update recommendation. |
| Official JLR TOPIx / SDD programming | JLR TOPIx documentation says SDD covers earlier model years; programming access requires a programming subscription. Official current SDD download and module-programming file instructions are at `https://topix.jaguar.jlrext.com/topix/service/procedure/1694991/ODYSSEY_GENERIC/G3345254/en_US?uid=G3345252` and the general FAQ `https://topix.jaguar.jlrext.com/topix/service/procedure/1700886/ODYSSEY_GENERIC/G4142441/en_US?uid=G4142440`. Public 2026 price table lists programming-only all-JLR access at £64/hour, £155/day, £317/week, £736/month, £2,275/year: `https://topix.jaguar.jlrext.com/topix/service/document/1804574?baseUrl=%2Fcontent%2Fdocument%2Fview%3Fid&messages=0&navpanes=0&statusbar=0&toolbar=1&view=FitH`. | Most authoritative route for VIN-specific applicability and supersession, but requires account/subscription and may deliver a later supported update rather than the current installed image. No access/purchase attempted. |
| VBF set supplier (tools4car) | Current page advertises SDD 165 set of 25,535 VBFs for £18.89, around 500 L319-related files, and downloadable filename/compatibility PDFs. It advises verifying exact file name before purchase. `https://tools4car.co.uk/product/jlr-calibration-files/` | Ask seller to confirm exact `NNV505100.vbf` and any superseding PCM VBF names in writing before purchase. SDD 165 set/version is not proven interchangeable with SDD 130. Do not buy based only on “L319” coverage. |
| Purchased original/ORI BIN | Existing research identified supplier listings: auto-remap originals (`https://auto-remap.com/original-files`), ecufile (`https://ecufile.net/`), tunerpad (`https://tunerpad.com/`), bnu (`https://bnu.to/`), and dyno-chiptuningfiles (`https://www.dyno-chiptuningfiles.com/`). Prior listing notes show examples keyed to SID201/SID204 and JLR software numbers; prices and availability are not re-verified here. | Request full-read provenance, exact ECU HW/SW/F113/F188, file size, read method, checksum and whether file is full flash or partial calibration. An ORI BIN does not automatically equal an SDD-ready VBF or a safe write package. No file purchased or downloaded. |
| Bench read from spare ECU | PCMFlash Module 43 is documented in project notes as supporting D3 2.7 TDV6 SID201/SID204 read/write/checksum. No bench read performed. | Potential route for a full image if exact matching donor ECU can be identified. Use spare ECU and validated protocol; retain read-only original and provenance. It does not establish applicability to the installed vehicle by model/year alone. |

**Best route:** first exploit the locally found exact F188-named VBF for offline comparison, then seek official TOPIx applicability/supersession information. If exact historical binary is required, obtain a verified full bench read from matching hardware or a seller-provided ORI whose identifiers and scope are documented. VBF-library purchase is useful only after confirming exact filename coverage.

## Mapping image to F188 and vehicle

Observed match chain:

1. PCM response at request `0x18DA10F1` / response `0x18DAF110` returned `F188 = NNV505100` (vehicle observation supplied in project evidence).
2. VMDK contains `NNV505100.vbf`.
3. VBF header declares `sw_part_number = "NNV505100"`.
4. Binary strings include `LP1404400...` and `10102304AA`, a SID201-related identity lead in the existing ECU firmware search note.

This is strong evidence the file is relevant to the same software identifier. It does **not** prove exact ECU hardware compatibility, installed strategy/calibration split, legal update path, VIN applicability, or that the VBF is the complete/current sequence. Model year and SID201/SID204 assumptions are not sufficient selectors.

## Before any future programming decision

- Record PCM identity from the actual target: F188, F113 part number, hardware number, VIN/module identity, calibration identifiers, and physical ECU label. Reconfirm responder address.
- Obtain official SDD/TOPIx applicability and supersession chain for this exact VIN and module. Confirm whether `NNV505100` is current, obsolete, or replaced, and identify every required SBL/strategy/calibration component and required order.
- Compare VBF header fields, ECU address/network, block count, erase regions, version/current-part constraints, signatures, all per-block CRCs, and full-file checksum using a trusted parser. Independently hash preserved source files.
- Verify complete image scope. Do not mix a single calibration fragment, different SID201/SID204 variant, donor BIN, or later software level.
- Validate on a spare matching ECU/bench setup first with recovery plan and qualified programming equipment. Maintain stable power and follow OEM procedure. Do not experiment on the installed PCM.
- Preserve original binary and metadata; document provenance, hash, software compatibility and rollback/recovery.

## Open questions

- Does official applicability metadata map `NNV505100` to this VIN and hardware, and is `NNV505210` a supersession or unrelated executable?
- Does the VBF payload combine strategy and calibration, or does SDD require separate SBL/CAL VBFs? Header says only `EXE`; no PCM job manifest was recovered.
- Can the VBF `file_checksum` be independently recomputed with the exact vendor checksum convention, including all block framing/checksum bytes?
- What are the vehicle's F113/hardware/engine build identifiers, and does the ECU identify as SID201 or SID204 independently of model-year inference?
- Does current TOPIx programming subscription still support this pre-2010 PCM and expose this historic file level?

All findings are static/offline except previously recorded vehicle F188 observation. No SDD run, ECU access, write, purchase, or external file download occurred during this task.
