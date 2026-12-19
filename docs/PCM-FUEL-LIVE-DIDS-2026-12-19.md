# Discovery 3 PCM fuel live-data DIDs from SDD (2026-12-19)

## Why

The PCM UDS scan of DID ranges `3B00-3BFF`, `2B00-2BFF`, `F400-F4FF` found
nothing for VCV %, PCV %, desired rail pressure. The live-data values are
instead stored in the SDD "snapshot DID formatting" XML, which maps PCM
`DID xxxx` to parameter name, byte mask and converter (scaling). That XML is
inside the SDD 130 VMDK at:

```
Program Files\JLR\IDS\SDD\data\en\gradex\Snapshot\Unqualified DID Formatting.xml
Program Files\JLR\IDS\SDD\data\en\gradex\Snapshot\Module Qualified DID Formatting.xml
Program Files\JLR\IDS\SDD\data\en\gradex\Snapshot\Fully Qualified DID Formatting.xml
```

Converters are at `Program Files\JLR\IDS\SDD\data\en\gradex\Converters\`.

Extract any of these with 7-Zip straight from the VMDK (no mount needed):

```powershell
& "C:\Program Files\7-Zip\7z.exe" x "\\100.108.197.117\E$\Archive\Data\Operating Systems Utilities Apps\Virtual Box os\WinXPJLR 130 Clone-disk001.vmdk" "-oC:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files" -y "Program Files\JLR\IDS\SDD\data\en\gradex\Snapshot\Unqualified DID Formatting.xml"
```

## Applicability trace to Discovery 3 (checked 2026-12-19)

Question: do these snapshot DID definitions actually apply to the L319 2.7 TDV6 PCM?

SDD resolves snapshot DID formatting in three tiers (each file is in
`SDD\data\en\gradex\Snapshot\`):
1. `Fully Qualified DID Formatting.xml` - DID + module + model + year + type expressions
2. `Module Qualified DID Formatting.xml` - DID + module
3. `Unqualified DID Formatting.xml` - DID only (fallback default)

Checked result:
- `0x03C2`, `0x03C3`, `0x03DC`, `0xF423`, `0x1297`, `0x1298` appear ONLY in the Unqualified list. Zero hits in Module Qualified or Fully Qualified.
- DIDs SDD actually qualifies for L319 V6DIESEL PCM are a short list only: MY05 `0x1126` time since start, `0x1294` swirl valve actuator, `0x168E` fuel rail temperature before FMEM; MY10/MY12 add baro, oil level, MAF, requested fuel mass, distance/time items. No fuel-pressure/valve-duty DIDs.
- The PCM diesel MDX (decrypted `Xml\L319_200400\MDX_PCM_D.exml`, `L319_201000\MDX_PCM_D.exml`) defines only 14 service-22 readable DIDs: D100, 0396, 0500, 03FE, D910, D911, D912, DE10, D91E, DE11, F405, 0416, C124, 128D. None of the fuel candidates.
- Earlier on-car 22 scans covered 3B00-3BFF, 2B00-2BFF, F400-F4FF only, so 03xx/12xx were never tested. F405 returned unsupported on the car despite the MDX listing it, so the XML does not predict the PCM's actual DID surface.

Conclusion: NOT confirmed for the Discovery 3. The XML is SDD's global
snapshot-record decode table (DID -> name, mask, scaling); it says "if a
snapshot record carries DID 0x03C2, decode it as VCV duty cycle", not "the
L319 diesel PCM carries DID 0x03C2". The DIDs are plausible (they match Bosch
diesel pump control names) but need car confirmation:
- `probe_pcm_fuel_dids.py` (22 read) for live use, and
- UDS `19 04` snapshot read after P0087 sets, to see which DID keys the PCM
  actually stores at the fault.

## Car confirmation 2026-12-19 (ignition on, engine off)

Probed `22` on `0x18DA10F1` with the LilyGO at COM27:

| DID | Result | Decode |
|---|---|---|
| `0x1297` Pressure control valve | OK `26 93` | raw*100/65535 = 15.1% PCV |
| `0x1298` Volume control valve | OK `43 21` | raw*100/65535 = 26.2% VCV |
| `0x168E` Fuel rail temperature before FMEM | OK `D4` | 212*1.111111-144 = 91.6 C |
| `0x1412` Requested fuel mass (volume) | OK `00 00` | raw (engine off) |
| `0x1294` Swirl valve actuator | OK `0A` | 10% |
| `0x1126` Time since start | OK `00 2E` | 46 |
| `0x12BF` Driver requested torque | OK `74 F9` | converter not checked yet |
| `0x03C2`, `0x03C3`, `0x03DC`, `0xF423` | `7F 22 31` | not supported |
| `0x0376`, `0x0377`, `0x1670`, `0x12D4`, `0x0324`, `0x041F`, `0xF40A`, `0x12D5`, `0x12D3`, `0x1228`, `0x12CE`, `0x12D6`, `0x12DF`, `0x12E0`, `0x196C` | `7F 22 31` | not supported |

Mode 01 PID support on PCM: PID 0x00 bitmap `98 3B 00 11`
(0x01, 0x04, 0x05, 0x0B, 0x0C, 0x0D, 0x0F, 0x10, 0x14, 0x18);
PID 0x20 bitmap `A0 00 00 01` (0x21, 0x23, 0x40);
PID 0x40 bitmap `40 00 00 00`. PID 0x23 = rail gauge pressure (10 kPa/bit).

Result: VCV %, PCV % and fuel temperature are now live. Desired rail
pressure DID still unknown (not in these lists and not standard Mode 01).
Candidates left: Siemens-proprietary DID, or code/DID search in matching
firmware.

## Candidate DIDs (to verify on the car)

Read with UDS service `22 <hi> <lo>` on PCM request `0x18DA10F1`, response
`0x18DAF110`. Positive response: `62 <hi> <lo> <data>`.

| DID | Parameter (SDD name) | Bytes | Converter multiplier | Candidate decode |
|---|---|---|---|---|
| `0x03C2` | Fuel volume control valve duty cycle | 1 | 0.39215686274509803 | `raw * 100 / 255` = VCV % |
| `0x03C3` | Fuel pressure relief control valve duty cycle | 1 | 0.39215686274509803 | `raw * 100 / 255` = PCV % |
| `0x1297` | Pressure control valve | 2 | 0.0015259021896696422 | `raw * 100 / 65535` = PCV % |
| `0x1298` | Volume control valve | 2 | 0.0015259021896696422 | `raw * 100 / 65535` = VCV % |
| `0x03DC` | Fuel rail pressure - Desired | 2 | 10 | scale TBC; raw only until validated |
| `0xF423` | Fuel rail pressure | 2 | 10 | scale TBC; raw only until validated |
| `0x12D3` | Fuel rail pressure (L319 MY10 V6NA only in Fully Qualified) | 2 | 0.0152587890625 | likely not our diesel |
| `0x1670` | Fuel rail pressure sensor | 2 | 7.8125 | 7.8125 Pa/bit (full scale 512 kPa) |
| `0x0376` | Fuel rail pressure - Low range sensor | 2 | 0.004887585532746823 | V, ~0-5 V |
| `0x0377` | Fuel rail pressure sensor - High range sensor | 2 | 0.004887585532746823 | V, ~0-5 V |
| `0x12D4` | Fuel rail pressure sensor voltage | 2 | 0.0048828125 | V (10-bit left-justified) |
| `0x0324` | Fuel rail pressure sensor | 2 | CV_VOLTAGE_3 | counts |
| `0x041F` | Fuel pump control b (low pressure) - Desired | 1 | 3 | raw |

Notes:
- Only the two 1-byte duty-cycle DIDs (`03C2`, `03C3`) and the two 2-byte
  valve DIDs (`1297`, `1298`) have a decode we trust from the converter file.
- The rail pressure converters disagree with a 16-bit 0-1650 bar range
  (`RES_10` x 65535 = 655350; `0.015258` x 65535 = 1000). Do not pick a unit
  until the car confirms it: at idle the known rail pressure is ~24,800 kPa
  (248 bar) and the logger also reads Mode 01 PID 0x23 (10 kPa/bit).
- The DIDs come from the *unqualified* snapshot DID list; the fully qualified
  list only tags a few of these for L319 V6NA. Treat the list as candidates
  until the PCM answers `62` and not `7F 22 31`.

## Probe script

`C:\Users\jcian\lilygo-can-sniffer\scripts\probe_pcm_fuel_dids.py`

```powershell
python C:\Users\jcian\lilygo-can-sniffer\scripts\probe_pcm_fuel_dids.py COM27
python C:\Users\jcian\lilygo-can-sniffer\scripts\probe_pcm_fuel_dids.py COM27 --extended
```

Sends `22` for each candidate in default session, then (with `--extended`)
after `10 03`. Prints positive bytes with candidate decode, or the negative
response code (`7F 22 31` = requestOutOfRange, `7F 22 11` = service not
supported, `7F 22 22` = conditions not correct).

## Rolling logger integration

`rolling_capture.py --poll-fuel <seconds>` cycles the six DIDs
(`03C2 03C3 03DC F423 1297 1298`) one per tick on `18DA10F1`, and the TUI
shows VCV %, PCV %, rail desired raw and rail measured raw. Raw response
frames are saved in the CSV.

Arm command (COM port and pins as before):

```powershell
python C:\Users\jcian\lilygo-can-sniffer\scripts\rolling_capture.py --port COM27 --speed 500 --pins 27,26 --tui --poll-pcm 1.5 --poll-live 0.5 --poll-fuel 0.25
```

## Snapshot route (next step after a P0087)

The same DID names are used to decode the PCM DTC snapshot (freeze frame).
UDS `19 04 <DTC 3 bytes> <record>` on `18DA10F1` may return the DID values
recorded at the moment P0087 set. If it does, the snapshot will give VCV %,
PCV %, rail pressure desired and measured at the fault without a live driver.
Not tested yet: adapter was disconnected after this analysis.
