# SA_ArcEcuCalibration_01.dll static analysis

Date: 2026-12-19  
Target: `discovery 3/sdd reverse engineering/extracted/SA_ArcEcuCalibration_01.dll`  
SHA-256: `8e04b82bbe277e5e971c93185709da7fd83b80f54849bc84797daaf7c6994132`  
Scope: Static analysis only. No SDD binary was run and no vehicle or diagnostic interface was contacted.

## Result and limitations

The available previous Ghidra notes establish the channel/configuration setup and identify an engine-configuration selection path. They do **not** contain the `MainRoutine` decompile or enough evidence to enumerate its UDS operations, write payloads, or security sequence. A fresh REA Ghidra open confirmed target path, PE/x86 format, and requested SHA-256; subsequent procedure inventory timed out before returning results. Accordingly, this report does not promote prior leads into verified MainRoutine behavior.

## Findings

### UDS operations in MainRoutine

**Unknown / not established.** No complete MainRoutine decompile or caller trace was available in the inspected artifacts. Therefore the following requested details remain unverified:

- DID reads and order, including whether F188 and 2B40 are read by this MainRoutine.
- DID writes and payload values, including whether D119 is the only write.
- RoutineControl, IOControl, DiagnosticSessionControl, SecurityAccess, and ECUReset operations.
- Whether a security helper is called, and any `ALGDATA_GetData` index or `SECALG` selector.

Prior inventory records identify F188, 2B40, and D119 as leads for this DLL; these are not a substitute for the requested MainRoutine call-path proof.

### Configuration and matching logic

**Observed in decompile artifacts:** `FUN_1000a9a0` (VA `0x1000A9A0`) gets vehicle model, model-year breakpoint, type, and subtype from `CContextVehicle`; obtains schema path; creates `CConfigCheck`; retrieves config item `CM_ENGINE_TYPE` using log label “Request Engine Type”; stores that result as a member. Artifact: `arc_vehicle_variant_function.txt`.

**Observed in decompile artifacts:** `FUN_1000b870` (VA `0x1000B870`) logs engine variant and engine size, adjusts L322/MY05 to MY04, calls `FUN_100106c0` with vehicle/config fields and storage for properties, then logs properties 6001 and 6004–6030. It obtains the diagnostic address, baud rate and identifier size from XML and creates an ISO14229 channel. Artifact: `arc_pcm_config_function.txt`.

**Unknown:** The exact XML qualifier predicates, which individual properties 6001–6030 are tested, the byte layout/meaning of DID 2B40, F188 parsing, and how those values gate the MainRoutine. The artifacts above establish property retrieval/logging, not a complete semantic interpretation of the property table. Prior Ghidra notes mention engine variant/size selection, but do not prove any ECU configuration write.

### Does plugin alter engine configuration?

**Unknown from evidence obtained in this pass.** The prior findings describe this DLL as an engine variant/size selector using generic service-layer parameter APIs, and identify D119 as a status-write lead. They do not prove whether setters only change local/UI state or issue ECU writes. Do not conclude “only D119” until MainRoutine and all callees are inspected.

### “Status written to 0” / “Status written to 2”

**Unknown.** No matching decompile/string-reference artifact for these messages was present in the inspected evidence. Their control-flow meaning and associated payload cannot be asserted here.

## Function addresses and artifacts

| Function / address | Evidence |
|---|---|
| `FUN_1000a9a0` / `0x1000A9A0` | `arc_vehicle_variant_function.txt`; vehicle context and `CM_ENGINE_TYPE` setup |
| `FUN_1000b870` / `0x1000B870` | `arc_pcm_config_function.txt`; property retrieval/logging and ISO14229 channel setup |
| `FUN_100106c0` | Called by `FUN_1000b870` to retrieve properties; body/qualifier matching not present in supplied artifact |
| MainRoutine | Address/decompile not established in available files |

Related cross-reference artifact: `arcecu_powertrain_refs.txt` includes the configuration setup and a size-match routine at `FUN_10006ad0` / `0x10006AD0`; that routine reads XML subtype `value` and compares it case-insensitively to a requested string. This is evidence of a matching helper, not proof of MainRoutine ordering or full qualifier behavior.

## Evidence and confidence labels

- **Observed:** Findings explicitly attributed above to decompile text in the named artifacts.
- **Inference:** The DLL appears to support engine configuration/variant selection; prior notes characterize it that way. This does not prove a diagnostic write.
- **Unknown:** MainRoutine UDS operation inventory, exact F188/2B40 data use, actual properties tested, D119’s exclusivity, status meanings, and security call details.

Evidence files read:

- `docs/operations/vehicles/discovery-3/SDD-EXPOSED-CAPABILITIES-2026-12-18.md`
- `discovery 3/sdd reverse engineering/GHIDRA_ENGINE_DLL_FINDINGS.md`
- `discovery 3/sdd reverse engineering/arc_pcm_config_function.txt`
- `discovery 3/sdd reverse engineering/arc_vehicle_variant_function.txt`
- `discovery 3/sdd reverse engineering/arcecu_powertrain_refs.txt`

REA evidence: the Ghidra target open reported the requested path, PE/x86 format, and matching SHA-256. Procedure-search/inventory requests timed out, so no REA function Evidence IDs are cited. Existing Ghidra project reference: `discovery 3/sdd reverse engineering/ghidra_project_powertrain/Powertrain_Review`; related artifact set also includes `ghidra_project_arcecu/SDD_ArcEcu` and `arcecu_ghidra_refs.txt`.

This is static code evidence only. It establishes no behavior on a vehicle.
