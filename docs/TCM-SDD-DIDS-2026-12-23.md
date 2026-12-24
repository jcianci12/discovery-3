# TCM SDD definition extraction and read-only DIDs (2026-12-23)

## Source and method

Extracted from the archived SDD 130 VMDK on j-server (`E:\Archive\Data\Operating
Systems Utilities Apps\Virtual Box os\WinXPJLR 130 Clone-disk001.vmdk`) with
7-Zip on j-server, then copied locally. Local working folder:
`C:\Users\jcian\AppData\Local\Temp\opencode\d3pids\`.

Files extracted:

- `TCM.exml` (L319_200400) and `MDX_TCM.exml` (L319_201000) - encrypted; decrypted
  with `discovery-3/decrypt_exml.py`.
- `P_X3_TCMZF_CAN_1.xml` (Common TCM recommendations; ZF CAN fault symptom map).
- `TCM.xml` (L319_MY12_00 TCM recommendations; symptom-map DTC table).

## Verified TCM diagnostic addressing

`TCM.exml.decrypted` (L319 MY05 automatic) declares 29-bit VERONA physical
addressing `srcId="0x20" targetId="0x18"`. With the PCM pattern (`targetId=0x10`
-> request `0x18DA10F1`, response `0x18DAF110`), the TCM pair remains
`0x18DA18F1` request / `0x18DAF118` response. Confirm on vehicle with identity
read before trusting the reply content.

## TCM live-data DIDs (MDX_TCM.exml.decrypted, 2010 MY file)

**2007 vehicle note:** this list came from the L319_201000 (MY10) file. The
MY05/2007 file has F191 + 1FE9 instead of F45A + 1E69; see
[TCM-SDD-EXTRA-2026-12-23.md](TCM-SDD-EXTRA-2026-12-23.md).

All defined as service `22`, sessions `01` (default) and `03` (extended).

| DID | Name | Bytes |
|---|---|---:|
| `0xD100` | ECU Operating States | 1 |
| `0x1E8B` | Transmission Turbine Shaft Torque | 2 |
| `0xF45A` | Relative Accelerator Pedal Position | 1 |
| `0xD900` | Reported Accelerator Pedal Position For Transmission | 1 |
| `0x1E69` | Transmission Oil Temperature | 1 |
| `0x1FE8` | Transmission Oil Temperature | 1 |
| `0x1E12` | Gear Commanded | 1 |
| `0x1E1F` | Transmission Gear Engaged | 1 |
| `0xF124` | ECU Calibration Number | 24 |
| `0xF18C` | Serial Number | 16 |
| `0x1E85` | Clutch Filling Pressures | 10 |
| `0x1E86` | Clutch Filling Pressure Counters | 10 |

Other TCM-named snapshot definitions exist in SDD snapshot XML (`D9E0` current
engine torque, `DD8C` engine speed, `DD8D` crankshaft torque, `D902` ABS flags)
but are snapshot rather than proven live-read definitions. Try only read-only
`22` requests and record NRCs; do not assume support on this 2007 vehicle.

## Existing 0x18DA1CF1 -> NNV502670 responder

The earlier responder at request `0x18DA1CF1` (F188 = `NNV502670`) sits at SDD
target `0x1C`, which is the **ATCM (All Terrain Control Module)** in the L319
MY05 EXML. TCCM is a separate module at target `0x19` (`0x18DA19F1` /
`0x18DAF119`). Public firmware lists label `NNV502670 = 5H22-14D024-AA`
"Transfer Case", so confirm the module name live rather than assuming. The
`uds/uds_module.py` presets include `atcm` and `tccm` (see
[available systems](L319-SDD-AVAILABLE-SYSTEMS-2026-12-24.md)).

## TCM fault references

The L319_MY12 TCM symptom file contains DTC entries including P0725 (engine
speed), U0001, U0100 (lost communication with ECM), U0121 (lost comm with ABS),
U0401 (invalid data received from ECM). This supports checking TCM DTCs after a
fault event: U0401/U0100 class points to engine-data/CAN input problem; P07xx
class points to transmission-internal faults.

## Safe use

Stationary, read-only. Start with `22 F188` and `22 F113` identity, then DTC
`19 02 FF` and snapshot reads (`19 03`, `19 04`, `19 06` where supported) as
described in the car checklist. Use `uds/uds_module.py`, which only sends `22`
and `19 02` requests currently; adding snapshot services requires review.

## Not established

- Whether all listed DIDs are supported by the 2007 vehicle TCM.
- Whether the 29-bit target 0x18 address is live-verified on this vehicle.
- TCM firmware (not present in SDD; only flash application UMF files were seen).
