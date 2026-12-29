# xLifter-type EAS functionality in the D3 TUI - design (2026-12-30)

Offline design note. No vehicle access. Draws on the SDD suspension-calibration
decompile notes (SUSPENSION_CALIBRATION_DECOMPILE_NOTES_2026-06-12.md), the Air
Calibration 01/03 notes, arc_stand_ride_helper.md, and the existing TUI
(tools/monitor/rolling_capture.py).

## What xLifter does (reference product)
XLifter is an add-on unit that taps the four wheel-height sensor signals and
adds an electronic offset (an "electronic lift rod"): to the EAS ECU the car
looks lower/higher by the chosen number of mm, so the original EAS ECU raises
or lowers to compensate. It adds to the factory centre-console height
(Access / Standard / Off-road). Features:
- 7 presets: +75 (Sky Rocket), +55 (Off Road), +25, +15, 0 (Disengaged),
  -15, -25, -35 mm.
- Free mode: 5 mm steps, -40 .. +75 mm.
- Self-levelling (levels pitch/roll on uneven ground, ~4.5 deg).
- No 40 km/h speed restriction (factory Off-road has one); lockout / tilt
  limits; compressor overheat guard (~130 C).

## What the RLM exposes over UDS (from the SDD analysis)
RLM diagnostic addressing: 29-bit request `0x18DA2BF1` / response
`0x18DAF12B` (RLM target 0x2B, 500 kbps; verify live with
`uds/uds_module.py --module rlm`).

Read DIDs (no security needed in most flows):
| DID | Meaning | Conversion |
|---|---|---|
| 0x3B03-0x3B06 | corner heights FL, FR, RL, RR | raw - 200 = mm |
| 0x3B35-0x3B38 | corner offsets FL, FR, RL, RR (calibration) | raw - 200 = mm |
| 0x3B07 | pressure | integer kPa |
| 0x3B6E | pressure sensor voltage | raw * 0.005 V |
| 0x3B70-0x3B73 | corner height-sensor voltage | raw * 0.025 V |
| 0x3B51 | ECU operational mode (stub MDX also lists it) | 1 byte |
| 0xD11C | compressor temperature | raw - 40 = C |
| 0xD11A / D119 | other temperature-ish / cal status | - |

Write / control paths (need RLM security + write allowance):
- IOControl `0x3B29` FL valve, `0x3B2A` FR, `0x3B2B` RL, `0x3B2C` RR,
  `0x3B2D` reservoir valve, `0x3B2E` exhaust valve, `0x3B2F` front cross-link,
  `0x3B30` rear cross-link. SDD sliders send `2F <DID> 03 <byte>` (slider pos).
- IOControl `0x3B42` compressor cycle: `2F 3B 42 03 01 00 00 00 00 00 00 00`
  = start, payload `03 00 00 ...` = stop (SDD Air Cal 03; gates on D11C
  temperature >=150 C).
- IOControl `0x3B56` height request: SDD flows use `03 01` (normal/standard)
  and `03 02` (high/off-road). Other byte values unknown.
- WriteDataByIdentifier `0x3B35-0x3B38` (2 bytes BE, value+200 bias) =
  corner calibration offsets (SA_SuspCalib_05 flow).
- WriteDataByIdentifier `0x383E-0x3841` (4 bytes, float BE, mm) then
  RoutineControl `31 01 30 1D` and poll `31 03 30 1D` (expect 0x20), read
  results 0x3824/0x382E/0x3830/0x382F (float BE, abs<=50) - SA_SuspCalib_06.
- WriteDataByIdentifier `0x3B5A` (length 1) = calibration/tolerance state flag.
- Routine `0x0202` self test (MDX_RLM stub).

SDD offset calibration formula (classic, SA_SuspCalib_05):
  corrected_offset = current_offset + measured_height - ecu_height (mm)
  raw_to_write = corrected_offset + 200 (2-byte BE), tolerance 3 mm.

## xLifter-equivalent inside the TUI - layering
1. **Monitor tab** (existing): keep engine/PCM info, plus EAS corner heights
   from the CAN frames.
2. **EAS tab (read-only first)**: heights FL/FR/RL/RR (mm), offsets
   FL/FR/RL/RR, pressure kPa, compressor temp C, mode 3B51; trend sparklines.
   Data from polling DIDs 0x3B03-3B06 / 0x3B35-3B38 / 0x3B07 / D11C.
3. **Lift tab (write)**: presets +75, +55, +25, +15, 0, -15, -25, -35 mm and
   free +/-5 mm steps. Implementation = add the chosen delta (mm) to the base
   offsets and write the four offset DIDs 0x3B35-0x3B38 via 0x2E (needs RLM
   security unlock + write). "Disengaged" restores the stored base offsets.
   This is the closest functional equivalent of xLifter's electronic lift rod.
4. **Service/Calibration tab**: SDD-style calibration sequences (offset calc
   from measured heights, routine 0x301D flow, 3B5A state), explicit user
   confirmation, never automatic.
5. **Manual valve / compressor tab** (optional): per-wheel valve IOControls
   (0x3B29-3B30), compressor cycle 0x3B42 with temperature guard, 3B56 height
   requests. High risk of strut/compressor abuse; guard on temp.

## TUI structure changes (tools/monitor/rolling_capture.py)
- Add `active_tab` (0=Monitor, 1=EAS, 2=Lift, 3=Calibration, 4=Info/DTC).
- Keys (msvcrt): `1..5` select tab, Tab/Shift-Tab cycle, `q` quit;
  Enter/Space still triggers capture only on Monitor tab.
  In Lift tab: Up/Down (or j/k) step the lift, `0` disengage, `w` apply.
