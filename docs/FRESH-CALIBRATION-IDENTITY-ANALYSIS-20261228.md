# Fresh PCM calibration-identity analysis (2026-12-28)

## Scope and conclusion

Offline-only analysis. No CAN, serial, or PCM access was performed. No source image or capture was modified.

The image `NNV505100.original.bin` is not a proven match for the bench PCM's calibration. The bench reports `F124=NNS505550 - 4269`; block 5 of the image contains `NNS504500 - 4269`. The executable and hardware identifiers match, but that does not establish calibration equivalence. Keep edited VBFs quarantined.

**Main finding:** F124 is not a checksum-derived label in this image. Its descriptor points to a callback at `0xA8C54`; that callback copies a fixed record from calibration flash using `r2`-relative addressing. In this image, the source starts at `0x843A28`. The callback does not calculate the identity. This establishes the mechanism for the image, not necessarily the exact bench firmware, whose F124 differs.

## Evidence base

- Image: `C:\Users\jcian\AppData\Local\Temp\opencode\d3pcm\NNV505100.original.bin`
- SHA-256: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`
- Image base: VA `0x80000`; PowerPC big-endian.
- Captures: `C:\Users\jcian\lilygo-can-sniffer\captures\obd_read\pcm_did_sweep_20261228.json`, `pcm_obd_mode09_20261228.json`, and `pcm_obd_read_20261228-105319.json/.bin`.
- Prior bench/image comparison: `docs/BENCH-PCM-VS-IMAGE-CALIBRATION-MATCH-20261228.md`.

## 1. Identity DID response path

### Handler and descriptor interpretation

The service handler starts at `0xA8328` and calls lookup/response builder `0xA8000`. `0xA8000` scans 88 records, 12 bytes each, beginning at `0xAE020`; a duplicate table is present at `0xAE5D8`. The record layout is confirmed in code:

```text
+0..1 DID (big-endian)
+2    mode/flags
+3    declared payload length
+4..7 source pointer or callback pointer
+8..11 auxiliary bytes
```

At `0xA8064–0xA8070`, lookup compares the requested DID against the record DID. `0xA80A4–0xA80C4` writes the DID into the response. For flag `0x20`, `0xA8244–0xA8288` copies `length` bytes from the record pointer. For flag `0x40`, `0xA81C4–0xA8240` invokes the record pointer as a function with response-buffer pointer in `r3`. Thus `0xA8C54` is **code**, not F124 data.

Identity descriptors from `0xAE320` onward:

| DID | Flags | Length | Descriptor source | Image behavior |
|---|---:|---:|---:|---|
| F190 | 40 | 24 | `0xA8A58` | Callback |
| F112 | 40 | 24 | `0xA8AB8` | Callback |
| F113 | 20 | 24 | `0x843AD3` | Copy from block 5 |
| F196 | 40 | 24 | `0xA8AC4` | Callback |
| F18C | 40 | 16 | `0xA8BD4` | Callback |
| F191 | 20 | 24 | `0x00020389` | Copy from address outside extracted image |
| F188 | 20 | 24 | `0x000203A1` | Copy from address outside extracted image |
| F100 | 20 | 24 | `0x000203C9` | Copy from address outside extracted image |
| F124 | 40 | 24 | `0xA8C54` | Callback |

These same identity entries recur at `0xAE8D8` in the second 88-record table.

### F124 callback

At `0xA8C54`, callback instructions load bytes from `r2-0x4808` through `r2-0x47F9`, store them at output offsets `0x00..0x0F`, then zero output offsets `0x10..0x17`. Startup setup documented in the reverse-engineering notes sets `r2=0x848230`; therefore `r2-0x4808=0x843A28`.

Representative disassembly:

```text
000A8C54: 8982b7f8  lbz r12,-0x4808(r2)
000A8C58: 99830000  stb r12,0(r3)
...
000A8CC4: 8942b806  lbz r10,-0x47fa(r2)
000A8CC8: 9943000e  stb r10,0xe(r3)
000A8CCC: 8922b807  lbz r9,-0x47f9(r2)
000A8CD0: 9923000f  stb r9,0xf(r3)
000A8CD4..000A8CF4: store zero at output +0x10..+0x17
000A8CF8: blr
```

So the image's F124 is a flash-resident 16-byte identity field plus eight zero-fill bytes, copied as-is. It is not computed by CRC/checksum in this callback. The record at `0x843A28` reads:

```text
VA 0x843A28:
4E 4E 53 35 30 34 35 30 30 20 2D 20 34 32 36 39
 "N  N  S  5  0  4  5  0  0     -     4  2  6  9"
