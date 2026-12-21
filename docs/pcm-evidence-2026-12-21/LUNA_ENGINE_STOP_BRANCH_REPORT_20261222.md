# Engine-stop / fuel-cut branch trace — 2026-12-22
- Scope: offline, read-only static analysis; image SHA-256 verified `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- P0087/P2290 event `0x2B` reaches reaction flag `0x7FBD5C`; verified consumers select torque and RPM-limit candidates, which reach final torque request `0x7FA920`.
- `0x7FA920` feeds requested injection-quantity calculation `FUN_00432910`, which stores `0x7FA506`; this is request-domain evidence, not injector actuation or delivered fuel.
- Quantity zero gate: `0x7FA7EC` states `0`/`0x40` force `0x7FA506=0`; writer `FUN_00417394` conditions show no direct P0087/P2290 reaction input.
- Reviewed evidence does not establish a P0087/P2290 branch that disables injector drivers, cuts fuel-pump relay, or commands engine shutdown; endpoint/channel mapping remains incomplete.
- Relay circuit evidence identifies PCM connector A/J4 to fusebox pin 19, but does not prove software ownership, command logic, or fault-triggered cutoff.
- Sensor alternate path `FUN_0045A7F8` substitutes/updates measured-pressure state `0x7FA4AE` using phase-dependent inputs; no proven link from this FMEM behavior to shutdown or injector disable.
- Therefore firmware evidence supports torque/request reduction candidates, not a proven shutdown or hard fuel-cut command; indirect effects and unresolved output paths remain possible.
- Evidence: `LUNA_P0087_CASCADE_REPORT2B_20261221.md`, `LUNA_FUELSUPPLY_DELIVERY_REPORT2_20261221.md`, `LUNA_SENSOR_REPORT2_20261221.md`, `FMEM-P0087-REACTION-TRACE-2026-12-20.md`.
