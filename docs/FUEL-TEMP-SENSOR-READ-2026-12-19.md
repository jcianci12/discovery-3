# Discovery 3 fuel-temperature sensor and PCM read path (2026-12-19)

## Finding

SDD identifies a fuel-rail temperature signal from sensor connector C0184 pin 01 to PCM connector C2518 pin B2. SDD does not provide wire colour or a second sensor-terminal circuit in these connector records. It does not prove sensor element type, so NTC/PTC remains unconfirmed.

The SDD DTC is named **“Fuel temperature sensor A circuit high input.”** Its L319 MY05 mapping selects pinpoint PCM021, whose title is “SENSOR RANGE/PERFORMANCE - CIRCUIT VOLTAGE ABOVE THRESHOLD.” SDD gives no numeric threshold or detection timer.

## Evidence and circuit

- `C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files\Program Files\JLR\IDS\SPA\JLR5E\WORKING\L319MY07\ENG\dtc\PCM_P0183.xml`, lines 15–32: DTC 00183 name; DTC-to-pinpoint qualifier is `year="MY05" model="L319"` and step `PCM021`.
- `...\ENG\pinpoints\PCM021.xml`, lines 4, 25–31: high-voltage title and diagnostic scope. Lines 132–138 test signal short to ground at PCM Pin B2; lines 163–169 test signal short to power; lines 196–202 test open circuit between PCM Pin B2 and sensor Pin 01. Lines 67–70 check PCM and sensor connector latching; lines 102–109 inspect backed-out, damaged, or corroded pins.
- `...\ENG\connector\conn_bakerm_1143467822_PCM.xml`, lines 132–135 names circuit key `ckt_millsc_1140452756`; lines 164–169 identify PCM connector C2518; lines 249–251 map signal to B2. The pin XML leaves `color` and `ckt num` blank.
- `...\ENG\connector\conn_bakerm_1143549837_FRT.xml`, lines 24–36 names the same circuit key, sensor connector C0184, pin 01; colour and circuit number are blank.

The pinpoint procedure treats sensor, harness, connectors, and PCM as possible causes. Its test steps check the signal line, not sensor resistance or thermistor curve. The extracted records do not establish whether sensor return shares a ground with another sensor, how the harness routes, or whether the sensor is NTC or PTC. Do not infer these from unrelated connector diagrams.

### P0183 interpretation

The SDD title and pinpoint wording support “signal voltage above threshold”; an open signal path is included in the diagnostic fault list and open-circuit test. Therefore an unplugged sensor can plausibly set P0183, but SDD does not explicitly state the open-circuit voltage or the PCM threshold. Prior observed P0183 after unplugging is consistent, not proof of its electrical threshold.

## PCM value and scaling

SDD’s `Program Files\JLR\IDS\SDD\data\en\gradex\Snapshot\Fully Qualified DID Formatting.xml` includes DID `0x168E`, PCM 559. Lines 27463–27509 qualify it to module PCM, model L319, year MY05, type V6DIESEL; name it “Fuel rail temperature before FMEM substitution”; and set `dataSize=1`. The associated converter `...\Converters\CVT_N_FTOCEL_OFF_256M_RES_2.xml`, line 2, gives multiplier `1.111111`, offset `-144`; lines 4–5 specify integer input and °C output. Decode the single returned data byte `b` as approximately `b × 1.111111 − 144 °C`.

“Before FMEM substitution” labels this value as pre-substitution fuel-rail temperature. FMEM means Failure Mode Effects Management; the wording suggests a value prior to fault-management substitution. The XML does not define the substituted value or prove runtime behavior.

Do not confuse this with similarly named global snapshot entries. DID `0x12D5` “Fuel rail temperature” is qualified for L319 V6NA, not the MY05 V6DIESEL row (see Fully Qualified file around lines 17215 onward). DID `0x12D7` is likewise not established for this vehicle by the inspected qualified row; its early entries are qualified to other model/engine combinations (around lines 18623 onward). SDD snapshot formatting describes decode metadata; it does not prove that the PCM answers a live `22` request for these DIDs. No identified L319 MY05 qualified fuel-temperature sensor-voltage DID is established here.

