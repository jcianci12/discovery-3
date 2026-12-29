# PCMFlash Module 43 and SID201/SID204: public-method research

**Research date:** 2026-12-28  
**Scope:** Public online sources and official PCMFlash installer only. No vehicle, CAN, PCM, purchase, account, or vendor-support access. No private trace was available.

## Executive finding

Public vendor/distributor catalogs list PCMFlash Module 43 for Discovery 3 2.7 TDV6 SID201/SID204 as **RD/WR/CK** (read/write/checksum), not virtual read. The strongest interpretation is that PCMFlash performs a real ECU read for this entry. This is catalog evidence, not a captured trace or proof of exact data coverage.

No public source located in this search exposes Module 43's SID201/SID204 CAN frames, UDS sequence, seed/key implementation, routine IDs, RAM kernel, SBL transfer, or erase/program choreography. The official PCMFlash download is a signed installer, but it does not provide a public, standalone Module 43 protocol definition. Strings tested in the installer did not include `SID201`, `SID204`, `NNV505100`, or `module 43`. That does not prove the installed program lacks encrypted or downloaded module data.

The PCM's observed application interface is not enough to explain a complete flash read: its dispatch table lacks 0x34/0x35/0x36/0x37 and the tested 0x35 request returned NRC 0x11. A plausible explanation is an alternate programming session/SBL or a downloaded RAM helper, but public evidence does not establish which. A regular UDS `0x23` read may still work only within the known allowlist; it cannot be assumed to provide the full VBF image.

## 1. What public material says about Module 43

| Finding | Evidence and interpretation | Confidence |
|---|---|---|
| PCMFlash Module 43 covers Discovery 3 2.7L TDV6 SID201/SID204. | PCMFlash distributor catalog and Scanmatik module list both identify the ECU family. | High for supported listing |
| Listed functions are RD/WR/CK. | Scanmatik's legend defines RD as reading and VR as virtual reading; Module 43 is marked RD, not VR. ECUTools' Module 43 product page says reading, writing, checksum correction. | High for published function label; medium for actual implementation |
| Module 43 is not publicly advertised as virtual-read-only for this ECU. | It is marked RD. The same catalog separately uses VR for virtual-read functions on other entries. The PCMFlash 1.3.8 announcement explicitly calls out virtual read for Modules 35/46, while Module 43 is not in that VR list. | Medium-high; absence from a feature list is not direct proof |
| Connection mode is not established by the Module 43 catalog entry. | The official downloads index publishes connection diagrams for many modules, but not Module 43. Third-party product listings mention J2534 adapters, not a confirmed exact SID201 connection or pinout. | High that public official page omits it; low on actual method |
| No public byte-level sequence was found. | Searches for Module 43/SID201/SID204 sequences surfaced compatibility listings and generic help, not a trace, routine list, or key algorithm. | Medium; search coverage is incomplete |

**Likely inference:** Since an independent AutoTuner compatibility entry explicitly marks SID201 and SID204 as OBD read/write, a full physical read over the vehicle diagnostic path is technically plausible for this ECU family. That does **not** prove PCMFlash Module 43 uses the same mechanism or that PCMFlash's RD means full raw internal flash rather than the tool's supported memory regions.

## 2. Full read versus virtual read

**Best supported conclusion:** Module 43 likely performs a real read rather than fetching a server-matched stock file. The listing uses RD, while the same vendor ecosystem distinguishes VR as a separate operation. Module 43 is described as RD/WR/CK across catalogs.

**Limits:** No Module 43 screen capture, offline test, network trace, or source implementation was available. A vendor could label an operation RD while internally using server data, though that would be atypical given the explicit VR distinction. Treat “full flash” as unverified: an RD result could be a selected calibration/application region or a reconstructed image assembled from ECU reads.

## 3. Official downloadable software and inspection

