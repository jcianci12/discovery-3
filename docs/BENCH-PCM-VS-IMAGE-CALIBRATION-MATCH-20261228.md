# Bench PCM vs NNV505100 image calibration match (2026-12-28)

## Result

**The edited `NNV505100` image is not proven to match the bench PCM calibration.** Its executable identifier matches the bench PCM (`F188=NNV505100`), and its hardware identifier matches (`F113=NNW507860`). But the bench reports `F124=NNS505550 - 4269`, while the image contains `NNS504500 - 4269` at VA `0x843A28`. Treat the calibration mismatch as real until an applicable full image or official applicability record explains it.

Do not flash the edited image to this PCM. Do not apply or validate the two proposed calibration edits against this PCM yet. No CAN/UDS request or PCM operation was performed for this investigation.

## Evidence and identity comparison

Image:

- Source VBF: `C:\Users\jcian\AppData\Local\Temp\opencode\d3pcm\NNV505100.vbf`, 1,755,556 bytes; SHA-256 `0a2e8a8930f1ab98fefccfed033d7f84ddbffbb2959c802b616a67ba29112f74`.
- Extracted original: `C:\Users\jcian\AppData\Local\Temp\opencode\d3pcm\NNV505100.original.bin`, 8,388,480 bytes; SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- VBF header calls this an `EXE` with software part number `NNV505100`; it is not labelled `CAL`. All six block CRCs verify (manifest: `...\d3pcm\NNV505100.manifest.json`).
- In the extracted binary, VA `0x843A28` contains ASCII `NNS504500 - 4269`; VA `0x843AD3` contains `NNW507860`.

Bench evidence is in `C:\Users\jcian\lilygo-can-sniffer\captures\obd_read\pcm_did_sweep_20261228.json`, with Mode 09 corroboration in `pcm_obd_mode09_20261228.json`. The requests used 29-bit IDs `18DA10F1` / `18DAF110`. Identity results:

| DID | Bench response value | Exact ASCII match in original image? | Notes |
|---|---|---|---|
| F188 | `NNV505100` | No | VBF header matches; image has no ASCII `NNV505100` payload string. |
| F113 | `NNW507860` | Yes | At VA `0x843AD3`. |
| F191 | `NNN501000` | No | Bench hardware number; not found as ASCII. |
| F100 | `LP144I` | No | Not found as ASCII. |
| F124 | `NNS505550 - 4269` | No | Image instead has `NNS504500 - 4269` at VA `0x843A28`. |
| F196 | `4269` | No | The digits occur within the image's `NNS504500 - 4269` string, but no standalone `4269` string exists. |
| F190 | VIN `SALL…(redacted)` | No | VIN is not in image. |
| F18C | `…(serial redacted)` | No | Serial is not in image. |

The same `NNS505550 - 4269` appears in Mode 09 CALID `09 04`; the reported VIN also appears in Mode 09. This corroborates the bench DID result, not the image's applicability.

### F124 meaning and `0x0E` bytes

The local SDD PCM diagnostic descriptor `C:\Users\jcian\AppData\Local\Temp\opencode\d3exml\MDX_PCM_D.exml.decrypted` declares only DIDs `D100` and `0500`; it does not name or define PCM F124. The local `MDX_TCM.exml.decrypted` does define F124 as **“ECU Calibration Number”**, 24 ASCII bytes, readable by service `22` in sessions `01` and `03`; it also names a “Control module calibration number prefix” subfield. This confirms the SDD meaning for that TCM descriptor, not for the PCM. Similarly, `MDX_FEM.exml.decrypted` names F188 “Land rover software number” and explicitly labels part of its 24 bytes as padding. These are cross-module naming precedents only. The SDD flash notes show that SDD reads F188 and F191 for software/hardware selection; they do not establish how F124 gates a PCM job. Therefore: **F124 is a calibration-number identifier by observed value and cross-module naming, but its PCM-specific SDD semantics/use remain unverified.**

The raw DID payloads contain `0x0E` at internal offsets, not just after the declared 24-byte payload. Examples: F124 has `... 35 30 20 0E 2D 20 34 32 36 39 ...`; F190 has `... 38 0E 41 34 ... 38 0E ...`; F188 has `... 30 30 00 0E ...`. Since the bytes are inside positive `62 F1 xx` replies, they are payload bytes, not ISO-TP frame headers. SDD's FEM F188 definition confirms that at least one 24-byte identity DID contains padding fields, so a fixed-record/padding explanation is plausible. It does not define `0x0E` or explain the PCM F124/F190 placements; delimiter or firmware-specific padding remains **speculation**. Do not strip these bytes when comparing raw records. In F124, the visible text around the control byte reads as `NNS505550 - 4269`, but the control byte is part of the raw response.

The DID sweep's `ram` annotations are not uniformly trustworthy as direct data pointers. For example, F113's `0x843AD3` points to the matching image string, but F124's annotated `0xA8C54` lies inside the image and contains PowerPC instruction bytes (`89 82 B7 F8 ...`), not the F124 text. F188/F191/F100 annotations (`0x203A1`, `0x20389`, `0x203C9`) are below the extracted image's `0x80000` base. Thus the current evidence does not locate a common EEPROM or a single source area for the identity DIDs.

## Address `0x150000` record

The read capture `pcm_obd_read_20261228-105319.json` plus `.bin` includes 256 requested 254-byte chunks in `0x150000–0x15FFFF`; four chunks failed. Reconstructing successful chunks by the JSON address list gives **698 non-`0xFF` bytes** in that window. At `0x150000`, bytes begin:

