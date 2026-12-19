# JLR SDD runtime and flash recovery

**Research date:** 2026-12-19  
**Scope:** Static/local and public-web research only. No SDD executable was run; no vehicle was contacted; no files were purchased or downloaded.

## Finding

Extracted SDD has substantial *references* to software-download and flash-file workflows, but does not establish a complete runnable flash stack. `Registry.XML` explicitly configures `SWDLTest` to use `C:\Program Files\JLR\IDS\Flash\Vbf` and `C:\Program Files\JLR\IDS\Xml`. The extracted application contains `SDDConfiguration.exe`, `testman.exe`, service-action DLLs, `Registry.XML`, and some XML/EXML files; it does not contain the named SDD runtime DLLs or bulk VBF library in the extracted folder.

The local documentation records no `SWDL32.dll` in the extraction and lists it as a VCI/runtime dependency in `j2534_emulator_plan.md`. `algdata_location_check.txt` records prior targeted searches for `AlgData.dll` as negative. A later targeted filename search across the workspace, temp/opencode, and VirtualBox VMs completed without matches for the requested runtime, XML, VBF, and image names.

**Flash exposure:** configuration and binary strings indicate an SDD/IDS software-download path that expects external VBF and XML assets. The available extracted `SA_*.dll` plugins and current reference files do not, by themselves, prove an ECU flash-transfer implementation. No UDS `RequestDownload`/`TransferData` imports or implementation were identified in the searched plugin-reference artifacts. This is bounded static evidence, not proof that no flash code exists in omitted components such as `SWDL32.dll`, `VISO14229.dll`, or other SDD modules. A file path or string is not proof of a working or safe flash capability.

## Asset inventory and acquisition options

| Asset | Status / local location | Public source and price/access evidence | Next action |
|---|---|---|---|
| SDD configuration executable | Present: `C:\Users\jcian\OneDrive\Desktop\IT\discovery 3\sdd reverse engineering\extracted\SDDConfiguration.exe`. ASCII/Unicode string check found `VBF`, `F18E`, `DOWNLOAD`. | No separate package identified for this 2012-era executable. | Preserve as static evidence; inspect its string references and imports only. |
| Testman executable | Present: `...\extracted\testman.exe`. String check found `FLASH`, `DOWNLOAD`, `SWDL`, `FlashFilePath`, `TABCOMM`, `PAL2`. | No separate package identified. | Treat strings as workflow clues, not execution proof. |
| SDD registry/config snapshot | Present: `...\extracted\Registry.XML`. `SWDLTest\Settings` names `FlashFilePath`=`C:\Program Files\JLR\IDS\Flash\Vbf` and `SchemaPath`=`C:\Program Files\JLR\IDS\Xml` (lines 1484–1492). Also includes JLR HTTP endpoint strings and many `OPERATINGMODES` entries. | Public install guidance says SDD installs and calibration/VDF/SPA assets are separate components; Autologic pass-through presentation: <https://static.autologic.com/J2534/JLR/JLR_PassThru_Branded_Nov16>. | Recover matching-era XML/schema and runtime together if pursuing reproducibility. |
| `SWDL32.dll`, `SWDL.dll`, `VISO14229.dll` | Not found in extraction or targeted filename search across workspace, temp/opencode, and VirtualBox VMs. `SWDL32.dll` is named in `...\j2534_emulator_plan.md`. | Full SDD images are advertised by community sources as VMs/install packages, but their exact DLL inventories are generally not published. Jaguar Forum SDD VM thread: <https://www.jaguarforum.com/threads/jaguar-sdd-virtual-images-for-125-130-138-160-easy-install.108460>. | Best route for these runtime dependencies is a complete, same-era SDD VM/install image from a reputable source or original licensed media; verify contents before relying on it. |
| `AlgData.dll` | Not found in extraction or targeted filename search across workspace, temp/opencode, and VirtualBox VMs. `algdata_location_check.txt` documents earlier negative searches across workspace, profile, Program Files/ProgramData and says only `SecAlg.dll` was present. | No reputable targeted distribution listing found. | Include in same-era full-install/VM inventory check; do not confuse `SecAlg.dll` with `AlgData.dll`. |
| `L319.xml`, `ArcTest.xml`, `ArcTest.html` | Not found in targeted filename search across workspace, temp/opencode, and VirtualBox VMs. Extracted `L319_Service_Errant_File.xml` is a different filename and should not be represented as `L319.xml`. | Searches for `L319.xml SDD`, `ArcTest.xml JLR`, and `JLR IDS SPA tests` produced no clear reputable, direct distribution listing. SDD VM sources describe packages but do not provide a verified file-level inventory. | Prefer complete version-matched IDS/SDD XML/SPA set; verify exact files and L319 content after lawful acquisition. |
| SDD VBF calibration library | No `.vbf` files found in targeted filename search across workspace, temp/opencode, and VirtualBox VMs. | tools4car lists 25,535 VBFs for SDD 165 at **£18.89**, download after purchase: <https://tools4car.co.uk/product/jlr-calibration-files>. OBDTotal lists 25,542 files / 52 GB and displays L319-named CCF examples, but exact coverage and current price require checking product page: <https://obdtotal.com/product/jaguar-land-rover-calibration-base-for-symptom-driven-diagnostics-jlr-sdd-full-offline-programming-support-51gb-data>. MHH thread dated 2026-01-23 claims 25,536 VBFs / 51 GB, including Discovery 3/LR3, distributed via Mega/torrent; account/forum interaction may be required and this is user-posted, not verified vendor inventory: <https://mhhauto.com/Thread-CALIBRATION-FILES-FOR-JLR-SDD-169-mega-torrent>. | If objective is only calibration payloads, obtain a legitimate VBF library and verify exact required L319 filenames/metadata. It will not, by itself, supply missing runtime DLLs or schemas. |
| SDD full install image / VM | No matching image file found by targeted search for `*SDD*.iso`, `*SDD*.img`, `*JLR*.iso`, or `*JLR*.img` across workspace, temp/opencode, and VirtualBox VMs. Prior local note `algdata_location_check.txt` records missing registered VM files and absent temp VMDK path. | Jaguar Forum thread offers SDD VM/native-install links, says community files are free and cautions against paying for re-shared images; availability and contents vary: <https://www.jaguarforum.com/threads/jaguar-sdd-virtual-images-for-125-130-138-160-easy-install.108460>. Official SDD install portal is referenced in JLR pass-through material: <http://diagnosticdelivery.jlrext.com/idscentral>; entitlement/login and historical-image availability were not verified. | **Best single path for unlocking missing *runtime data***: an authenticated, version-matched full SDD VM/install set, since it may provide DLLs, schemas, XML and directory structure together. Use official/licensed media where accessible. VBF-only is narrower and cannot restore runtime. |

