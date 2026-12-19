# JLR SDD security analysis — L319 PCM_DV6

**Scope:** static analysis of extracted SDD files only. No SDD executable was run, no vehicle was contacted, and no UDS unlock was attempted.

## Verdict

**The L319 PCM_DV6 key cannot be computed from the available files with evidence-backed confidence.** The legacy selector-`0x20` transform is recoverable, but its required five-byte AlgData record for the PCM call has not been identified. The provider `AlgData.dll` is absent. The apparent XML constant `DC0027 = 08 30 61 55 AA` is not proven to be that record. In addition, the exact PCM call path and its selector/index/security-level tuple are not established by the extracted plugin evidence.

## Findings

### SecAlg.dll: selectors and APIs

The factory mapping note, based on Ghidra analysis of `extracted/SecAlg.dll`, records two distinct exports:

| API | Selector | Implementation |
|---|---:|---|
| `SECALG_ComputeSecurityKey` | `0x04` | `CNDX100Algorithm` |
| | `0x0A` | `CX404_IPAlgorithm` |
| | `0x1F` | `CX404_Diesel_ECMAlgorithm` |
| | `0x20` | `CFordCommon14229Algorithm` |
| `SECALG_GetSecurityKey` | same first three | Corresponding legacy selector classes |
| | `0x20` | `CLegacyFordCommon14229Algorithm` |

The calibration plugin calls traced so far import `SECALG_GetSecurityKey`, not `SECALG_ComputeSecurityKey`. The two selector-`0x20` classes must not be treated as interchangeable. `SECALG_ComputeSecurityKey`'s export wrapper dispatches to the factory object's first virtual method; available notes do not include that new class's method decompilation, so they do not establish its exact transform. No verified self-test or test vector was found in the cited artifacts.

### Exact recovered selector-0x20 legacy transform

Evidence: `secalg_legacy_ford_method.txt` and `secalg_legacy_helpers.txt`, Ghidra decompilation of `SecAlg.dll` at `0x100011E0`, `0x10001090`, and `0x100011C0`; corroborated by `secalg_factory_mapping.txt`.

- Inputs: exactly three seed bytes; a non-null five-byte fixed-data buffer; output buffer. The algorithm checks required state/fixed-data presence and the five-byte data length.
- Output: three bytes, emitted most-significant byte first.
- Seed is read as a 24-bit big-endian integer `S`. Fixed-data bytes `F[0..4]` supply `D = F[1] | F[2]<<8 | F[3]<<16 | F[4]<<24` and the seed-mixing byte `F[0]`.
- Initial 24-bit state: `R = 0xC541A9`.
- Initial 32-bit shift register: `X = (F[0] << 24) | ((S & 0xFF) << 16) | ((S >> 16) & 0xFF) | (S & 0xFF00)`. Thus the seed's low and middle bytes are transposed into this assembled word as shown by the decompile.
- Repeat 64 times: calculate `b = (X ^ R) & 1`; shift `R` right by one; if `b != 0`, set bit `0x800000` and XOR `0x109028`; shift `D` right one and shift `X` right one, carrying the outgoing low bit of `D` into `X` bit 31.
- Convert final 24-bit `R` to output bytes high-to-low. The decompile's nibble/byte expression assembles this value; helper writes `out[0]=R>>16`, `out[1]=R>>8`, `out[2]=R`.

The `D` initialization and seed byte rearrangement above follow the recovered C expressions. This is a description of the legacy class only, not proof that L319 PCM uses it. No independent executable test vector is available or used here.

### Security XML and PCM group

User-provided starting-point observation identifies `L319_PCM_DV6` at group index 26 with `DC0027 = 08 30 61 55 AA`. This establishes that the decrypted XML has a group and a five-byte constant reference/value. It does **not** establish that `ALGDATA_GetData(index, ..., 5)` returns those bytes, nor that selector `0x20` is used for this PCM group.

The separate plugin evidence demonstrates why numeric coincidence is insufficient:

- Air Calibration 01 passes selector `0x20` and AlgData index `0x22`; `ALGDATA_GetData` supplies five bytes. It does not use index `0x20`.
- Suspension plugins use selector `0x20` with indices `0x22`, `0x42`, and `0x171`.
- `L319_RLM` is XML group index 32 and references `DC0031/DC0032`, while the Air plugin's fixed-data index is `0x22`. The established call-site mapping does not equate these values.
- `security_plugin_index_map.txt` explicitly records the missing provider/schema bridge and treats suffix-based XML matches as candidates only.

Therefore neither group index 26 nor `DC0027` is tied to the PCM's security-key call by the available evidence.