```text
01 01 11 53 41 4C 4C 41 41 41 31 33 38 41 34 35 37 37 37 38 ...
            S  A  L  L  A  A  A  1  3  8  A  4  5  7  7  7  8
```

This contains the bench VIN contiguously, followed by structured non-text bytes. The capture also shows short ASCII-like identifier strings around `0x150100` and `0x150200`. This is strong evidence for a VIN-associated identity/configuration record, but not enough to identify the record format or prove EEPROM specifically.

The VBF manifest lists a gap from `0x00150000` to `0x00160000`; the extracted image is `0xFF` there, and block 3 starts at `0x00160000`. Thus this VIN-associated data is not supplied by this VBF block set. It tells us the PCM has additional data outside the VBF payload; **it does not identify the installed calibration version**.

## DID `0x1671` vs RAM `0x7FA7DA`

The original image has a plausible 12-byte DID descriptor at VA `0x000AE0B8`:

```text
16 71 80 02 00 7F A7 DA
```

Under the documented layout (DID at `+0`, length at `+3`, RAM address at `+4`), this decodes as DID `0x1671`, length 2, address `0x007FA7DA`. Repeated descriptor copies occur at `0x000AE674`, `0x000AEE6C`; a shorter/indexed table also contains `16 71` at `0x000AEC64`. This supports the descriptor parse, but does not establish the DID handler's final formatting semantics.

Observed replies and memory reads disagree:

- DID sweep: `62 16 71 00 11`; cross-check: same; later capture field: `00 12`.
- Direct `0x23` reads at `0x007FA7DA`: `10 3B` in the first capture, `10 44` in the cross-check, and `10 26` in the later capture's saved RAM decode. The values vary, while DID returns `0x0011`/`0x0012`.
- Control: DID `0x1298` returned `4C E1` in the cross-check, exactly matching direct RAM `0x007FA452 = 4C E1`. This shows the capture's 0x23/direct-RAM comparison can match for another DID.

The `0x1671` table parse is plausible; the DID-vs-memory behavior remains unresolved. Possible causes include DID-side derivation/formatting, a different active descriptor/table, or read/capture semantics. None is proven. No evidence connects this discrepancy to `NNS505550` versus `NNS504500`; it cannot decide calibration applicability. No additional memory reads are recommended for this question because the current `0x23` allowlist excludes the `0x84xxxx`/`0x86xxxx` edit regions.

## Local and online calibration-file search

Local evidence:

- `docs\PCM-SDD-READ-PROTOCOL-2026-12-21.md` records `sw_archive_L319.xml` pairings where `NNV505100.vbf` appears with `NNS505430.vbf` or `NNS505440.vbf` for assemblies `NNW509060`/`NNW509070` (hardware `NNN501000`), with SBL `NNB500480.vbf`. It also lists an `IVS_7H22-12A650-NA` assembly with `NNV505100.vbf` alone. These are exact archive pairings, but do not prove this vehicle's VIN-specific job.
- No local `NNS505550.vbf` or `NNS504500.vbf` was found in the inspected image/work directory or the relevant local docs. The available extracted VBF is the `NNV505100` EXE. The prior image-search report says its SDD VMDK listing contained 2,897 VBFs and found the exact `NNV505100.vbf`; it did not establish a matching `NNS505550` calibration VBF.

Online search returned exact-name commercial listings for `NNS505550-4269` SID20X/SID201 original files, including Auto-Remap, TunerPad, and Dyno-ChiptuningFiles. These are listings, not verified file contents, VBFs, hashes, or applicability records. Search did not return an exact `NNS505550.vbf` or `NNS504500.vbf`, nor an authoritative VIN-specific pairing. No file was purchased or downloaded.

## Proposed edits and next action

The two proposed edits are in executable-image addresses:

1. VA `0x843D54`: 16-bit big-endian `0x077B -> 0x0779`. `edit-report.md` records this edit in `NNV505100.bin`; it changed exactly one byte there. The preserved `NNV505100.original.bin` hash remains the baseline above.
2. VA `0x867BB4`: proposed 16×16 big-endian `u16` map hot-column flattening to the cold column. The original map bytes begin `80 00` repeated across the first row, then `C4 C0 C4 C0 A5 80...`. The exact edit delta and target-column definition were not independently revalidated in this investigation.

Both edits may be valid changes to `NNV505100` for the calibration level represented by that image, but the bench's F124 differs. If `NNS505550` is a separate calibration component (plausible; SDD archive pairings include separate NNS calibration VBFs), these edits in `NNV505100` may not be the calibration the bench PCM uses. This is a **material applicability risk**, not proof that either edit is wrong: the VBF is an `EXE`, the exact installed component layout is unknown, and F124's PCM storage/source is unresolved.

Recommended:

1. Keep the original untouched. Quarantine both edited outputs from any flash workflow for this PCM.
2. Obtain an exact, provenance-backed `NNS505550-4269` full read or applicable official SDD/TOPIx job record for this VIN and hardware. Confirm whether the calibration is a separate component and its required pairing/order with `NNV505100`.
3. Compare that exact artifact's identifiers and the bytes/maps at corresponding addresses before deciding whether either edit transfers. Do not infer map equivalence from shared F188 or HW alone.
4. For the `0x1671` question, continue offline by tracing the actual DID handler and table selection/formatter in the image. Do not treat the RAM descriptor alone as proof of returned bytes.

**Assessment:** strategy/software identifier match: yes. Hardware identifier match: yes. Calibration identifier match: no. Exact bench-image match: **not established; current evidence points to a calibration-level mismatch**.