- Official PCMFlash downloads page: <https://pcmflash.ru/downloads/english.html>
- Official installer link on that page: <https://pcmflash.ru/pcmflash.zip>
- Official manual URL requested: <https://pcmflash.ru/legal/manual.pdf> — fetch did not return a readable PDF in this research run; no Module 43 instructions were recovered.
- Official downloads page exposes the application installer, driver links, and many module connection-diagram PDFs. Its public diagram list did **not** include Module 43.

The official ZIP was downloaded to a temporary folder and contained `pcmflash-1.5.0.exe` only. Windows reported a valid Authenticode signature with signer `IP Vdovikin Oleg Igorevich`. A simple ASCII-string check found none of `SID201`, `SID204`, `NNV505100`, `module 43`, or `module43`. This was only a shallow string check; it did not unpack the installer, execute it, or inspect encrypted/network-delivered resources.

No official free demo/trial that exposes Module 43 was found. The official page describes an installer, not an unlocked protocol demo. Public distributor pages say PCMFlash needs the original dongle and activated modules. Therefore, an installable application should not be treated as equivalent to a free Module 43 test. Do not use cracked or modified packages.

## 4. Bench/boot/BSL and likely mechanism

Sources distinguish ordinary OBD access from direct connector/bootloader methods for other tools and ECU families, but no source found a Module 43-specific SID201/SID204 bench/boot pinout or says it requires opening the ECU. The published AutoTuner entry labels SID201/SID204 method OBD. A Facebook result mentions a SID204 bench pinout for Flex, but it is not PCMFlash documentation and was not independently validated.

The MPC563 has hardware debug facilities, but that does not establish that Module 43 uses BDM/Nexus/JTAG. NXP documentation describes Nexus/JTAG flash programming as a debug-port path requiring suitable access; it is a separate candidate mechanism, not evidence for PCMFlash's OBD procedure.

**Mechanism hypotheses, ranked:**

1. **An OBD/29-bit CAN service flow that enters a privileged programming state or downloads a helper.** Plausible because other commercial tools report OBD read/write, and the observed normal application service table does not expose standard upload/download services.
2. **A bootloader/SBL path staged by an existing Ford/JLR routine, then memory read through a custom protocol.** Plausible given the supplied SDD VBF pairing (NNV505100 with NNB500480 SBL), but no public evidence ties that SBL to PCMFlash Module 43.
3. **Vendor server virtual read.** Less likely: published Module 43 list says RD rather than VR. Still not conclusively excluded without trace/network observation.
4. **Direct MCU debug/BDM via bench.** Possible as a generic MPC563 route but less supported for this advertised Module 43 entry than OBD.

## 5. Security access facts

No reliable public SID201/SID204 seed/key algorithm, key constant, or Module 43 security level sequence was located. Generic UDS references only explain the standard odd/even seed-key exchange and do not provide this ECU's secret.

Supplied project evidence (not independently re-verified in this online-only task):

- 0x27 levels 0x01/0x02 use a 3-byte transform initialized with `0xC541A9`, matching the observed SDD `ModuleSecurityAccess.dll` behavior.
- 0x61/0x62 uses a 4-byte compare at address `0x6934`.
- The application exposes no standard programming 0x34/0x35/0x36/0x37 services in its dispatch table.

Do not generalize the 0x01/0x02 transform to other levels. In particular, no evidence here identifies keys for 0x05/0x11/0x13, nor proves those levels are used by Module 43. A commercial tool may use a different session, a downloaded SBL, a proprietary challenge, or an ECU-specific key table.

## 6. Reimplementation feasibility and next steps

### What the existing Python ISO-TP tool can reasonably test

1. Preserve the currently proven 29-bit addressing and ISO-TP transport: request `0x18DA10F1`, response `0x18DAF110`, 500 kbps.
2. Continue read-only identification and capture of known-safe application requests.
3. After the already understood application security unlock, test only the known `0x23 0x44 <BE32 address> <BE32 size>` memory-read path and its documented allowlist. Treat it as a constrained diagnostic read, not a promise of full-image extraction.
4. Compare all returned chunks against the known sparse VBF load blocks and expected sizes. Preserve exact addresses and holes; do not synthesize missing regions.
5. Record an authorized Module 43 read on the same ECU if access to a licensed tool becomes available. Capture raw CAN frames plus timestamps and adapter settings. A trace is the only straightforward way to separate normal UDS, proprietary transport, RAM helper, and server activity.

