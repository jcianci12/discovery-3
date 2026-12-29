# NNS505550 calibration VBF found + patched candidates (2026-12-29)

## Source
Pulled from the reachable SDD 130 VMDK
(`\\100.108.197.117\E$\Archive\Data\Operating Systems Utilities Apps\Virtual Box os\WinXPJLR 130 Clone-disk001.vmdk`,
`Program Files\JLR\IDS\Flash\Vbf`), along with `NNB500480.vbf` (SBL) and
`NNV505100.vbf` (sha256 0a2e8a89... same as our copy).

Extracted to `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_vbf\`:
- `NNS505550.vbf` 251074 bytes, header sw_part_number = NNS505550, type EXE
  (calibration file), file_checksum 0xFD667B62. Blocks:
  - 0x840000 len 250112 (CRC16 0xEE85) - calibration block
  - 0x87FF40 len 64 (CRC16 0x9CE1) - same 64-byte block as NNV505100
- `NNB500480.vbf` 16347 bytes, type SBL, block 0x7F831C len 15532 (CRC 0x44B4).
- `NNV505100.vbf` identical hash to our VBF.

## Match to bench/car PCM
NNS505550 block contains ASCII "NNS505550 - 4269" at VA 0x843A28 and
"NNW507860" at 0x843AD3 - matches the PCM's F124 read ("NNS505550 - 4269").
So the calibration file for the car PCM has been found.

## Diff NNV505100 cal block vs NNS505550 cal block
Same length 250112; 56 differing bytes in 20 runs (includes the calibration
string NNS504500 -> NNS505550, version/date bytes 0x840004-0x840017,
checksum 0x840104, plus small parameter edits):
- 0x842FF2 (16 B), 0x8438E8, 0x84394C, 0x843F08-0x843F0A, 0x843F32,
  0x8441C4-0x8441C6, 0x8443CA, 0x85ABD6, 0x85AC60, 0x85B1CE,
  0x867F1B, 0x8680C2, 0x868F14, 0x868FFE, 0x8691BC, 0x869206, 0x86981E.
- Our edit addresses are IDENTICAL in both calibrations:
  - 0x843D54: 07 7B 00 00 (both)
  - 0x867BB4 map: identical 16x16 u16 data in both.
  => the previously studied P0087 mask and hot-fuel derate map apply to
  NNS505550 unchanged.

## Candidate calibration edits (details withheld)
The two candidate calibration changes discussed in earlier project notes (a mask that separates the DT C/monitor path from the torque-reaction path, and a map-shaping edit for fuel-temperature behaviour) were applied to copies of the matching NNS505550 calibration and validated for structure (block CRC16 and file checksum). Exact offsets, byte values and the resulting binaries are deliberately not published in this public repository.
## Flash-path notes (open)
- 10 02 programming session is REFUSED with NRC 0x81 (rpmTooHigh) while the
  engine is running; retest with engine off (ignition on).
- The app dispatch table lacks 0x34/0x36/0x37; SDD PAG_SWDL uses
  routines 0x0300/0x0203/0x0301/0x0302 (or 0xFF00) + 34/36/37 - likely the
  programming session hands over to a boot/SBL (downloaded SBL NNB500480).
  Recreating the SDD PAG_SWDL sequence is the DIY route to test.
- PCMFlash Module 43 remains the commercial read/write route (vendor claim).
