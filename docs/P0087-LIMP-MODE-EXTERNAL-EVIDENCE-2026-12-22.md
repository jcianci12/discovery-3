# P0087 / limp-mode external documentation review (2026-12-22)

## Question

Does Land Rover documentation explain the severity of the P0087 limp, and is
the severity evidence of a firmware bug?

## Sources checked

### Land Rover LR3/Discovery 3 Owner's Handbook

- Message center entry: **ENGINE SYSTEM FAULT** - "Engine management system
  registers a serious fault - reduced performance may be experienced. Avoid
  high speeds and consult your Land Rover Retailer."
- Separate message: **REDUCED ENGINE PERFORMANCE** (information message).
- EMS fault indicator (amber): "Illuminates when the engine management system
  registers a serious fault - reduced performance may be experienced."
- The handbook's **Limp-Home mode** subsection is under Automatic
  Transmission: transmission fault displays `F` and limited gears are
  available. The handbook does not call a fuel-pressure engine derate
  "limp home" or publish a P0087 torque/engine-speed ceiling.
- Source: Land Rover LR3 Owner's Handbook LRL 18 02 53 502 and online copies
  (`bee.mif.pg.gda.pl` copy; TOPIx documents LRL 21 02 53 502 / LRL 10 02 53 502).

### Workshop manual 303-14C Electronic Engine Controls - 2.7L Diesel

- Page 16 of 23 (workshop-manuals page 1708), **Fuel rail temperature
  sensor**: "The ECM monitors the fuel temperature constantly. If the fuel
  temperature exceeds 85°Celsius (185°F), the ECM invokes an engine 'derate'
  strategy. This reduces the amount of fuel delivered to the injectors in
  order to allow the fuel to cool. When this occurs, the driver may notice a
  loss of performance." It also describes the fuel cooler and cooling-fan
  strategy.
- Same page, after the fuel-temperature wiring/default description: "If the
  ECM registers an 'out of range' deviation between the pressure signal from
  the sensor and the pre-programmed 'set point' a fault is stored in the ECM
  memory. Depending on the extent of the deviation, the ECM will reduce the
  injection quantity, stop the engine immediately or prevent further engine
  starting."
- Page 19 of 23 (page 1711), **Fuel rail pressure control valve (PCV)**:
  ECM controls it by PWM 0-12 V using rail pressure, engine load, accelerator
  pedal position, engine temperature, and engine speed. "In the event of a
  total failure of the fuel rail pressure control valve, the engine will not
  start. In the event of a partial failure ... the ECM will activate the
  solenoid with the minimum duty cycle which results in the injection
  quantity being limited."
- Source: `workshop-manuals.com/landrover/lr3/303-14c_electronic_engine_controls-_2.7l_diesel/description_and_operation/`
  pages 1708 and 1711.

### Workshop manual 303-04C Fuel Charging And Controls - 2.7L

- High-pressure pump: up to 1600 bar continuous, short excursions to 1650 bar;
  pump speed 5/6 engine speed.
- VCV and PCV are variable-position valves that control delivery and rail
  pressure; PCV opens with no holding current after engine stop, releasing
  rail pressure.
- Source: `workshop-manuals.com/landrover/lr3/303-04c_fuel_charging_and_controls-_2.7l/description_and_operation/`
  page 6/9.

### Autologic LogiCall Q3 2016, Top Fix - Land Rover fuel pressure

- Lists P2290, P2292, P0192, P0087, P000E as common fuel-pressure faults.
- Symptoms: vehicle goes into limp home, suspension may drop, "Engine system
  fault" appears on the instrument cluster.
- Notes: "These codes can cause missing messages and miscommunication faults."
- Repair sequence: check LP pressure at Schrader valve (0.3-0.5 bar), filter
  contamination, replace filter, check rail pressure sensor/wiring, check
  VCV/PCV pins/wiring, then suspect HPFP/PCV/VCV.
- Source: `static.autologic.com/uploads/July/LogiCall%20Q3%2016%20compressed.pdf`.

### Field/forum reports (not OEM specifications)

- DISCO3.CO.UK, LandyZone, and Land Rover World threads repeatedly describe
  P0087/P2290 with "Engine system fault", sudden loss of power/limp, suspension
  lowering, transmission `F`, and loss-of-communication U-codes. Some reports
  note the engine stopped and restarted. Root causes reported include HPFP,
  VCV/PCV, fuel filter, LP pump, rail pressure sensor, injector leak-off, and
  wiring/battery in different cases. These are symptom patterns, not proof of
  a firmware defect.

## Comparison with firmware analysis (NNV505100, 2.7 TDV6)

- **Hot-fuel derate matches OEM documentation:** Workshop manual says >85°C
  invokes a fuel-delivery derate. Firmware map `0x867BB4` -> `0x7FA520` ->
  torque min-select -> `0x7FA920` produces a continuous torque cap
  (roughly 140-331 Nm depending on rpm at full hot). Live 2026-12-19 drive
  capture showed 100-114°C fuel temperature, so this documented derate could
  already be active before P0087.
