# SDD configurable values and storage (2026-12-19)

## Scope and result

Static/offline review of SDD 130 artifacts for L319. No SDD execution, vehicle contact, UDS writes, or original-evidence edits. CCF XML was extracted from the VMDK and decrypted to adjacent `.decrypted` copies.

**Answer:** yes, SDD data reveals configurable CCF fields, destination modules, and diagnostic identifiers. It does not show that engine protection thresholds are editable from the normal configuration workflow. The PCM CCF block is a configuration payload; it is not evidence that SDD exposes arbitrary calibration-map editing.

## Evidence reviewed

- `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files\Program Files\JLR\IDS\Xml\CCF_DATA_L319.exml.decrypted` (L319/MY05 CCF definition).
- `...\Xml\CCF_DATA_L319_201000.exml.decrypted` and `...\CCF_DATA_L319_201200.exml.decrypted` (later model years, cross-check only).
- `...\SDD\data\en\odyssey-deliverable\L319_MY05_00.xml` (procedure catalogue).
- `...\SDD\data\gradex\L319_MY05_00\servfuncs_rules\recommendations\Serv_Functions.xml`.
- Extracted CCF runtime components: `Runtime\CCFData.dll`, `CCFViews.dll`, `CCF_Upload.dll`, `Config.dll`, `ConfigInterface.dll`, `SessionCcf.dll`.
- Prior static analyses: `SDD-EXPOSED-CAPABILITIES-2026-12-18.md`, `SDD-ARC-ECU-CALIBRATION-ANALYSIS-2026-12-19.md`, `SDD-SECURITY-ANALYSIS-2026-12-19.md`, `SDD-RUNTIME-AND-FLASH-RECOVERY-2026-12-19.md`.

## Findings

| Value / capability | Where stored or addressed | SDD evidence and limits | Confidence |
|---|---|---|---|
| Common CCF block | L319 MY05 definition declares service read `0x22`, write `0x2E`; parameter `0xF106`. In MY05, IPC high/low cluster segments, BCM segment and PCM segment have separate mappings. | `CCF_DATA_L319.exml.decrypted`, block 1. BCM uses `L319_BCM_CCF.vbf` at `0x00007D00–0x00007DC3`; PCM diesel uses `L319_PCM_DIESEL_CCF.vbf`, `0x00150000–0x001500C3`; IPC mappings depend on cluster. `sync` is IPC_SYSTEM_A; source list includes IPC, BCM, PCM, AS_BUILT, OTHER. The exact on-vehicle upload/download sequencing and persistent primary copy are not established from the schema alone. | High for schema; moderate for actual write behavior |
| Fuel type | CCF byte/group 25, enum values `0x01 PETROL`, `0x02 DIESEL`, plus undefined/LPG/error. | XML marks display true, edit false, base scope: descriptive/as-built variant, not proof of user-editable field. | High |
| Engine family / aspiration | Group 26. Family includes `0x10 LIONV6` with qualifier `V6DIESEL`; aspiration values include NA/TURBO/SC. | MY05 schema maps diesel PCM CCF VBF to engine qualifier `V6DIESEL`. Group 26 fields are marked hidden/non-editable base configuration. | High |
| Wheelbase / final drive | Groups 27–30, binary MSB/LSB fields. | Encoded CCF fields; XML does not establish a user-facing edit procedure. | High |
| Drivetrain and equipment | Group 33: 2WD/4WD, center/rear differential lock, cruise control. Other groups encode towing, tyre rolling radius, options and cluster/display equipment. | Many fields marked base and non-editable; some personalisation fields have `edit=true` (e.g. tow ball and North American trailer lighting in later MY10 definition). Do not assume later-year editability applies to MY05 vehicle. | High |
| Maximum vehicle speed CCF field | Group 169 `PARAM_CCF_MAXIMUM_VEHICLE_SPEED`; options include default speed-limit choices. | This is a CCF field in MY10 schema. It is not proof of a PCM engine-speed/torque limiter calibration, nor that MY05 SDD lets the operator edit it. | High for field existence; low for applicability/editability |
| PCM “Configure existing module” | Procedure UID `51450`, title `Configure existing module - Powertrain control module`, listed in L319 MY05 `odyssey-deliverable`. | Existence proves SDD catalogues a PCM configuration procedure, not that it downloads firmware. CCF schema separately describes PCM-specific CCF VBF segments. Likely module configuration/CCF restoration or update flow; exact procedure body and UI write sequence remain unverified. | High for procedure existence; medium/low for semantics |
| PCM CCF payload | MY05 PCM diesel uses parameter ID `0xF106`, address range `0x00150000–0x001500C3`, VBF `L319_PCM_DIESEL_CCF.vbf`, merge false. | The CCF XML defines where a CCF segment is associated with PCM. It is distinct from PCM live DIDs and calibration maps. Actual VBF availability was not established. | High for declared mapping |
| PCM variant/config data | Prior plugin analysis: PCM DID `0x2B40` read; `0xD119` status write; `0xF188` software ID. Vehicle address pair given by user/evidence: request `18DA10F1`, response `18DAF110`. | `SA_ArcEcuCalibration_01.dll` evidence reads `F188` and `2B40`, writes `D119`. Meaning and byte layout of `2B40` not decoded. `D119` is a plugin status/control item, not demonstrated as general configuration storage. `F188` returned `NNV505100` on the vehicle, identifying software/calibration string. | High for observed plugin calls; unknown for 2B40 semantics |
| PCM software/calibration | SDD flash/VBF path, separate from CCF. | Prior analysis identifies Strategy / Secondary Bootloader / Calibration VBF categories and SDD flash plumbing, but does not prove a MY05 diesel PCM flash package is present or map-editable. Reprogramming installs authored/approved software; it is not a normal parameter editor. | High distinction; package availability unknown |
| PCM service functions | Diagnostic plugin layer includes reads, routines, IO controls and status writes; engine routines include `0x4004`, `0x3010`, `0x3018` in Arc context. | These are service/calibration actions, not freely editable engine settings. Do not execute without controlled authorized bench context. | High from prior static analysis |

