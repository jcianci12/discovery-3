# Sensor trace follow-up

Scope: offline and read-only. Image `NNV505100.bin`, base `0x80000`, expected SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.

## Verified evidence

- Corrected Ghidra workflow: copied project, then processed program as `NNV505100.bin`. This produced fresh decompile and reference artifacts under `laneB\luna_sensor2_*`.
- `FUN_0045A7F8` is a runtime alternate/update path, not a simple initialization copy. It toggles phase flag RAM `0x7FC0B0` (`r13-0x3F40`), updates internal counter/state fields, computes a synthetic/intermediate sample into `0x7FA4B0` (`r13-0x5B40`) through `FUN_00407F64`/`FUN_00408364`, then runs same `0x8414A6` axis + `0x843002` conversion and stores result in `0x7FA4B2` (`r13-0x5B3E`). Evidence: `luna_sensor2_45a7f8.c` lines 14-45.
- The function may subsequently replace `0x7FA4AE` (`r13-0x5B42`) with a weighted move from current AE toward converted B2 using `FUN_00409030` and a factor from `FUN_00406454`; when flag `0x7FC0B0` is set, it instead copies `0x7FA4A8` (`r13-0x5B46`) to AE. Evidence: lines 46-55. Thus second writer can update AE in either smoothed-sample or alternate-state mode; not merely init.
- With flag `0x7FC0B0` clear, B2 is the calibration-converted sample and AE is smoothed from previous AE toward B2. With flag set, AE uses `0x7FA4A8`, while B2 still gets the converted synthetic/intermediate sample. This supports state-dependent substitution/update behavior. The flag's semantic name and purpose remain unknown.
- Ghidra `FindDataRefs` exact-address references returned only three non-function data refs to AE (`0x409748`, `0x40A27C`, `0x40A378`) and none for B0/B2/B4. This is not a complete consumer list: code addresses these RAM values via r13-relative displacements, so exact data-reference API misses most instructions. Do not interpret empty B0/B2/B4 reports as no consumers. Artifacts: `luna_sensor2_refs_AE.txt`, `luna_sensor2_refs_B0.txt`, `luna_sensor2_refs_B2.txt`, `luna_sensor2_refs_B4.txt`.
- Previously established acquisition path remains: `FUN_0008E4B8` reads QADC logical index `0x17`, shifts sample left six into B0, converts via 2-point axis 6554/58930 and output endpoints 0/65535, then copies conversion result to AE/B2/B4. `rail_8e4b8.c`, `rail_41c6ac.c`, and A22 section in `FMEM-P0087-REACTION-TRACE-2026-12-20.md` are supporting evidence.
- DID descriptor rows `00 23 80 02 00 7F A4 B2` at ROM `0xAE05C` and `0xAE614` map DID `0x0023` to two bytes at B2. This is direct descriptor evidence of a RAM read, with no unit conversion encoded in the row. No finding in this pass links a tester scaling descriptor to the DID.
- Existing OBD handler evidence (`b5_96378.c`) shows case `0x23` invokes `FUN_000957C0(9)` and generic response handling. It does not prove that OBD Mode 01 PID 0x23 returns B2 or AE. No direct PID-to-RAM binding or explicit 0.1-bar/count operation was established.
- Pressure monitor evidence remains internal-domain comparison: `FUN_00457648` subtracts AE from target `0x7FA4AA`; no discovered bar conversion precedes that subtraction. PID scale cannot be inferred from this.

## QADC and scale limits

- `FUN_0041C6AC` resolves logical index through pointer tables at RAM `r13-0x67FC` and `r13-0x67F8`. Decompile `rail_41c6ac.c` shows descriptor indexing and peripheral/config structure accesses but does not name a physical pin. Initialization and pointer-table contents were not recovered here.
- Sensor calibration is a clamp/interpolation normalization of a left-shifted ADC result. The 6554/58930 breakpoints correspond to normalized input-domain endpoints, but cannot be called volts or ADC counts without proving QADC return convention and sample width.
- No static evidence found here for normalized-to-bar, MPa, or kPa conversion. A 248-bar live idle value cannot supply the missing transfer function absent paired raw RAM data.
- The P0087 monitor compares target and measured values in the same internal domain. This makes a shared normalized domain likely; whether both values use identical scaling is still an inference.

## Next steps

- Decode initialization of RAM tables at `r13-0x67FC` and `r13-0x67F8`; identify logical channel 0x17's record and MPC555 QADC input number. Follow that input's electrical/sensor calibration separately.
- Build a correct PPC instruction-reference scan for r13-relative signed displacements. Include loads/stores for AE/B0/B2/B4 and categorize instruction opcodes to enumerate consumers and writers without confusing lhz with sth.
- Resolve DID conversion/index fields from the complete descriptor format and any tester-side DID XML. Keep OBD PID 0x23 separate until its response source is proven.

## Integrity

SHA-256 recheck required before final handoff. Firmware image was only read. New artifacts are report, fresh decompile, and four Ghidra reference outputs, all under `laneB`.