```

Exact ASCII: `NNS504500 - 4269`. The `- 4269` characters are part of the same contiguous 16-byte ASCII field, not a separate field in this image's callback. `F196` also returns `4269` on the bench, but its separate callback must be treated as another DID path; sharing the suffix does not prove formula or field linkage.

The bench's `NNS505550 - 4269` is not this image record. Do not use this callback to claim that the bench PCM uses the image's bytes.

## 2. Meaning of `0x0E` in captured identity replies

The capture records show `0x0E` inside fixed-length payloads, for example:

```text
F124 payload: ... 35 30 20 0E 2D 20 34 32 36 39 00 0E 00 ...
F190 payload: ... 38 0E 41 34 ... 38 0E 00 ...
F188 payload: ... 30 30 00 0E 00 ...
```

They are payload bytes, not ISO-TP framing: they occur after positive response prefix `62 F1 xx`. They also cannot be explained by the analyzed image's F124 callback, which copies 16 bytes and zero-fills the last eight, or by the F113 descriptor's direct 24-byte copy from `0x843AD3` (that image record is `NNW507860` followed by zeros). This is a material mismatch between captured wire bytes and the static image path/data.

**Proven:** `0x0E` is present in the saved response payloads; it is not an ISO-TP header. Identity DIDs have declared fixed payload lengths (mostly 24 bytes). In the image, F124's callback does not generate `0x0E`.

**Not proven:** whether `0x0E` is an ECU-side separator/control marker, a fixed-record field/padding marker, a capture/decoder transformation, or firmware-specific formatting. The capture format and a raw bus-frame re-decode should be checked before assigning semantics. Do not strip it during byte-level comparisons. F124 visible text is not a plain contiguous ASCII run in the bench payload because `0x0E` interrupts it.

## 3. Block 5 identity layout and references

Block 5 covers VA `0x840000–0x87D0FF` (VBF block length `0x3D100`). The identity region is not an isolated string table; it is embedded among numeric calibration/configuration records.

Selected surrounding bytes:

```text
0x843A00: ... 00 00 0F 5C 00 00 06 66 00 00 01 00 01 91 03 D3
           00 00 00 00 00 00 03 08 00 00 00 00
