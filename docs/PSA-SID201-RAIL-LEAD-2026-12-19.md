# PSA SID201 / Peugeot 407 2.7 HDi rail pressure identifier lead - 2026-12-19

## What the lead is

Peugeot 407 2.7 HDi (same Ford/PSA Lion V6 DT17 engine family) uses a Siemens
SID201 ECU (MPC563). The public reverse-engineering repository
`prototux/PSA-RE` documents the PSA SID201 diagnostic map.

Source paths in PSA-RE:
- `diag/AEE2004.full/CMM/SID201/ecu.yml`
- `diag/AEE2004.full/CMM/SID201/lids/87.yml`

## Identifier found

`ecu.yml`:
- protocol: KWP-PSA2000 over CAN-TP; PSA addressing request 0x6A8 / response
  0x688 (through gateway; different from JLR 18DA10F1 / 18DAF110).
- services: `0x11, 0x14, 0x17, 0x21, 0x27, 0x30, 0x31, 0x34, 0x3E, 0x81, 0x82`
- **service 0x21 = ReadDataByLocalIdentifier (KWP2000)**; LID 0x87 is the
  live-data record.

`lids/87.yml` - LID **0x87**, response data length **29 bytes**, kind "other",
access read. Key parameters (bits are 1-based byte.bit in the PSA YAML):

| LID 0x87 byte | Parameter | Factor / offset | Units |
|---|---|---|---|
| byte 23 | `DIESEL_PRESURE` (measured diesel pressure) | x 7.84 | bar |
| byte 27 | **`DIESEL_PRESSURE_REFERENCE_VALUE`** ("Consigne pression gazole" = desired rail pressure) | x 7.84 | bar |
| byte 22 | `DIESEL_TEMPERATURE` (alt reading) | -40 | C |
| byte 24 | `FUEL_PRESSURE_REGULATION_ELECTROVALVE_CONTROL` (FPCV/PCV duty) | x 0.39 | % |
| bytes 14-15 | `ENGINE_SPEED` | x 32 | rpm |
| byte 17 | `ENGINE_COOLANT_TEMPERATURE` | -40 | C |
| byte 18 | `BATTERY_VOLTAGE` | x 0.113 | V |
| bytes 2-3 | `DTC_CODE` mux selector | - | - |

`lids/87.yml` also has "alternatives" (other readings of the same bytes for
different SID201 variants). Byte 23 measured and byte 27 reference are both
x 7.84 bar full byte (0-255 -> 0-1999 bar), which fits rail pressure.

## Relevance to Discovery 3

Discovery 3 2.7 TDV6 uses Siemens SID201/SID204 (same MPC563 family) but JLR
diagnostics use ISO 14229 (UDS) DIDs. Whether the JLR PCM keeps the KWP2000
LID table (0x21) is untested. If it does, `21 87` should return
`61 87 <29 bytes>` with byte 23 = measured pressure and byte 27 = desired
pressure - both values the SDD DID list never gave us.

Test added to `C:\Users\jcian\lilygo-can-sniffer\scripts\probe_pcm_config.py`:
- sends read-only `21 <lid>` for LIDs 87, FE, 80, 82, A0, B0, C0, C3, C4,
  C5, C6, C7, C8, CA, CC, CF, D1 on 18DA10F1 / 18DAF110;
- for LID 87 positive response prints byte23*7.84 (measured bar),
  byte27*7.84 (desired bar), byte22-40 (C) and byte24*0.39 (PCV %).

If KWP 0x21 is rejected, the next step is matching the SID201 parameter list
to the JLR UDS DID space (e.g. probe UDS DID 0x0087, 0x2F01, etc.) or rely on
the SDD DID list we already confirmed (PCV 0x1297, VCV 0x1298, fuel temp
0x168E, rail PID 0x23) plus the flash dump for the internal setpoint map.