### ModuleSecurityAccess.dll and syscall path

Evidence: `module_security_calls.txt`, Ghidra decompilation.

- `ModuleSecurityAccess.dll`'s `GetSecurityCodeISO14229` requires a configured fixed-data index (`this+0x168`), obtains data through `ALGDATA_MaxDataLen` / `ALGDATA_GetData`, then runs a 64-iteration bitwise transform. Its recovered initialization is `0xC541A9`, with feedback mask `0x800000` and conditional XOR `0x109028`.
- It does not import/call `SecAlg.dll` in the documented analysis. This is a distinct implementation path, despite a similar polynomial/state transform.
- `GetSecurityCodePCM` routes selected legacy petrol-ECM branches to ISO14229 and sets fixed-data index `0x1A`; the cited branches log X206 petrol or X356/X358 petrol. Other branches dispatch to `SEC_X204DCMSecurityAccess`. This does not demonstrate a selector/index mapping for L319 PCM_DV6.
- `GetModuleSecurityKey` reads configuration model/year and selects older vehicle-specific routines. No L319 PCM_DV6 route is established by this function's cited decompile.
- `SecuritySyscall.dll` is documented as a consumer of `ModuleSecurityAccess.dll`; `SecurityAccessSyscall.dll` and `SecuritySyscall.dll` are present as files. No available decompile evidence shows either contains the missing five-byte record or an independent L319 PCM key. The exact exported syscall-to-module path, its PCM parameters, and any AlgData fallback remain unknown.
- `GetDataXML.dll` and `VISO14229.dll` are also absent. Their absence limits tracing of configuration selection and communication plumbing, but does not by itself prove they contain key material.

No usable PCM algorithm/secret is shown in the available syscall analysis without AlgData. The transform code alone is insufficient: its data record and proof of the correct path are missing.

## Evidence, inference, unknown

**Observed**

- SecAlg factory selector values and distinct `Get`/`Compute` selector-`0x20` classes, as recorded in `secalg_factory_mapping.txt`.
- Legacy selector-`0x20` method's three-byte seed, five-byte fixed data, 64 iterations, state constants, and three-byte output, as recorded in the cited decompiles.
- Air/Suspension plugin calls to selector `0x20` with AlgData indices other than `0x20`.
- XML group/value supplied for L319_PCM_DV6; XML contains five-byte data `08 30 61 55 AA`.
- Missing `AlgData.dll`, `GetDataXML.dll`, and `VISO14229.dll` in the extraction inventory supplied for this analysis.

**Inference**

- `DC0027` could be a candidate fixed-data value only if a provider/schema mapping connects it to the PCM's requested AlgData index. No such mapping has been established.
- The L319 PCM might use a legacy SDD security path, a SecAlg plugin path, or another profile-specific path. Available evidence does not select among them.

**Unknown**

- PCM plugin/call site and actual algorithm selector, AlgData index, seed length, and UDS security level.
- The value returned by `ALGDATA_GetData` for the PCM's index.
- Whether `DC0027` is a diagnostic key constant, programming constant, AlgData record, or unrelated field in this path.
- Exact algorithm body for `CFordCommon14229Algorithm` (`SECALG_ComputeSecurityKey`) and any PCM-specific implementation.
- A validated seed/key test vector.

## Next discriminating step

Locate the matching `AlgData.dll` or its replacement/provider **and** the L319 PCM security call/configuration path. First establish the PCM call's selector, AlgData index, security level, and seed length from static call-site/configuration evidence; then trace that exact index through `ALGDATA_GetData` to its source record. Compare the resolved record to `DC0027` only after that mapping is demonstrated. Finally, validate the recovered implementation against a documented binary self-test or known offline test vector. Until those steps succeed, do not compute or claim an L319 PCM_DV6 key.

## Source artifacts

- `discovery 3/sdd reverse engineering/secalg_factory_mapping.txt`
- `discovery 3/sdd reverse engineering/secalg_factory_classes.txt`
- `discovery 3/sdd reverse engineering/secalg_legacy_ford_method.txt`
- `discovery 3/sdd reverse engineering/secalg_legacy_helpers.txt`
- `discovery 3/sdd reverse engineering/module_security_calls.txt`
- `discovery 3/sdd reverse engineering/security_plugin_index_map.txt`
- `discovery 3/sdd reverse engineering/secalg_get_key_decompile.txt`
- `discovery 3/sdd reverse engineering/secalg_compute_key_decompile.txt`
- `discovery 3/sdd reverse engineering/SDL_REVERSE_ENGINEERING_REPORT.md`
