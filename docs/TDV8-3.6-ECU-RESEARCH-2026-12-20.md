# 3.6 TDV8 ECU and Discovery 3 swap research

**Research date:** 2026-12-20  
**Scope:** Read-only desk research and offline SDD artifact inspection. No vehicle, ECU, dongle, diagnostic session, or network write was used.

## Executive summary

- **ECU identity — high confidence:** The 3.6 TDV8 is associated with Siemens/Continental **SID206**. Tuning catalogues identify L322 software `AH42-12K532-SXH`; SDD also contains a 135,168-byte `NNS508020.vbf`, but its exact vehicle/engine applicability is not proven from the filename alone.
- **Twin MAF — likely explanation:** The engine has two separate intake paths/banks and twin turbochargers. One MAF per intake path lets the ECU measure total fresh-air flow on each side for fuel, boost and EGR control. No primary JLR source found in this pass that confirms whether the PCM also uses a dedicated bank-balance diagnostic; do not assume the sensors are merely redundant cross-checks.
- **Swap verdict — high confidence:** This is not an ECU-only reflash. A 3.6 TDV8 installation needs the matched engine controls, sensors, engine loom, fuel/air/exhaust hardware, compatible transmission and its control strategy, vehicle security pairing, configuration, CAN integration and legal approval. L322-to-L319 integration is a major custom conversion.
- **Local SDD evidence:** The VMDK file listing contains `NNS508020.vbf` (logical size 131,864 bytes; allocated 135,168), L322 diesel PCM CCF files and L322 model-year diagnostic packages. It does **not** establish that `NNS508020` is the 3.6 engine calibration or identify its internal ECU family. It is not evidence of a complete flash image.
- **Decision:** For a 2007 L319 already built around the 2.7 TDV6/SID201-or-SID204 platform, treat 3.6 TDV8 as a donor-platform conversion, not a sensible “fit engine, reflash ECU” repair path. Prefer the native L319 2.7 drivetrain or a factory-supported L319 engine/platform combination.

## Evidence labels and confidence

- **Proven:** Directly present in cited local artifacts or clearly stated by cited source.
- **Likely:** Supported by multiple technical clues, but primary JLR documentation or direct firmware evidence was not obtained.
- **Unknown:** Requires a matched donor ECU/image, JLR workshop wiring/diagnostic information, or specialist inspection.

## ECU identity, software and diagnostics