## Read path and next-session probe

Known PCM addressing is request `0x18DA10F1`, response `0x18DAF110`; F188 returned `NNV505100` (recorded in `PCM-FUEL-LIVE-DIDS-2026-12-19.md`). On the vehicle, send UDS ReadDataByIdentifier:

| Request data | Expected positive payload | Status |
|---|---|---|
| `22 16 8E` | `62 16 8E <one byte>` | Exact SDD qualification for L319 MY05 V6DIESEL; live support untested |
| `22 12 D5` | If supported: `62 12 D5 <data>` | Not the MY05 diesel-qualified item; do not interpret as its sensor reading |
| `22 12 D7` | If supported: `62 12 D7 <data>` | Not confirmed qualified for this vehicle; do not assume temperature-voltage identity |

Log raw request/response, ignition/engine state, ambient temperature, soak time, RPM, coolant, battery voltage, and any NRC. A negative response or timeout means this DID is unavailable under those conditions; it does not negate SDD snapshot formatting. Use `22` only; do not write or clear DTCs.

Compare decoded `0x168E` after a cold soak (engine off long enough for fuel/engine temperatures to approach ambient) and at warm idle, with ambient and coolant readings. Expect cold-soak value to be plausible relative to ambient, then observe direction and rate of change during warm-up. Do not impose a numeric expected temperature or accept one implausible reading as sensor failure. Correlate with DTC status and wiring evidence.

## Workshop manual 303-14C evidence (fetched 2026-12-19)

Source: LR3/Discovery 3 Workshop Manual, 303-14C Electronic Engine Controls - 2.7L Diesel, Description and Operation (pages via workshop-manuals.com and the bee.mif.pg.gda.pl D3 manual mirror, file `303-14cDes_files/224185_manual_files/CAW9U934.htm`):

- The fuel rail temperature sensor is on the **low-pressure return line**. It is an **NTC** sensor, two wires to the ECM; the ECM has an internal voltage divider. Resistance falls as fuel temperature rises.
- The ECM monitors fuel temperature constantly. **If fuel temperature exceeds 85 C (185 F), the ECM invokes an engine derate strategy** that reduces fuel delivered to the injectors so the fuel cools. The driver may notice a loss of performance.
- If the sensor circuit fails (short/open/5V), a fault is recorded and the ECM uses a default value.
- The ECM controls the fuel rail pressure control valve (PCV) using: fuel rail pressure, engine load, accelerator pedal position, **engine temperature**, engine speed. Fuel temperature is not listed among the PCV inputs.
- Out-of-range deviation between rail pressure sensor signal and the pre-programmed setpoint stores a fault; the ECM then reduces injection quantity, stops the engine immediately, or prevents further starting.
- VCV description: the VCV spills unwanted fuel back to the tank/LP side to avoid pressurising unused fuel and **heating the fuel**.

## SDD pinpoint cross-check (L319MY07 ENG, extracted 2026-12-19)

- `PCM_P0087.xml` qualifier MY05 L319 -> pinpoint **PCM086** (title "ACTUATOR STUCK OPEN", fuel pump relay circuit). No fuel temperature steps.
- `PCM_P2290.xml` qualifier MY05 L319 -> pinpoint **PCM038** ("INJECTOR CONTROL PRESSURE TOO LOW", FPCV / fuel pressure control valve circuit). No fuel temperature steps. Note SDD shortdesc for P2290 reads "Injector control pressure too high."
- Only pinpoints mentioning the fuel rail temperature sensor are **PCM021-PCM024** (P0183 family).
- So SDD links fuel temperature only to P0183/PCM021; it does not link it to P0087/P2290.

## Live readings 2026-12-19

- Ignition on (first probe): raw 0xD4 = 212 -> 91.6 C.
- Engine running, coolant 63 C, IAT 36 C, idle 760 rpm: raw 0xD3 = 211 -> 90.4 C, stable for 12 s.
- DTC read `59 02 FF 00 87 00 28` = P0087 status 0x28 only. No P0183 stored.

This is **above the 85 C derate threshold**. Either the return-line fuel is genuinely hot or the sensor/circuit is biased high. It is not proven to set P0087, but a false high reading would keep the derate active and could skew fuel-quantity calculations.

