# Extra TCM SDD extraction (2026-12-23)

Done inline on j-server via WinRM after the delegated agent hit a quota limit.
Source: `E:\Archive\Data\Operating Systems Utilities Apps\Virtual Box os\WinXPJLR 130 Clone-disk001.vmdk`.

## Extracted files

- `Program Files\JLR\IDS\Xml\L319_201200\MDX_TCM.exml` (20,008 bytes) — decrypted locally.
- `Program Files\JLR\IDS\Xml\L319_201000\TCM.exml` (6,240 bytes) — decrypted locally.
- Local working folder: `%TEMP%\opencode\d3pids_extra\`.
- Also listed in the VMDK: `L319_201200\TCM.exml` (6,040 bytes), not extracted in this pass.
- The `L319_201200\MDX_TCM.exml.decrypted` DID set is identical to the earlier
  `L319_201000` file: the same 12 DIDs (D100, 1E8B, F45A, D900, 1E69, 1FE8,
  1E12, 1E1F, F124, F18C, 1E85, 1E86). No new DIDs found.

## Important model-year addressing difference

- `L319_200400\TCM.exml.decrypted` (L319 MY05 automatic): 29-bit physical fixed,
  `srcId=0x20 targetId=0x18` -> candidate request `0x18DA18F1`, response
  `0x18DAF118`, 500 kbps.
- `L319_201000\TCM.exml.decrypted` (L319 MY10): 11-bit physical Normal,
  `0x7E9` / `0x7E1`, 500 kbps.

So the 29-bit TCM pair is the MY05-era match; a MY10+ TCM uses 11-bit. Confirm
on the 2007 vehicle by identity reply content before relying on either.

## Limits

- These are SDD diagnostic definition files, not TCM firmware. TCM firmware was
  not present in the extracted set (only TCM flash application UMF tools seen).
- MY10/MY12 DID list is not proven supported on the 2007 vehicle; read-only
  requests only, record NRCs.
- TCM fault names already in `TCM-SDD-DIDS-2026-12-23.md`; no additional fault
  catalogue found in these two EXML files.
