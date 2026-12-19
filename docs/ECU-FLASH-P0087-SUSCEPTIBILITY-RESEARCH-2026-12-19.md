# ECU flash modification to reduce P0087 susceptibility - research 2026-12-19

Scope: desk research + local evidence. No ECU was read, flashed or modified.
No vehicle was contacted for this note.

## Verdict

A flash change that makes the Discovery 3 "less susceptible" to the P0087
fault is feasible only after: (1) the exact PCM software is identified, (2) a
matching original BIN and map definition (WinOLS map pack or DAMOS) are
obtained, and (3) the fault-detection and limp-reaction maps are located and
bench tested on a spare ECU. Two route families exist:

- Calibration change (preferred): rail-pressure monitor threshold, debounce
  time, rail-pressure setpoint, pump-control maps. Keeps protection.
- DTC / limp masking (not recommended): commercial "DTC off" file services
  exist for SID204, but they remove protection and do not fix the fuel fault.

Root cause is still a hardware/fuel-system question. The historical P2290
case was fixed by a known-good HPFP. A calibration edit that hides a real
pressure deficit risks engine damage and a stall in traffic.

## ECU facts from local evidence

- PCM is the Siemens/Continental **SID201 / SID204** family (MPC563
  PowerPC). Source:
  `discovery 3/ECU_FIRMWARE_SEARCH_2026-12-18.md`,
  `discovery 3/SDD_FLASH_EXPOSURE_AND_ECU_DUMP_SOURCES_2026-12-18.md`.
- Vehicle read 2026-12-19: F188 on `0x18DA10F1` -> `0x18DAF110` returned
  `NNV505100`. F113 hardware part number not yet read.
- No PCM firmware, map pack, A2L or DAMOS is on disk.
- The SDD 130 VMDK `Flash\Vbf` folder has 2,552 VBF files but for L319 only
  CCF (as-built) files such as `L319_PCM_DIESEL_CCF.vbf`,
  `L319_201000_PCM_DIESEL_2_7L_CCF.vbf`. No PCM calibration/SGO firmware.
- Read/write tools: PCMFlash **Module 43** supports Discovery 3 2.7 TDV6
  SID201/SID204 read/write/checksum; AutoTuner, KESS3, FLEX, Foxflash and
  PCMtuner also list SID204 bench/OBD support. Local email lead: PCMFlash
  licence quoted AUD 320.88 (+ J2534 interface).
- Original BIN sources (verify HW/SW before buying): dyno-chiptuningfiles
  EUR 29 (2008 Disco 2.7 TDV6 190 hp, LP140K1000000, full 2 MB binary),
  v-tuning EUR 30 (partial only - maps+calibration), auto-remap EUR 20
  (original .bin, no EEPROM/VBF), ecufile EUR 20 (SID204 bench dump).
  Check the 2007 SID201 listings too: NNN501000 / LP14044000000 / SW 4270
  were the common 2007 MY numbers.
- Map definitions: ECU MapPack GBP 35.70 / DAMOS GBP 59.50 (2006 Discovery
  2.7 TDV6 SID204, email lead, not bought); auto-remap 38 Discovery WinOLS
  map packs EUR 60-70; ecu-mappack.com map pack from uploaded BIN.
- Flash path over UDS is not proven locally: SWDL32.dll and the JLR VBF
  calibration library are missing; SDD plugins have no RequestDownload /
  TransferData imports. Flashing would use PCMFlash/KESS/FLEX/bench, not our
  own UDS code, unless the security path is reverse engineered.

## What "complete car offline" is

Observed symptom chain (from owner reports and the project goal): P0087/P2290
sets, then reduced engine power (limp), transmission restrictions and
suspension lowering follow. This is not one fault: the PCM fault state and
its torque reduction are reacted to by other modules (TCM, EAS, terrain
response). The `rolling_20261219-131158_1.csv` capture has the P0087 UDS
response but no full-trip cross-module timeline yet. The next car capture
should confirm which CAN IDs change at the trip (new-ID trigger already in
the logger).

Consequence for flash planning: removing the DTC alone may not remove the
limp and suspension reactions if those derive from the PCM fault/derate
state. The reaction maps in the PCM calibration are the real target.

## P0087 monitor model (generic common-rail, to verify in our binary)

A diesel rail-pressure monitor normally uses:

1. Sensor path: rail pressure sensor voltage -> ADC -> transfer curve
   (offset/gain) -> actual rail pressure in kPa/bar.
2. Setpoint: rail pressure target map (engine speed x injection quantity,
   with temperature and transient modifiers), plus limiters.
3. Monitor: enabled in a window (engine speed, injection quantity, coolant
   and fuel temperature, time after start). Fault when
   `actual < setpoint - threshold` (or `actual < absolute minimum`) for
   longer than the debounce/filter time, often after a number of
   consecutive trips.
4. Reaction: DTC P0087 stored, MIL on, substitute value (FMEM), torque
   limit / limp, EGR/DPF/turbo strategies changed.

Illustrative public example only (do not copy numbers to the SID204):
GM 2009 Duramax P0087 = measured more than 15 MPa below desired (desired 15
to 22.5 MPa) for 10 to 12.5 s; P0088 = more than 20 MPa above desired for
6 to 10 s. Source: TuningBot fuel pressure calibration article citing GM
2009 Duramax diagnostics.

## Modification options, ranked

### Option A - fix the fuel system (outside the flash)

Known-good HPFP, VCV/PCV, fuel filter, low-pressure supply, injector
leak-off, rail pressure sensor and wiring. Historical article says a known
good second-hand HPFP fixed P2290. The logger work on 2026-12-19 aims to
prove whether the rail pressure really drops or the reading is false.

### Option B - calibration change (preferred flash route)

