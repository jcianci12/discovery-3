# Sensor variable 0x7FA4AE: static evidence report

Scope: offline, read-only analysis. Image: `NNV505100.bin`, base `0x80000`, expected SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.

## Verified

- `FUN_0008E4B8` samples `FUN_0041C6AC(0x17)`, multiplies returned 16-bit value by 64, and stores it at RAM `0x7FA4B0`. It passes that result to `FUN_004064D0` using axis descriptor `r2-0x6D8A = 0x8414A6` and value table `r2-0x522E = 0x843002`. Result is copied to `0x7FA4B2`, `0x7FA4B4`, and `0x7FA4AE`. Evidence: `rail_8e4b8.c`; previously verified calibration bytes/descriptor are recorded in `FMEM-P0087-REACTION-TRACE-2026-12-20.md` A22 section.
- The descriptor has two breakpoints 6554 and 58930; output table is 0 and 65535. Thus `0x7FA4AE` is a normalized, piecewise-linear 16-bit representation of QADC sample, not directly PID-0x23 raw units. This does not identify the physical sensor input or pressure scale.
- `FUN_0041C6AC` does not directly equate index `0x17` with a hardware pin. It indexes a 3-byte channel descriptor table at `RAM[r13-0x67FC] + index*3`, then uses descriptor fields and a separate channel/configuration table (`RAM[r13-0x67F8]`) to select a channel and return a value. Evidence: `rail_41c6ac.c`, lines 25-32 and 59-90. Physical QADC channel/pin mapping remains unresolved without decoding initialization of these tables and their referenced peripheral channel records.
- DID descriptor byte pattern `00 23 80 02 00 7F A4 B2` occurs at ROM `0xAE05C` and `0xAE614`. This independently supports DID `0x0023`, two-byte payload, RAM source `0x7FA4B2` in two descriptor copies. No equivalent `0x7FA4AE` pattern found. DID is a raw RAM mapping here; no DID-specific physical-unit conversion is demonstrated. Since B2 receives same conversion result as AE in `FUN_0008E4B8`, values match at that writer.
- OBD Mode 01 PID `0x23` was not proven to read this RAM variable. `b5_96378.c` handles service/PID `0x23` through `FUN_000957c0(9)` in a generic OBD dispatcher; that code alone does not establish the requested rail-pressure PID mapping. Existing PID-0x23 rail-pressure definition (0.1 bar/bit) is external/live-tool evidence, not linked by firmware dataflow in this pass.
- `0x7FA4AE` is consumed by the P0087 candidate monitor path as actual-side input: `FUN_00457648` computes `0x7FA46C = sat_sub(0x7FA4AA, 0x7FA4AE)`, and `FUN_0044E630` qualifies/report events. This proves relative comparison in the internal stored domain, not its unit. See primary trace A22 and B5 sections.
- The second writer `FUN_0045A7F8` was requested for review, but fresh decompile did not complete: the copied Ghidra project lacked a program entry discoverable as `NNV505100`; headless ended with `Requested project program file(s) not found`. Do not infer this writer's semantics. Existing true-store scan/reference artifacts must be checked; this report does not claim copy/init behavior.

## Scale and interpretation

- **Verified:** normalization uses QADC-derived value and maps the configured input range (6554..58930) to 0..65535. Internal pressure-error logic subtracts normalized-domain values.
- **Not verified:** conversion from normalized value to bar/MPa/kPa, exact sensor identity, electrical transfer curve, PID-0x23 formula/source, or whether a later conversion exists elsewhere.
- Known idle PID value ~248 bar (2480 PID counts) cannot establish mapping without a simultaneous raw RAM/QADC observation. The older 16..17600 map-scale argument is invalid: A22 established that table belongs to `FUN_004721A8`, not the sensor acquisition path.
- It is plausible that ECU compares normalized target and actual values by design; `0x7FA4AA` target producer and `0x7FA4AE` sensor value feed the same subtraction. Physical-unit equivalence of their normalized scales remains an inference, not proof.

## Evidence artifacts and next steps

- Relevant evidence: `rail_8e4b8.c`, `rail_41c6ac.c`, `rail_4064d0.c`, `rail_45a758.c`, `rail_45a7d8.c`, `rail_target_map_A22.txt`, `B5_P0087_EVENT_TO_REPORT_TRACE.md`.
- Raw descriptor hit search: pattern and hit addresses recorded above; it found two copies of the DID pointer row.
- Next static work: recover Ghidra project program naming and rerun on a unique project copy; decompile `0x45A7F8`; use complete Ghidra references for AE/B2/B4/B0; identify writers that populate QADC descriptor/config tables and decode the actual hardware channel mapping.
- Next scale proof: locate any consumer that applies an explicit calibrated engineering conversion, or obtain an authorized simultaneous observation of raw RAM and PID 0x23. Do not infer scale from idle alone.

## Integrity

Image SHA-256 must be rechecked after analysis before treating this report as final. Only this report was newly authored; firmware was not modified.