### What it cannot safely assume

- Do not send guessed 0x34/0x36, routine IDs, erase commands, SBL bytes, or security keys. The application rejected 0x35, and guessing programming operations could lock or damage the ECU.
- Do not infer that the supplied SBL filename is the exact payload, address, or transfer format Module 43 uses.
- Do not treat a successful `0x23` response inside the allowlist as proof of full flash coverage.

### Practical likelihood without buying PCMFlash

- **Read accessible application memory via existing 0x23:** moderate-to-high if the known security unlock remains valid and coverage includes useful regions; already partially supported by supplied observations.
- **Recover a complete original VBF-equivalent solely over OBD with current known services:** low-to-moderate. The allowed ranges leave apparent gaps and current application dispatch does not offer standard upload.
- **Recreate the commercial full read without any Module 43 trace, source, or authorized reference capture:** low. Major unknowns are programming-session transition, helper/SBL transfer, memory map, authentication, and response framing.
- **Use official free installer to discover Module 43 protocol:** low. Installer is available, but there is no public evidence the module executes without its original dongle/activation, and the downloaded package did not expose obvious protocol strings.

**Recommended decision:** Do not start by guessing boot/programming services. First maximize safe 0x23 reads over only the documented ranges and map resulting bytes against authorized VBF references. If full image remains out of reach, acquire a lawful trace from a licensed Module 43 session or obtain a vendor/distributor statement that explicitly confirms OBD mode, full-read coverage, and whether Module 43 uses an SBL/RAM helper or server service. Without that evidence, a complete reimplementation is a reverse-engineering project, not a short ISO-TP extension.

## Sources

1. PCMFlash official downloads and published connection diagrams: <https://pcmflash.ru/downloads/english.html>
2. PCMFlash official installer linked from downloads page: <https://pcmflash.ru/pcmflash.zip>
3. PCMFlash manual URL (not readable through the research fetch): <https://pcmflash.ru/legal/manual.pdf>
4. ECUTools Module 43 product listing, including SID201/SID204 and read/write/checksum: <https://ecutools.eu/chip-tuning/pcmflash/module-43/>
5. Scanmatik PCMFlash module list; legend distinguishes RD from VR and lists Module 43: <https://scanmatik.pro/pages/pcm>
6. ECUTools PCMFlash 1.3.8 announcement; explicitly identifies virtual-reading additions for Modules 35/46: <https://ecutools.eu/publications/pcmflash-138-update-23092024/>
7. AutoTuner SID201 compatibility page; identifies MPC563 and OBD read/write: <https://www.autotuner.com/pages/ecu/siemens-sid201-mpc563>
8. AutoTuner SID204 compatibility page, search result identifies MPC563 and OBD: <https://www.autotuner.com/pages/ecu/siemens-sid204-mpc563>
9. NXP MPC561/MPC563 reference manual: <https://www.nxp.com/docs/en/data-sheet/MPC561RM.pdf>
10. NXP application note on MPC56xx flash programming over Nexus/JTAG: <https://www.nxp.com/docs/en/application-note/AN4365.pdf>
11. Public SID204 bench pinout document found via search, vendor-tool specific and not PCMFlash: <https://ecu.design/files/ecu_pinout/siemens_sid204.pdf>
12. MHH Auto discussion asking about SID204 bench read; question thread, not proof of a working method: <https://mhhauto.com/Thread-Land-Rover-SID204-bench-read>

## Evidence boundary

“Vendor claim” means product compatibility/function listing or vendor/distributor documentation. “Verified trace” means a captured request/response sequence from a real authorized session. This report contains **no Module 43 verified trace**. The supplied local-project findings are labeled as supplied evidence and were not re-run here.