0x843A28: "NNS504500 - 4269" 00 00 14 00 00 00 07 D0 00 00 00 0A ...
0x843A50: ... 10 2E 41 43 28 FE 7F 00 32 09 15 01 02 02 ...
0x843AD3: "NNW507860" 00 ... 7F FF 80 00 ... 20 52 34 32 36 39 (" R4269")
```

`0x843A28` is referenced by F124's callback through the `r2-0x4808` load sequence, not by an absolute 32-bit pointer. A raw search for absolute BE32 `0x843A28` finds no hit. The F113 descriptor contains the absolute source pointer `0x843AD3` at `0xAE33C` and its duplicate at `0xAE8F4`.

The block also contains other visible identifiers at `0x840000` (`344KKAV0LP14400`, `10095459AA`, repeated `LP140440...`) and many binary calibration tables. Around the identity strings, numeric values and repeated `0x7FFF8000`-like words show structured data, but no table schema or record boundaries are proven by these bytes alone. The text `R4269` near `0x843B00` is separate from the F124 source string and is not evidence of a second F124 field.

No checksum/CRC computation is visible in the F124 callback. A callback-local formula is ruled out by the straight byte loads/stores. A broader formula that might select/populate the source field elsewhere is not ruled out without tracing every writer/startup path and comparing exact calibration images. No observed evidence ties F124 to a checksum over block 5.

## 4. `0x150000–0x15FFFF` memory window

Existing read capture reconstructs 698 non-`0xFF` bytes in the allowed window, including VIN at `0x150000`; the VBF image has a gap there. This is a VIN-associated identity/configuration record outside the supplied VBF blocks. It does not contain the installed calibration string `NNS505550 - 4269` as an established value, and it does not identify the calibration used by the PCM. The block-5 F124 source at `0x843A28` is outside the allowlisted range. Do not infer calibration identity from VIN data or the 0x23 window.

## 5. Can another DID identify the calibration?

Bench F124 is the direct observed calibration-number response and is the best current discriminator. Bench F196 returns `4269`, which is only a shared suffix and cannot distinguish `NNS505550` from `NNS504500`. F188 identifies executable/software (`NNV505100`), F113 hardware (`NNW507860`), and F191/F100 identify other module/application values; none independently proves the calibration number.

**Assessment:** F124 alone is authoritative for the PCM's *reported* calibration identity in this evidence set. It is not independently validated against a complete flash read or VIN-specific official SDD applicability record. No second DID or computed value has been shown to corroborate the full `NNS505550` identity.

## Proven vs inferred

### Proven from supplied evidence

- Bench F124 is `NNS505550 - 4269`; image block 5 contains `NNS504500 - 4269`.
- F124 descriptor points to callback code at `0xA8C54`, not data at `0xA8C54`.
- In this image, callback copies 16 bytes from `r2-0x4808` (`0x843A28`) and zero-fills eight bytes.
- F113 descriptor points directly to `0x843AD3`, where image contains `NNW507860`.
- F190/F112/F196/F18C/F124 use callback-style descriptor entries; F188/F191/F100 are direct-copy entries whose pointers lie outside extracted image range.
- `0x0E` is present in recorded positive response payloads and is not a transport header.
- The VBF has no block covering `0x150000`; captured VIN-associated bytes there are separate from this VBF.

### Inferred or unresolved

- Exact semantics of each identity field beyond observed/descriptor behavior, especially meaning of `0x0E`.
- Whether bench F124 is sourced from separate calibration flash, NVM, a different callback implementation, or another installed component. The source image differs, so this static image cannot settle it.
- Whether `NNS505550` is a separate calibration component paired with NNV505100 for this VIN, or is stored in a full combined image not present locally.
- Whether any checksum elsewhere validates or derives a calibration identifier. No formula evidence found; source callback is plainly a copy.

## 6. Recommendation and concrete next steps

Yes: for calibration-sensitive work, treat prior map assumptions from NNV505100 as unverified for this PCM and restart applicability from an exact baseline. This does not erase prior analysis; retain it as analysis of the NNV505100 image only.

1. Keep `NNV505100.original.bin` immutable and keep edited VBF variants out of any flash workflow for this PCM.
2. Obtain a provenance-backed exact `NNS505550-4269` artifact or full PCM read, plus VIN-specific official SDD/TOPIx job/applicability record. Do not treat a commercial filename/listing as verification.
3. Confirm component format and pairing/order: whether NNS505550 is a separate CAL VBF, a field in a combined image, or an NVM value, and which NNV executable/hardware/SBL it requires.
4. Re-decode the original raw CAN/ISO-TP capture around F1xx responses to verify `0x0E` bytes and record exact complete payloads. Preserve raw frame bytes and decoder output separately.
5. Compare exact artifact identity fields, VBF block addresses/CRCs, and corresponding map bytes before transferring any edit. Require matching calibration baseline or a documented equivalence proof.
6. Only after exact image identity and applicability are established, trace remaining writers of the identity/NVM records offline. Do not attempt additional reads outside the known safe allowlist or any write/flash operation as part of this analysis.

**Decision:** current image is suitable for continued reverse engineering of NNV505100, but not as the confirmed calibration baseline for the bench PCM. The first blocker is exact calibration provenance, not a missing checksum formula.
