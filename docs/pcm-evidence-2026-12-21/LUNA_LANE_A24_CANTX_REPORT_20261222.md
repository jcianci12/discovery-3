# Lane A24: PCM CAN TX and peripheral map

## Scope and integrity

- Offline, static, read-only review only. No PCM, vehicle, network, or email access.
- Image: `NNV505100.bin`, load base `0x80000`, length `0x7FFF80`.
- Expected SHA-256: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- Reviewed existing CAN-TX, torque-firmware, output, ECU-diagnostic, and invalid/no-bus reports; no duplicate ID/MMIO scans were run.

## Verified

- Firmware build string identifies `ERCOSEK V4.1.16 MPC555 (c)ETAS Nov 21 2001`; MPC555 is the processor family stated by the image itself.
- Existing structural search records repeated startup register accesses in `0x70000000` and `0x70006000` windows, plus low-level accesses near `0xFF000000`. These addresses are not attributed to specific devices.
- The `0xFF000000` byte store near `0x9C990`/`0x9CB50` and later writes into `0x7000xxxx` do not establish a CAN peripheral.
- Existing ID searches found no useful encodings for candidate CAN IDs. No verified CAN message object table, periodic TX scheduler, queue, payload packer, TX interrupt, or send routine was identified.
- Torque/RPM RAM references exist, but no demonstrated path serializes them into a CAN payload.
- `0x108CF1F0` remains a DBC/capture candidate: DLC 8, 20 ms; bytes 5–6 are an RPM candidate (`/64`), byte 4 is an unscaled load candidate. Neither field is linked to firmware RAM.

## Limits and conclusion

- Static evidence does not classify `0x70000000`, `0x70006000`, or `0xFF000000` as TouCAN, QADC, SIU, or another specific block.
- The build string supports MPC555-family identification only; it does not reveal board-level external devices, bus-controller mapping, or whether CAN TX is present in this image.
- No evidence proves CAN is absent or offloaded. Existing scan coverage is non-discovery, not proof of absence.
- No firmware basis yet distinguishes invalid torque content from missing frames in the U2023 discussion. The upskill note's general fault categories are not image-specific evidence.

## Evidence paths

- `laneB\LUNA_CAN_TX_DEEP_REPORT_20261222.md`
- `laneB\LUNA_CAN_TORQUE_FW_REPORT_20261222.md`
- `laneB\LUNA_CAN_OUTPUTS_REPORT_20261221.md`
- `laneB\LUNA_ECU_EXPLORE_DIAG_REPORT_20261222.md`
- `laneB\can_structural_scan.py`, `laneB\can_torque_scan.py`
- `docs\CAN-ECU-INVALID-NO-BUS-UPSKILL-2026-12-22.md` in the Discovery 3 docs folder

## Next static step

Use exact processor/board integration documentation or matching SDD engineering metadata to identify the SoC/external map. Then correlate each candidate MMIO sequence with documented registers and trace controller initialization, message buffers, periodic callers, and torque-source dataflow. Do not label a block CAN until the register layout and accesses agree.