## Can SDD alter engine running or protection settings?

No evidence found that the ordinary SDD L319 configuration flow exposes P0087/P2290 thresholds, fuel-temperature derate threshold, idle target, EGR/DPF calibration, or arbitrary requested/actual rail-pressure limits as editable values. The artifacts instead show:

- CCF data: vehicle equipment/configuration fields and module-specific CCF segment mappings.
- PCM “Configure existing module” catalog entry: procedure exists, but its exact implementation is not proven by the listing.
- PCM plugin: reads software/variant identifiers (`F188`, `2B40`) and writes status (`D119`); no general engine-parameter write list demonstrated.
- VBF programming: software/calibration update path is distinct from CCF personalization. No evidence in reviewed files that this gives SDD operators map-level editing.

Injector coding was not found in the inspected procedure strings. Its absence here is not proof the complete SDD installation has no such service function. Similarly, absence of a threshold label in these files cannot rule out a calibration update that changes behavior.

## Storage model and limits

1. **CCF definition on SDD host:** `Xml\CCF_DATA_L319*.exml` defines block, parameter IDs, byte fields, qualifiers and module/VBF address mappings.
2. **CCF in vehicle:** MY05 schema identifies IPC, BCM and PCM segment locations and declares `0x22`/`0x2E` for block reads/writes. XML includes merge flags and source/sync module choices. It does not alone prove which module is authoritative in every vehicle state or the precise SDD transaction order.
3. **PCM variant data:** DID `0x2B40` is read by the Arc ECU calibration plugin; no byte semantics/storage model recovered. `F188` identifies software data. Do not infer `2B40` is the CCF block.
4. **PCM maps and protections:** likely reside in software/calibration image, not ordinary CCF fields. This is an inference supported by the separate VBF Strategy/Calibration categories, not a recovered map definition.
5. **CCF runtime:** the named DLLs are present and indicate a dedicated CCF subsystem. Presence/names do not prove each internal method or write route; no full Ghidra function trace of these CCF DLLs was completed in this pass.

## Next discriminating offline work

- Decompile `CCF_Upload.dll`, `CCFData.dll`, `SessionCcf.dll`, and `ConfigInterface.dll` to trace the source/sync selections and exact block transfer calls. Record function names/addresses and verify read/write service flow.
- Inspect procedure UID `51450` and referenced module configuration assets, not only the Odyssey index, to determine whether the PCM action writes CCF, VBF software, or both.
- Compare MY05 definition with vehicle-specific CCF only if a read-only authorized capture becomes available; static schema is not a vehicle's actual encoded CCF.
- Keep `22 2B40` / `22 D119` as read-only diagnostic questions for a separately authorized session; no request was sent in this investigation. Decode the full CCF field list programmatically before asserting the complete option inventory.

Static evidence only. No vehicle or ECU writes were performed.