## Observations versus inferences

### Observed

- Extracted `Registry.XML` specifies separate flash-file and schema directories under `C:\Program Files\JLR\IDS`.
- Static string checks confirm SDDConfiguration's `VBF`, `F18E`, `DOWNLOAD` and testman's `FLASH`, `DOWNLOAD`, `SWDL`, `FlashFilePath`, `TABCOMM`, `PAL2` strings.
- The extraction directory contains `SDDConfiguration.exe`, `testman.exe`, `Registry.XML`, service-action DLLs, and other XML/EXML artifacts, but its visible file listing contains no `SWDL32.dll`, `SWDL.dll`, `AlgData.dll`, or `VISO14229.dll`.
- The completed targeted filename search returned no matches for requested DLL/XML/VBF/ISO/image names across workspace, temp/opencode, and VirtualBox VMs. This only covers those roots and filename patterns; it does not rule out differently named archives or other locations.
- Earlier local note says registered VirtualBox entries `JLR_SDD` and `JLR_SDD_130` referenced missing `.vbox` files and a prior temp VMDK location is absent. This is historical evidence, not current proof of all disk locations.
- Sellers/forum posters describe SDD VBF libraries in the roughly 25.5k-file / 51–52 GB range. tools4car advertises £18.89 and 25,535 files; exact contents remain seller claims.
- OBDTotal search result lists examples such as `L319_..._CCF.VBF`. These are configuration/as-built-looking filenames, not proof that a specific ECU firmware VBF set covers the user's target module.

### Inferred / not established

- SDD's architecture likely loads VBF payloads and XML/schema data from those configured external directories; registry paths and forum install guidance support this, but no flash run was performed.
- Recovery of a full same-era VM is more likely than a VBF-only archive to supply `SWDL32.dll`, `VISO14229.dll`, `AlgData.dll`, XML/schema resources, and related runtime configuration together. Vendor/forum package inventories do not prove every file is included.
- VBF availability implies potential programming data exposure, not an independently usable flash implementation. Runtime, ECU-specific metadata, security/authorization, compatible interface support, and operational safeguards may still be missing.
- No UDS flash-transfer imports/implementation were identified in the searched extracted plugin-reference artifacts. Because search coverage excludes unextracted binaries and missing runtime components, absence is not established globally.

## Local search scope and limitation

Checked presence of requested roots: workspace `C:\Users\jcian\OneDrive\Desktop\IT` and temp `C:\Users\jcian\AppData\Local\Temp\opencode` exist; `C:\Program Files\JLR`, `C:\Program Files (x86)\JLR`, and `C:\Windows.old` are absent; `C:\Users\jcian\VirtualBox VMs` exists. Recursive filename search across workspace, temp/opencode, and VirtualBox VMs completed with no matches for the requested names. The absent Program Files and Windows.old roots were not searched. This does not rule out differently named archives or files elsewhere. The extracted-folder listing is verified.

## Y: archive images located 2026-12-19

User recalled and Y: search confirmed these SDD images:

- `Y:\Archive\Data\Operating Systems Utilities Apps\Utilities\SDD 160 Clone.ova` (17,262,735,360 bytes)
- `Y:\Archive\Data\Operating Systems Utilities Apps\Cars\Diag Software\SDD 160 Clone.ova` (same size; likely duplicate)
- `Y:\Archive\Data\Operating Systems Utilities Apps\land rover jlr sdd\SDD130-001.ova` (9,789,631,488 bytes)
- `Y:\Archive\Data\Operating Systems Utilities Apps\Virtual Box os\WinXPJLR 130 Clone-disk001.vmdk` (9,789,618,688 bytes)
- `Y:\Archive\Data\Operating Systems Utilities Apps\land rover jlr sdd\sdd_extract\JaguarSDD 130.ovf` (11,573 bytes)

These are outside the searched local roots and are the best candidates to recover `SWDL32.dll`, `AlgData.dll`, `VISO14229.dll`, `L319.xml`, SPA tests and the VBF library. Not yet mounted or inspected.

## Recommendation

Acquire a complete, version-matched SDD VM/install image through legitimate licensed/original media where possible, then inventory it offline for the missing runtime and XML files before use. This is the strongest single acquisition path for *runtime recovery*. If the immediate goal changes to one specific ECU calibration payload, a targeted VBF set may be cheaper; validate exact L319/module part-number coverage first. Neither acquisition path establishes safe flash capability.