- **P0087 reaction matches the manual's "depending on the extent of the
  deviation" language:** Firmware event `0x2B` sets reaction flags
  `0x7FBB00/01` -> `0x7FBD9B` -> `0x7FBD5C`; this selects a 4100-rpm
  candidate (`0x7FA774`/`0x7FA6CA`) and the calibrated fault curve `0x40D90C`
  (120 Nm at 1000-2250 rpm, 80 Nm near 3000 rpm, 300 Nm at very low rpm,
  zero at 4200 rpm), both reaching final torque request `0x7FA920` and
  requested quantity `0x7FA506`. This is a severe but explicit fail-safe
  strategy, not an obvious coding error.
- **PCV/VCV behaviour:** Manual says partial PCV failure limits injection
  quantity and total failure prevents starting. Firmware confirms valve
  paths and pressure-error control inputs; exact valve direction and any
  direct P0087-to-valve duty change remain unresolved statically.
- **Engine stop observed in the P0087 capture:** The manual explicitly allows
  "stop the engine immediately" depending on deviation extent. Firmware has
  not yet shown a direct P0087->zero-injection gate (`0x7FA7EC` zero gate
  had no proven P0087 edge); the stop could be physical rail-pressure
  collapse (114 MPa -> 28 MPa in the capture) or a separate stop/cut path
  still unmapped. Do not attribute it to a bug without proving that path.

## Verdict / thoughts

1. **The severity is documented, not anomalous by itself.** JLR's handbook
   says ENGINE SYSTEM FAULT means serious fault/reduced performance; the
   2.7L workshop manual explicitly states rail-pressure set-point deviation
   can reduce injection quantity, stop the engine, or prevent starting;
   fuel temperature above 85°C explicitly triggers a derate reducing fuel to
   the injectors. The firmware findings align with all three statements.
2. **The hard numbers are not published by JLR.** No owner/workshop text found
   states "P0087 gives 4100 rpm and 80-120 Nm"; those values come from this
   PCM's calibration/strategy (`0x40D90C`, `0x7FA774`). Their aggressiveness is
   a calibration judgment, but they are deliberate table/branch values.
3. **A bug would most likely be a false trigger, not the reaction itself.**
   Candidates to investigate are: rail pressure sensor/wiring bias producing
   false P0087; fuel-temperature sensor/wiring bias reading >85°C when fuel
   is not hot; or a calibration/software variant mismatch. If the pressure
   and temperature readings are genuine, the severe limp is the designed
   response.
4. **Suspension lowering and other U-codes are expected secondary effects.**
   Autologic notes these fuel-pressure codes can cause missing messages and
   miscommunication faults; multiple forum reports show the same cascade.
   Treat them as consequences of engine shutdown/limp, not separate root
   causes, unless independently stored before the engine event.
5. **What would separate bug from intended response:** a synchronized log at
   the fault showing actual rail pressure, desired rail pressure, rail pressure
   sensor raw/circuit, fuel temperature, VCV/PCV, and engine torque request vs
   delivery. If measured rail pressure is healthy while the PCM reports P0087,
   or fuel temp reads hot while physically cold, the fault is instrumentation;
   if rail pressure really collapses under load, the reaction is the designed
   fail-safe.

## Limits

- Online workshop-manual pages are third-party reproductions of JLR text;
  verify against original TOPIx/PDF if legal/technical certainty is needed.
- No official JLR document was found that labels the P0087 reaction a bug or
  publishes its exact torque/RPM values.
- Forum material is anecdotal and not an OEM specification.

## ZF 6HP26 behavior when engine torque/speed is invalid (2026-12-22)

- The ZF 6HP26 TCM/mechatronic has its own turbine speed sensor, output shaft speed sensor, transmission fluid-temperature sensor and selector position switch; it can still operate P/R/N/D and hydraulic solenoids.
- Land Rover workshop manual (307-01C / ZF 6HP26 description): the TCM requires engine torque, engine speed, pedal position, brake status, temperatures and ABS wheel speed over CAN. If the engine speed or torque messages are not received or are invalid, the TCM adopts electrical limp home with a fixed gear (3rd or 5th depending on application/gear; torque-converter lock-up disabled) and displays `F`/`TRANS. FAILSAFE`.
- ZF 6HP26 on-board diagnostic notes list CAN-engine monitoring: `P0725` engine speed signal, `P1719` engine torque signal, `P1797` CAN timeout EMS; missing required EMS messages for `0.500 s` or a torque/speed message value of `0xFFFF` are listed fault criteria (Jaguar 6HP26 document; Discovery 3 calibration timeout not independently verified).
- Consequence for the `F` + near-zero throttle symptom: the gearbox is still hydraulically usable in a fixed gear. The loss of throttle/power is from the PCM engine torque limit (P0087 reaction and/or hot-fuel derate), not because the ZF cannot move the car. The `F` is a consequence/companion of invalid or missing engine torque messages when the PCM is in severe fault/stall.
- Capture scan (`laneB\LUNA_CAN_ENGINEOFF_REPORT_20261222.md`): no confirmed engine-off/zero-RPM interval exists in the captures; `0x108CF1F0` keeps ~20 ms cadence through low-RPM windows, no sentinel or drop transition. `p0087-event-2026-12-19.csv.gz` is diagnostic-only. Synchronized full-bus capture across the `F`/U2023 event is still needed.