## Possible influence on rail-pressure control - inference only

Fuel temperature can affect fuel density and delivered mass for a given metered volume. It is plausible that the PCM uses fuel temperature in fuel-mass or pressure-control compensation. The reviewed SDD evidence establishes a temperature signal and a snapshot label only; it does not show a control algorithm or prove that this input caused P0087/P2290. The prior unplug workaround is not a repair and could alter fallback behavior.

## Unknowns requiring vehicle evidence

- Whether live UDS DID `0x168E` answers on this exact PCM software/calibration.
- Actual decoded cold-soak and warm fuel temperatures, and any FMEM substituted value.
- Thermistor type, resistance curve, reference/return circuit, shared grounds, wire colours, and harness route.
- Electrical high threshold, debounce time, and P0183 setting conditions.
- Whether fuel temperature affects this PCM’s rail-pressure or injection control, and whether it correlates with the reported pressure faults.

**Safety:** Do not open common-rail high-pressure lines. Reconnect any tested sensor promptly; retain DTC and freeze-frame evidence before any requested clearing.

## 2026-12-21 SDD converter evidence for DID 0x168E (fuel rail temperature)

- Extracted from SDD 130 VMDK:
  - `Program Files\JLR\IDS\SPA\JLR5E\WORKING\LionV6D00\pids\PCM_NUM_168E_PID.xml` (same in L3162, L3XX) -> per-model qualifier:
    - L319 MY05 V6DIESEL: converter `CVT_N_FTOCEL_OFF_256M_RES_2.xml` = LinearConverter **multiplier=1.111111, offset=-144** (degC).
    - L320 MY06: same linear converter.
    - L316 MY07 / X250 MY08 / L319 MY10 / L316 MY11: converter `CVT_TEMP_F_TO_C_RES_2.xml` = MapConverter breakpoints (0->0, 254->123, 256->-125, 510->-1) degC.
  - No L319 MY07 entry exists in the PID file (SDD MY07 book `book_L319MY07.xml` has no 168E reference; PID comes from the LionV6D00 set).
- Therefore the formula used by our monitor (degC = raw*1.111111 - 144) is EXACTLY the SDD L319 MY05 converter. Linear gives: raw 0x6B(107)=-25.1 C, raw 0xBB(187)=63.8 C, raw 0xBD(189)=66.0 C.
- Owner's scan tool reported -41 C when our read was raw 0x6B=107. -41.1 = (107-144)*1.1111 (offset applied before the multiplier), which does not match either SDD converter for 0x168E. Needs the scanner's module/PID identity to resolve; candidate explanations: different converter (offset-before-scale), different DID, or generic OBD PID.
- Map converter (if applied) would give: raw 107 -> 51.8 C, raw 187 -> 90.6 C, raw 189 -> 91.5 C. Note the historical "around 90 C" reading matches raw 0xBB under the map converter, or raw ~0xD2 (210) under the linear one (as logged in the Dec-19 drive).
- New non-OEM sensor plugged 2026-12-21 11:03: DID 0x168E raw = **0xBD (189)** = the exact FMEM substitute constant DAT_00867F62. Strong indicator the PCM is substituting the fault default (circuit fault / out-of-range), not reading a real temperature. Old (sceptical) sensor read 0x6B (107).
- Scratch extracts: C:\Users\jcian\AppData\Local\Temp\opencode\sdd_pid168e\

## 2026-12-21 cold-soak test (engine not started today)
- Owner confirms engine not started today (cold soak, ambient ~20 C expected).
- Readings key-on engine-off via monitor tool (SDD linear scaling):
  - old/fitted sensor: 0x6B = -25.1 C (implausible; open-ish failure)
  - aftermarket "sceptical": 0xBB = 63.8 C (implausible)
  - non-OEM spare: 0xBD = 66.0 C = exact FMEM substitute constant (implausible)
- Conclusion: all three read invalid on cold soak; the non-OEM spare matches the PCM FMEM default byte exactly. Old sensor behaves open-circuit. Aftermarket units likely wrong NTC curve (or harness issues). OEM baseline still needed.
