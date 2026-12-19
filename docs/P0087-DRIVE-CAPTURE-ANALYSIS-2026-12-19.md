# P0087 drive capture analysis - 2026-12-19 15:47-15:59

Source files in `C:\Users\jcian\lilygo-can-sniffer\captures\rolling\`:
`rolling_20261219-154729_1.csv`, `154813_2`, `155235_1`, `155346_2`,
`155445_3`, `155602_4`, `155646_5`, `155741_6`, `155855_7`.

The first capture (154729) and most later ones auto-triggered on the stored
P0087 DTC frame (`18DAF110`, poll `19 02 FF`). `155855_7` was manual Enter at
the trip. Logger polls were starved by all-frame serial output, so only 2-5
samples of each DID per 75 s window were captured.

## Polled values (all timestamps 2026-12-19)

### Fuel temperature DID 0x168E (raw*1.111111-144 C)

| Time | Raw | C |
|---|---|---|
| 15:47:39 - 15:54:41 (idle) | 0xD3 (211) | 90.4 (constant) |
| 15:55:06 | - | 93.8 |
| 15:56:03 | - | 102.7 |
| 15:57:07 | - | 104.9 |
| 15:57:37 | - | 106.0 |
| 15:58:11 | 0xDC (220) | 100.4 |
| 15:58:40 | 0xE3 (227) | 108.2 |

Fuel temperature was above the 85 C workshop-manual derate threshold the whole
time and reached ~108 C at the trip.

### VCV DID 0x1298 / PCV DID 0x1297

- Idle VCV 26.1-26.3 %, PCV 13.3-13.7 %.
- 15:55:27-42 (rpm 2245): PCV 19.7-25.8 %, VCV ~26.3 %.
- 15:58:10-20 (~2190-2320 rpm): PCV 25.4 %, VCV 32.1 %.
- After trip (15:58:45-50): VCV dropped to 19.0 %, PCV 16.5 %.

### Rail pressure Mode 01 PID 0x23 (raw*10 kPa; shown here in MPa)

- Idle: 22.6-26.1 MPa (226-261 bar).
- 15:54:30-50: 47.3-62.6 MPa (473-626 bar).
- 15:55:32: 91.0 MPa; 15:56:26: 87.5 MPa; 15:57:04: 82.5 MPa;
  15:58:21: 88.9 MPa.

### RPM PID 0x0C

- Idle 752-770 rpm. Load samples: 1151 (15:54:16), 2245 (15:55:35),
  1600 (15:56:37), 1436 (15:57:18), 2191-2323 (15:58:12-15),
  then 753 by 15:58:39.

### P0087 DTC status (UDS 59 02 FF 00 87 00 <status>)

- Status `0x28` (stored/confirmed, test not failed this cycle) from
  15:47:29 to 15:57:41 (21 polls).
- Status `0x2F` (test failed this operation cycle) at 15:58:59 and 15:59:09.

## Reading

The fault became active around 15:58:59, just after the loaded run
(2190-2320 rpm at 15:58:12-21 with VCV 32.1 %, PCV 25.4 %, rail 88.9 MPa and
fuel temperature 100-108 C). Fuel temp was already above 85 C at cold-ish
idle and climbed to 108 C during the drive.

Not proven whether the hot reading is real or a biased sensor/circuit; the
rise during driving suggests the sensor is responding, not stuck at a
substitute value. Cold-soak read of 0x168E before the next start (expect
near ambient) will separate sensor bias from real hot fuel.

Two candidate links, both to confirm:
1. PCM >85 C fuel temperature derate strategy reduces injected fuel.
2. Hot/low-viscosity fuel or vapour in the LP return/feed may reduce HPFP
   delivery at load; VCV 32 % and PCV 25 % show the controller was working.

## Second drive, diag-only dense capture (16:05:24 - 16:06:59)

Files: `rolling_20261219-160624_1.csv` (trigger 16:06:24.646 on DTC status 0x2F),
`rolling_20261219-160641_2.csv`. Sampling ~0.6 s per signal (120 samples/75 s).

Timeline around the trip (seconds relative to first `P0087` status `0x2F`):

| Rel s | RPM | VCV % | PCV % | Rail MPa | Fuel C | Note |
|---|---|---|---|---|---|---|
| -34 | 776 | 26.7 | 13.9 | 24 | 104.9 | idle |
| -23.4 | 1230 | 26.6 | 14.8 | 28.8 | 103.8 | pull starts |
| -18.4 | 1625 | 26.7 | 18.9 | 46.6 | 102.7 | load |
| -12.8 | 1621 | 26.8 | 20.5 | 54.1 | 104.9 | load |
| -4.0 | 1590 | 28.7 | 24.1 | 74.7 | 107.1 | VCV starts climbing |
| -2.8 | 1677 | 35.6 | 24.8 | 86.1 | 108.2 | |
| -2.2 | 1743 | 38.5 | 24.9 | 89.6 | 108.2 | |
| -1.6 | 1850 | 52.6 | 27.3 | 99.3 | 109.3 | VCV jump |
| -0.9 | 1944 | 57.3 | 27.9 | 109.3 | 109.3 | VCV peak |
| -0.3 | 2079 | 57.3 | 28.1 | ~110 | 109.3 | |
| 0.0 | - | - | - | 114.1 | - | **DTC status 0x2F first seen** |
| +0.4 | 2745 | 51.7 | 28.1 | 104.5 | 111.6 | rpm spike, rail already falling |
| +1.0 | 2020 | 29.3 | 23.5 | 75.2 | 111.6 | |
| +1.6 | 1609 | 29.1 | 20.0 | 42.0 | 112.7 | |
| +2.9 | 1105 | 19.7 | 16.5 | 35.9 | 112.7 | |
| +4.1 | 744 | 17.9 | 16.5 | 28.1 | 112.7 | |
| +4.7 | 744 | 0.0 | 0.0 | 28.1 | 112.7 | VCV/PCV read 0 |
| +4.0 (file 2) | 0 | 40.0 | 18.4 | 0.63 | 109.3 | engine stopped; DTC status 0x6C |
| +8.8 (file 2) | 841 | 27.9 | 15.2 | 27.2 | 109.3 | restarted, idle |

Result: the VCV rose from 26.7 % to 52.6-57.3 % in the 2 s before the P0087
active status, with PCV rising to 28.1 % and rail peaking at 114 MPa then
collapsing to 28 MPa as RPM fell. This matches the historical report of VCV
climbing ~40-50 % under load at the fault. The earlier 32 % sample was a
sampling hole. Fuel temperature was 109-114 C (above the 85 C derate limit)
throughout. The engine then stopped and was restarted.

## Logging fix for next run

Serial output of all broadcast frames starves the UDS 22 responses
(115200 baud). For dense DID logging, start the logger with the serial
filter on `diag` only (no broadcast frames) or raise the serial baud. The
current logger has no switch for that yet.

Published diary post (2026-12-19): https://www.tekonline.com.au/discovery-3-p0087-diary-rail-pressure-fault-without-p2290/ (post ID 3735).