| Question | Finding | Confidence / limit |
|---|---|---|
| ECU family | Siemens/Continental SID206 is listed for the L322 3.6 TDV8 by ECU calibration vendors. | **High for family association**, not a universal fitment across every year/market. [SID206 tune listing](https://remapfilewarehouse.com/land-rover/range-rover/siemens-sid206-ah42-12k532-sxh/stage-1), accessed 2026-12-20. |
| Example software ID | `AH42-12K532-SXH` appears in the SID206 listing. ECU Connections search result identifies an L322 3.6 TDV8 thread for `NNW508040`; this is a community lead, not a verified stock-file match. | **Proven listing / unverified vehicle applicability.** [ECU Connections thread](https://www.ecuconnections.com/forum/viewtopic.php?t=10853). |
| Local SDD image | `Program Files\JLR\IDS\Flash\Vbf\NNS508020.vbf`, VMDK listing line 254373, logical size 131,864 bytes (allocated 135,168). | **Proven file name and size only.** Extracted copy expected at `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files\Program Files\JLR\IDS\Flash\Vbf\NNS508020.vbf`; not parsed in this pass. Filename alone does not establish SID206, 3.6, or calibration contents. |
| SDD L322 context | SDD listing includes `L322_MY07_00.xml`, `LR_PCM_DDE4_L322.xml`, `L322_200700_PCM_DIESEL_V8_CCF.vbf`, `L322_201000_PCM_DIESEL_CCF.vbf`, and `L322_201000_PCM_DIESEL_CCF_4_4.vbf`. | **Proven names exist** in local SDD listing; CCF files are configuration payloads, not engine strategy images. |
| Processor / memory layout | Not established for SID206 in this research. Do not transfer the L319 SID201/SID204 MPC555/PowerPC result to SID206. | **Unknown.** Needs a verified SID206 full read or firmware disassembly. |
| Protocol / CAN IDs | No verified 3.6-specific UDS addressing, service profile, or CAN identifiers found. The L319 SID201 evidence (`18DA10F1` request / `18DAF110` response) is specific to that PCM and must not be projected onto SID206. | **Unknown.** |
| OBD / CCF | SDD contains L322-specific PCM/vehicle configuration assets and diagnostic descriptions. CCF describes vehicle configuration and module identity; it is separate from calibration maps and cannot turn a SID201 strategy into SID206 engine control. | **High for separation; specific 3.6 CCF behavior unverified.** Local comparison: `SDD-CONFIGURABLE-VALUES-2026-12-19.md`. |

### Local artifact search result

The local inventory is `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_vmdk_list.txt`. Relevant entries:

- `Program Files\JLR\IDS\Flash\Vbf\NNS508020.vbf` — 131,864 logical bytes; 135,168 allocated.
- `Program Files\JLR\IDS\Flash\Vbf\L322_200700_PCM_DIESEL_V8_CCF.vbf` — 1,166 logical bytes; CCF, not ECU firmware.
- `Program Files\JLR\IDS\Flash\Vbf\L322_201000_PCM_DIESEL_CCF.vbf` — 1,720 logical bytes; CCF.
- `Program Files\JLR\IDS\Flash\Vbf\L322_201000_PCM_DIESEL_CCF_4_4.vbf` — 1,937 logical bytes; CCF.
- L322 diagnostic packages include `Program Files\JLR\IDS\SDD\data\en\odyssey-deliverable\L322_MY07_00.xml` and `...\gradex\Common\PCM\recommendations\LR_PCM_DDE4_L322.xml`.

The local search did not identify an unambiguous 3.6 engine strategy VBF by descriptive filename. `NNS508020.vbf` requires header inspection and cross-reference against SDD software-management XML before assigning it to a specific powertrain/ECU. Do not count the CCF VBFs above as a flash image.

## Engine sensors and actuators

| System | Finding | Confidence / limit |
|---|---|---|
| Air measurement | Twin MAF sensors are reported for the 3.6 TDV8; the V-engine's two bank intake paths make one meter per side a plausible design. Each signal can contribute to air-mass/load estimation and EGR/boost control. | **Likely.** No accessible primary JLR schematic or calibration descriptor was obtained to prove exact control logic, sensor placement, or bank comparison strategy. |
| Turbochargers | The 3.6 TDV8 uses two turbochargers; descriptions commonly characterize the system as sequential/two-stage turbocharging. Turbo actuator type/control details require exact model-year workshop data. | **Likely**, confirm against the donor-year workshop manual before wiring or calibrating. |
| MAP / boost | A turbo diesel strategy must measure manifold/charge pressure and air temperature for load and boost control; exact number, range, connector and DID assignment were not verified. | **Unknown for exact hardware.** |
| Fuel injection | Common-rail diesel control with high-pressure pump, rail-pressure regulation and electronically controlled injectors is expected. Exact pump variant and whether injectors are piezo or solenoid were not established from primary evidence here. | **Unknown for component type.** Do not order parts from this report. |
| EGR / DPF / throttle | Emissions equipment varies with market/year. EGR, intake throttling and particulate-filter strategy must match donor calibration and vehicle certification. | **Unknown by VIN/market.** Retain matched donor hardware and verify emissions configuration. |
| Glow control | Glow plugs/controller are engine-specific and ECU-managed; exact system and diagnostic wiring not checked. | **Likely; details unknown.** |

The twin MAF explanation is deliberately conservative: two sensors are consistent with separate bank/intake measurement, but public search results did not yield JLR documentation that proves the PCM compares the two values or uses them for bank-specific fueling. A live calibration read or wiring diagram would discriminate this.

## What an ECU reflash does—and does not do

- A valid strategy/calibration can change code and calibration data supported by that ECU family: torque, injection, boost, smoke/air limits, EGR and diagnostic thresholds, subject to the file and tool.
- A flash does **not** change the physical ECU hardware, connector pinout, driver circuits, sensor type, injector count, turbo plumbing, transmission ratios, CAN wiring, immobilizer architecture, or the receiving vehicle's CCF.
- A calibration edit does not automatically pair keys/immobilizer modules or configure a donor PCM to the L319 vehicle.
- VIN, immobilizer/security data, configuration, bootloader and calibration may occupy separate areas and use separate authorized procedures. Exact SID206 memory layout and tool-specific write scope were not confirmed.
- Checksum correction is not equivalent to correct application. A technically valid checksum cannot make an incompatible strategy safe or compatible.
- SDD VBF programming is application-controlled and validates software applicability; custom tuning tools and JLR programming workflows are different paths. Do not assume a tuner file can be installed through SDD or that an SDD CCF file is a calibration.

### Tuning and programming tool evidence

Public tune listings name SID206 and an example software ID, but this research did not obtain an authoritative PCMflash module matrix proving a specific module number, protocol, or read/write mode for every 3.6 TDV8 SID206 variant. ECU Connections mentions PCMflash among tools used by a contributor, but does not prove support for a particular SID206 ECU or safe full read/write.

**Practical conclusion:** Require a vendor to confirm exact ECU label/hardware number, software ID, and supported mode (OBD/bench/boot) in writing. Preserve a verified full original read and recovery path before any programming. Do not infer support from “SID206” alone. No write activity was attempted.

## Swap feasibility: L322 donor into L319

### Major integration work

1. **Mechanical package:** Engine mounts, sump/steering clearance, cooling, charge-air pipes, exhaust, driveshafts and front-axle clearance need design and fabrication. The 3.6 was factory-installed in L322 and Range Rover Sport, not the Discovery 3 L319. A forum build documents a D3 TDV8 project as custom work, not a plug-in conversion: [LR4x4 D3 TDV8 build](https://lr4x4.com/topic/118462-d3-tdv8-build/).
2. **Matched controls:** Use the engine's correct SID206 ECU, sensors, actuators and engine loom. The L319 SID201/SID204 PCM software cannot simply be reflashed with SID206 software; ECU family and hardware differ.
3. **Security:** PCM authorization depends on vehicle security architecture and module pairing. Expect to resolve PCM-to-immobilizer/key/KVM/CJB relationships with donor-specific service procedures. The precise 3.6/L319 pairing method was not established. A donor ECU without matching security state can crank/no-start or log security faults.
4. **Transmission:** 3.6 L322 variants use a different transmission/control combination from the L319 2.7 installation. Engine torque requests, torque reduction during shifts, gear/shaft signals, TCM software and CAN messaging must agree. A forum discussion notes that TD6 and TDV8 transmissions differ in gear count; it is anecdotal but illustrates that transmission cannot be treated as a passive bolt-on: [LandyZone gearbox swap](https://www.landyzone.co.uk/land-rover/gearbox-swap-to-v8td-box.206119/).
5. **Network and configuration:** L319 CCF, PCM, TCM, instrument cluster, ABS/terrain systems, gateway/body modules and diagnostic topology are platform-specific. Expect missing-message, configuration and plausibility DTCs if a donor powertrain broadcasts unsupported signals or expects different modules.
6. **Fuel and emissions:** Match low-pressure supply, return, filtration, high-pressure equipment and engine-specific aftertreatment. Preserve the required emissions hardware and calibrations.
7. **Australian approval:** An engine substitution can trigger state/territory engineering approval and emissions requirements. Confirm with a licensed vehicle certifier and the relevant state authority before purchase or fabrication. National VSB 14 is the baseline code of practice, but state rules and vehicle particulars govern approval: [Australian Government VSB 14](https://www.infrastructure.gov.au/infrastructure-transport-vehicles/vehicles/vehicle-design-regulation/vehicle-standards/bulletins).

### Can the L322 ECU be reflashed for the L319?

**Not realistically as a simple reflash.** Keeping the L319 body network and transmission while installing SID206 would require either extensive integration engineering or a custom standalone/bridge strategy. Reflashing SID206 maps can adapt engine behavior, but cannot by itself provide L319 module compatibility, immobilizer pairing, TCM coordination, CCF semantics, or legal certification.

The closest lower-risk path would be a complete donor system, not an engine-only purchase: engine and ancillaries, ECU, engine loom, matching transmission/TCM, security-related modules/keys as applicable, emissions hardware, and enough donor documentation to build a complete pin/CAN interface. Even then, the L319-specific vehicle integration remains custom.

## Relevance to the owner's 2007 Discovery 3

The 2007 vehicle's known baseline is Siemens/Continental SID201/SID204, software `NNV505100`, UDS pair `18DA10F1` / `18DAF110`, with static image evidence for ETAS ERCOSEK and MPC555. These details come from the existing reverse-engineering record, not from the 3.6 ECU:

- `C:\Users\jcian\.config\opencode\skills\discovery3-pcm-reverse\SKILL.md`
- `C:\Users\jcian\OneDrive\Desktop\IT\docs\operations\vehicles\discovery-3\PCM-FLASH-REIMPLEMENTATION-PLAN-2026-12-20.md`
- `C:\Users\jcian\OneDrive\Desktop\IT\docs\operations\vehicles\discovery-3\PCM-CALIBRATION-IMAGE-SEARCH-2026-12-20.md`

The owner's P0087/P2290 problem concerns rail-pressure control in the existing 2.7 system. A 3.6 swap would replace the whole control architecture and introduce substantial packaging, driveline, security, diagnostics and compliance work; it is not a targeted remedy for the current fault.

No reliable L319 gearbox torque rating was found in this research. Do not state that the factory transmission can accept 3.6 TDV8 torque without a primary ZF/JLR specification or specialist engineering assessment.

## Open questions and next evidence that would settle them

1. Parse local `NNS508020.vbf` header and search L322 software-management XML for software number, ECU type, engine qualifier and campaign applicability.
2. Find a verified 3.6 TDV8 SID206 service manual/wiring diagram for exact MAF placement, sensor/actuator part numbers, injectors, HPFP, turbo control and emissions equipment by model year/market.
3. Obtain a confirmed SID206 donor read or vendor support confirmation for exact ECU hardware/software, processor, memory layout, diagnostic addressing and read/write modes.
4. Locate L322 3.6 security/immobilizer and TCM pairing procedures; compare with L319 module topology.
5. Find an Australian-approved L319 3.6 TDV8 conversion record or obtain written guidance from a state vehicle certifier before considering the swap.
6. Verify the candidate transmission's torque rating from ZF/JLR technical data; no numeric rating is asserted here.

## Sources

- Remap File Warehouse, “Siemens SID206 | Land Rover Range Rover | 3.6 TDV8 | SW AH42-12K532-SXH,” accessed 2026-12-20: https://remapfilewarehouse.com/land-rover/range-rover/siemens-sid206-ah42-12k532-sxh/stage-1
- ECU Connections forum, “Range rover 3.6 tdv8 nnw508040,” accessed 2026-12-20: https://www.ecuconnections.com/forum/viewtopic.php?t=10853
- LR4x4 forum, “D3 TDV8 Build,” accessed 2026-12-20: https://lr4x4.com/topic/118462-d3-tdv8-build/
- LandyZone forum, “gearbox swap to v8td box,” accessed 2026-12-20: https://www.landyzone.co.uk/land-rover/gearbox-swap-to-v8td-box.206119/
- Australian Government, Vehicle Standards Bulletin 14, accessed 2026-12-20: https://www.infrastructure.gov.au/infrastructure-transport-vehicles/vehicles/vehicle-design-regulation/vehicle-standards/bulletins
- Local SDD VMDK listing: `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_vmdk_list.txt` (entries cited above).
- Local 2.7 ECU findings: `C:\Users\jcian\.config\opencode\skills\discovery3-pcm-reverse\SKILL.md`.