- `render_dashboard()` -> dispatch to `render_monitor()`, `render_eas()`,
  `render_lift()`, `render_calibration()`, `render_info()` returning rich Groups.
- Add `tele["rlm"]` dict and poll rotating RLM DIDs on the existing serial
  TX (`tx 18DA2BF1 <len> 22 <hi> <lo> ...`), parse responses from
  0x18DAF12B in the frame-processing block (single 0x62 frame and multi-frame
  if needed) - same pattern as the existing PCM DID poll.
- Add a small RLM transport helper (maybe reuse uds/uds_rlm.py classes) and
  a security state (locked/unlocked) indicator in the EAS tab.
- Safety gates: default read-only; writes require a toggled "EAS writes
  enabled" state and a confirm key; limits +/-50 mm; refuse lift when
  compressor temp high or engine off.

## Open questions before writing code
- Confirm RLM diagnostic CAN IDs live (`uds_module.py --module rlm`).
- Which RLM DID writes need security, and which RLM security level/key works
  (uds_rlm.py keybag + Security.exml DC0031/DC0032 candidates).
- Semantics of 0x3B56 payloads and the 0x3B29-30 slider scale.
- Effect of writing 0x3B35-38 on actual ride height (test on car carefully;
  this changes calibration rather than true sensor offset).
- Whether the RLM accepts 0x2E at all in default/extended session (no writes
  tested live yet).

## RLM security (from the project docs)

- The SDD Security.exml group for the RLM is Index 32 `L319_RLM`, with
  `ProgDataRef = DC0031` and `DiagDataRef = DC0032` (decrypted in the SDD 130
  VMDK / `discovery 3\sdd reverse engineering\extracted\Security .exml-decrypted`).
  These are the same five-byte security constants used with the Ford
  Common 14229 KeyGenMkI transform (the algorithm verified on the PCM
  0x27 handler, 2026-12-29).
- `uds/uds_rlm.py` already builds candidates for both (`RLM_PROG_DC0031`,
  `RLM_DIAG_DC0032`) plus the keybag, and its `_ford_keygen_mk1` was corrected
  on 2026-12-28 to match SecAlg.dll (known vector seed 0x123456 + "COLIN" ->
  81 1B 7F).
- Yesterday's live success was on the **PCM** (request 0x18DA10F1, level 1,
  secret from DC0027). The RLM is a separate ECU at 0x18DA2BF1 with its own
  0x27 level(s); the same technique should apply. Plan for the next car
  session: try `27 01` against the RLM, compute the key with DC0032 (diag)
  first, fall back to DC0031 (prog); verify `67 02` before any 0x2E/0x2F write.
- RLM security level 1 is expected to gate the WriteDataByIdentifier /
  IOControl paths used by the EAS tab (SDD's suspension calibrations do a
  security seed/key before their writes).

## Implemented (2026-12-30, read-only phase)

- `tools/monitor/rolling_capture.py`:
  - Tab bar + state `ui = {tab, lift_mm}`; keys `1..4` select Monitor / EAS /
    Lift / Service, Tab cycles, arrow keys adjust the Lift preview on the Lift
    tab, `0` resets.
  - `--poll-eas SECONDS`: rotates read-only UDS 0x22 reads of RLM DIDs on
    `0x18DA2BF1` -> parses `0x18DAF12B` replies into `tele["eas"]`.
  - Module-level renderers `render_eas_tab`, `render_lift_tab`,
    `render_service_tab` (rich); `render_dashboard` now includes the tab bar.
  - No EAS writes implemented yet (Lift tab is a preview of offset deltas).
- `tools/monitor/tui_preview.py`: offline mock renderer (no serial) used to
  export SVG/HTML screenshots; images in `docs/img/tui-eas-tab.png`,
  `tui-lift-tab.png`, `tui-service-tab.png`.

## Tab 1 rework (2026-12-30, later)

- Tab 1 (Monitor) regrouped by vehicle system: Engine (RPM, coolant
  PID 05/DID F405, oil temp PID 5C, battery PID 42, throttle PID 11, speed
  PID 0D), Fuel (rail PID 23, D564 calc SP, fuel temp 168E, PCV 1297, VCV 1298,
  temp-like 4926), Air intake (MAP 0B, IAT 0F, MAF 10), Transmission (TCM
  1E1F / 1E12 gear, 1FE8 / 1FE9 temps), Engine behaviour/cascade,
  Suspension heights, Stored codes panel.
- Stored-codes / clear: `d` = read DTCs from PCM + TCM; `c` twice within 3 s =
  clear DTCs (14 FF FF to both). Results in the Stored codes panel.
- New poll options: `--poll-live` now cycles through PIDs 23,0C,05,5C,0B,0F,
  10,11,42,0D; `--poll-tcm` polls 1FE8/1FE9/1E1F/1E12 on 0x18DA18F1;
  --poll-eas added earlier.
- Service tab removed from the tab bar (TAB_NAMES = Monitor, EAS, Lift); code
  kept for later.
- Fixed rail pressure display: PID 0x23 is `raw*10 kPa` -> bar = /100
  (was showing /1000).
- Screenshots regenerated: docs/img/tui-monitor-tab.png, tui-eas-tab.png,
  tui-lift-tab.png.
