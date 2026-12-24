# TCM SDD extraction: 2007 / MY05 and later files (2026-12-23)

## Why this file matters

The vehicle is a 2007 L319. The SDD data uses the MY05 publication for it
(`L319_200400` EXML and `L319_MY05_00` SPA), not the MY10/MY12 files. Use the
2007 list below first; earlier `TCM-SDD-DIDS-2026-12-23.md` DIDs came from the
MY10 `MDX_TCM.exml`.

## L319_200400 (MY05 / 2007) TCM live DIDs

Source: `Xml\L319_200400\MDX_TCM.exml` (19,560 bytes), decrypted locally with
`decrypt_exml.py`. All listed as service `22`, sessions `01` and `03`.

| DID | Name | Bytes |
|---|---|---:|
| `0xD100` | ECU Operating States | 1 |
| `0xF191` | Hardware number | 24 |
| `0x1FE9` | TCM internal module temperature | 1 |
| `0x1E8B` | Transmission Turbine Shaft Torque | 2 |
| `0xD900` | Reported Accelerator Pedal Position For Transmission | 1 |
| `0x1FE8` | Transmission Oil Temperature | 1 |
| `0x1E12` | Gear Commanded | 1 |
| `0x1E1F` | Transmission Gear Engaged | 1 |
| `0xF124` | ECU Calibration Number | 24 |
| `0xF18C` | Serial Number | 16 |
| `0x1E85` | Clutch Filling Pressures | 10 |
| `0x1E86` | Clutch Filling Pressure Counters | 10 |

Differences from the MY10 list: MY05 adds `0xF191` and `0x1FE9`; MY10 adds
`0xF45A` and `0x1E69`. Both contain the rest.

## L319_200400 TCM addressing

`TCM.exml.decrypted` (L319 MY05 automatic): 29-bit physical fixed,
`srcId=0x20 targetId=0x18` -> request `0x18DA18F1`, response `0x18DAF118`,
500 kbps. Later MY10 entry uses 11-bit Normal `0x7E9`/`0x7E1`; not applicable
to this 2007 file.

## MY05 transmission DTC set

`L319_MY05_00\spa\recommendations\L319_MY05_00_SPA.xml` (9.5 MB) contains 4,641
`VDATA-DTC` entries; 1,004 carry `moduleId="TCM"`. Unique TCM DTC ids in that
file:

P0561 P0562 P0563 P0601 P0605 P0613 P062F P0642 P0643 P0657 P0658 P0659 P0668
P0669 P0705 P0710 P0711 P0712 P0713 P0716 P0717 P0720 P0721 P0740 P0741 P0748
P0751 P0752 P0753 P0778 P0798 P0938 P0960 P0962 P0963 P0964 P0966 P0967 P0968
P0970 P0971 P2716 P2718 P2720 P2721 P2725 P2727 P2729 P2730 P2759 P2761 P2762
P2763 P2764 U0001 U0100 U0102 U0122 U0126 U0128 U0138 U0155

Compared with the MY12 TCM symptom file (which listed U0401): MY05 TCM set has
U0100 (ECM), U0102 (transfer case), U0122/U0126/U0128/U0138/U0155 and U0001
but U0401 was not in the extracted MY05 TCM `VDATA-DTC` set. After an event,
read `19 02 FF` and look for these first.

## ATCM (All Terrain Control Module) MY05 DIDs (for reference)

`L319_200400\MDX_ATCM.exml.decrypted`: D100 ECU Operating States; 2A31-2A35
time in terrain modes 1-5 (4 bytes each); 2A36-2A3A distance in modes 1-5 (3
bytes each). Service 22, sessions 01/03. Use only if a transfer-case read is
needed; the earlier 0x18DA1CF1 -> NNV502670 responder targets ATCM (0x1C), while
TCCM is separate at target 0x19 (see L319-SDD-AVAILABLE-SYSTEMS-2026-12-24.md).

## Limits

- SDD files define diagnostic read requests, not TCM firmware. No TCM firmware
  was present in the extracted set.
- The 2007 vehicle may still reject individual DIDs; record NRCs, do not assume.
- SDD snapshot DID formatting XML also contains TCM snapshot fields (for
  example D9E0/DD8C/DD8D); these are snapshot-only definitions unless live reads
  confirm them.
