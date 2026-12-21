# ZF 6HP26 inputs, CAN monitors and map availability (2026-12-22)

Research note for the Discovery 3/L319 2.7 TDV6 ZF 6HP26 (Bosch GS19.04
M-shift / ZF Gen2). Offline research; no vehicle or TCM writes.

## What the ZF 6HP26 TCM reads

### Internal (mechatronic sensors, no CAN needed)

- **Turbine/input shaft speed** (Hall sensor in mechatronic block): converter
  slip, internal clutch slip, shift overlap control. Land Rover 307-01C and
  ZF 6HP26 training/description PDFs. 🍒
- **Output shaft speed** (Hall sensor): shift scheduling and slip plausibility. 🍒
- **Transmission fluid temperature** (sensor in mechatronic block): warm-up and
  cooling strategy; default value if failed. 🍒
- **Selector position/range switch** and CommandShift/sport switch: P/R/N/D and
  manual selection; manual lever sensor F125 on ZF diagrams. 🍒
- **TCM substrate/processor temperature** (ZF onboard diagnostics): if too hot
  the TCM logs a fault and shuts down into mechanical limp home. 🍒

### External over high-speed CAN

Land Rover 307-01C / ZF 6HP26 Description and Operation lists these required
inputs: engine torque (flywheel/indicated torque), engine speed, accelerator
pedal position, brake pedal status, engine coolant temperature, engine oil
temperature, transmission fluid temperature (internal), ABS wheel speeds, and
steering angle/other vehicle systems. ZF 6HP26 OBD document lists TCM inputs
including transmission input/output speed, throttle position, gear selector,
engine torque, engine speed, transmission fluid temp, brake status, engine oil
temp, coolant temp and ABS wheel speed. 🍒

Blackbox Solutions' Discovery 3 TCM diagnostic listing names live TCM values
including **Current Engine Torque (Nm), Engine Speed (RPM), Absolute Throttle
Position (%), Transmission Output Shaft Speed (RPM), Turbine Speed (RPM),
Transmission Oil Temperature (°C)** and solenoid states. These are useful
watch values if we can get a TCM-capable scan tool/bench connection. 🍒

### Relevant TCM CAN fault monitors (ZF 6HP26 OBD doc, Jaguar 2003-2004 MY)

- `P0725` engine speed signal: bit/stuff/CRC/form error, engine speed = `0xFFFF`,
  or >7000 rpm. 🍒
- `P1719` engine torque signal: any engine torque message = `0xFFFF`. 🍒
- `P1797` CAN timeout EMS: EMS CAN identifier missing for `0.500 s` (no CAN bus
  error, engine not cranking). Discovery 3 calibration values are not verified
  against this Jaguar document. 🍒
- `P1796` CAN bus off: 0.500 s, battery >9 V. 🍒

The ZF 6HP26 TCM has electrical/mechanical limp-home fallback: with power or
CAN failure it retains P/R/N/D and locks a fixed gear (3rd or 5th depending on
application/gear); torque-converter lock-up is disabled. 🍒

## Maps, calibrations and CAN definitions found

- **Land Rover D3 TCM controller:** tuning wiki identifies Bosch **GS19.04
  M-shift** Land Rover ZF 6HP26 controller; OldJaguar lists **6HP26 Gen2**
  covering L319 Discovery 3 2005-2009, L320 Range Rover Sport and L322 Range
  Rover Vogue, with OBD flashing/PCMflash/bench options and shift/torque-limiter
  tunes. These are commercial services/definitions, not free OEM maps. 🍒
- **Free/aftermarket map definitions:** xHP/TunerPro `.XDF` master packs exist
  for ZF 6HP families (BMW 6HP19/21/26/28) and community XDFs for BMW
  GKE215/195 etc. They are useful for understanding TCU map layout (shift
  pressures, shift schedules, torque limiters, TCC), but they are not verified
  to match the Land Rover D3 calibration. 🍒
- **Other-vehicle CAN work:** Ford Falcon ZF 6HP26 (PCMtec/HP Tuners/Haltech)
  documents torque-request/torque-reduction CAN inputs, and Haltech ZF6 support
  requires functions such as Transmission Torque Reduction Input and Torque
  Limit Input over CAN. Jaguar XJ/S-Type ZF 6HP26 OBD docs give the TCM monitor
  descriptions above. These help identify the signal classes but do not give
  Discovery 3 CAN IDs/scales. 🍒
- **Not found:** free/open Discovery 3 TCM firmware/map definition or OEM D3 CAN
  matrix giving the exact engine-torque broadcast frame, byte offset, scale,
  validity bit/sentinel or TCM timeout. Tuning-file sites are commercial and
  may require downloads/registration; verify fitment and trust before use. 🍒

## Emulation implications

We can emulate **candidate PCM broadcasts** and missing/invalid conditions in
software with the existing frame-drop emulator and known 20 ms candidate frame
periods. To reproduce the TCM reaction (U2023/F) on a bench we would need the
exact Discovery 3 TCM input mapping or a real bench TCM with the vehicle CAN
data. On the car, passive full-bus capture plus PCM/TCM live values is safer
than injecting frames. Do not transmit test frames on a road-driven vehicle. 🍒