After a matching BIN and map definition are loaded in WinOLS:

- Rail pressure sensor scaling (offset/gain). Change only if a replacement
  sensor has a different part or the measured voltage-pressure curve is
  proven wrong. Wrong scaling causes wrong injection quantity.
- Rail pressure setpoint map. If logging shows the setpoint at the fault
  condition (light throttle, specific RPM/temperature) is higher than the
  pump can deliver, lower the setpoint in that cell region. Must then check
  injector on-time maps (they take rail pressure as an input) and the pump
  capacity limit.
- Pump control maps (VCV/PCV feed-forward and feedback). Recalibrate only
  if the controller saturates or overshoots.
- P0087 monitor threshold and debounce/filter time. Relax only if the car
  logs show the pressure excursion is short/noise and actual pressure
  recovers. Keep a real protection margin.
- Fault reaction / limp severity map. Reduce intervention, keep protection
  (for example limited torque instead of full cut). Requires map knowledge.
- Keep the checksum valid with WinOLS checksum correction.

Validate with desired-vs-actual pressure logs across the affected load and
temperature range. "No code set" is not proof of correctness.

### Option C - DTC / limp masking (not recommended)

Commercial file services list "DTC off" for SID204 (DaVinci Deluxe lists
Jaguar/Landrover SID201-204 DTC OFF; TuningBot lists DTC Removal at EUR
29.99). These mask the DTC. They may or may not change the limp reaction.
Not recommended on a road vehicle while a genuine pressure deficit is
possible: loss of power, injector damage and stall risk remain.

### Option D - code patch

Dump the MPC563 flash, open in Ghidra (PowerPC), find the function that
sets P0087 and the function that applies derate, patch branches or constants.
Highest effort and risk, needs the exact SW version, and checksum handling.
Bench spare ECU only.

## Tooling / acquisition path

1. Car: record F188 (`NNV505100` already read), F113 hardware part, ECU
   label photo; identify SID201 vs SID204.
2. Decide read route: buy matching original BIN from a seller (cheapest
   first step) or read the spare with PCMFlash Module 43 / KESS / FLEX.
3. Buy the map pack or DAMOS matching that HW/SW.
4. Open BIN in WinOLS, identify the rail pressure monitor and reaction maps,
   make a calibration candidate on a spare ECU or bench media.
5. Verify checksum and read-back; only then controlled road test with the
   rolling logger running.

## Safety and legal notes

- P0087 means actual rail pressure is below target. Masking or disabling the
  monitor can hide a failing HPFP, cause engine damage, or stall in traffic.
- High-pressure diesel fuel can penetrate skin and ignite. Depressurise
  before working on fuel lines.
- Modifying monitor/DTC behaviour may affect roadworthiness or emissions
  compliance depending on jurisdiction. Treat DTC/limp removal as a
  research or off-road experiment, not a repair.
- Do not flash the only ECU in the car. Start with a spare ECU and keep the
  original BIN.

## SDD trace: can SDD soften or remove the P0087 trip? (2026-12-19)

Checked the L319_MY05_00 SSM/TSB candidate lists (`SDD\data\gradex\L319_MY05_00\diag_ssm\...SSM.xml`,
`diag_tsb\...TSB.xml`) and extracted `SDD\data\en\doc-ssm` / `doc-tsb` PDFs.

- No SSM or TSB in this SDD set covers P0087 or P2290 for L319.
- SDD P0087 --> pinpoint PCM086 (fuel pump relay circuit); P2290 --> PCM038
  (FPCV circuit). No derate/limp threshold values in SDD.
- JLR's own pattern for over-sensitive limp/derate is a PCM software update or
  reconfigure: TSB LA303-008 (P006A limp-home at max speed fixed by ECM
  software update), LTB00014 (reconfigure ECM), LTB00271v6 (PCM calibration
  amendments for P023D-21 restricted performance).
- TSB LTB00124 ("Reduced Power With Multiple Warning Lamps and Lowering of
  Suspension", EU4 TDV6, P0401, 0-10 C, 88 C thermostat) states the chain:
  when the ECM prevents the engine torque calculation, multiple warning lamps
  and suspension lowering follow. That is the same vehicle-wide reaction we
  see; the TSB fix is an 82 C thermostat, not applicable to P0087.
- SSM43154 (TDV6 2.7 HPFP replacement) is a mechanical warning: remove the
  fuel pump drive belt before removing the tensioner bolt, or the block thread
  can be damaged and the tensioner misaligns. Relevant to the recent HPFP job.
- Workshop manual: fuel temp >85 C invokes an engine derate (reduces fuel to
  injectors); out-of-range rail pressure deviation makes the ECM reduce
  injection, stop the engine immediately or prevent starting.

Conclusion: SDD exposes no setting to soften the P0087 derate/stop reaction.
The engine-stop behaviour is inside the PCM calibration (monitor threshold,
debounce, enable conditions, reaction). Changing it needs a calibration/flash
change (maps) or a newer PCM calibration. Observed field workaround: with the
fuel temperature sensor unplugged the car ran 3 h without a trip (P0183 stored,
PCM uses its default temperature value) - consistent with the >85 C fuel temp
derate being a trigger path, but it is not a repair and needs cold-soak sensor
verification first.

## Next steps

1. Next drive: rolling logger capture (PCM DTC + rail PID + VCV/PCV DIDs +
   snapshot `19 04` if supported) to decide real pressure drop vs false
   reading vs transient.
2. Confirm SID201 vs SID204 and exact HW/SW (F113, label).
3. Source matching BIN + map pack/DAMOS (budget ~AUD 150-250 for file +
   map pack; tool licence extra).
4. Offline only: locate rail pressure setpoint, monitor threshold/timer,
   reaction maps; draft a minimal calibration change; bench test.
