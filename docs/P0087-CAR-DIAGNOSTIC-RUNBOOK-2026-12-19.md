# P0087 in-car diagnostic runbook - 2026-12-19

**Scope:** read-only capture session to pin down the light-throttle P0087/P2290 fault.
No ECU writes, no DTC clearing before saving data, no protection bypass.
Do not drive beyond safe limits to force the fault.

## Before moving

1. Record baseline at cold idle and warm idle: rail pressure (actual), requested/desired rail pressure if the tool shows it, PCV duty, VCV duty, fuel temperature, battery voltage, engine RPM, coolant temperature. Values already seen: 24,800 kPa, PCV 13.9%, VCV 31.2%, 13.6 V.
2. Save any stored/freeze-frame data for P0087 and P2290 **before clearing anything**: RPM, load, rail pressure, fuel temperature, speed, coolant, battery voltage, injector data.
3. Check fuel level, battery voltage and connections. Confirm the scan tool/OBD adapter is logging to file.

## Rolling CAN logger (auto-trigger, 60s pre-trigger)

Script: `C:\Users\jcian\lilygo-can-sniffer\scripts\rolling_capture.py`. It keeps a rolling `--seconds 60` frame buffer in memory and saves the previous 60 s plus a `--post 15` s tail to `captures\rolling\rolling_<timestamp>_<n>.csv` when it detects a trip.

Auto triggers:
- P0087 / P2290 in an OBD (0x43/0x47/0x4A) or UDS (0x59) DTC response frame; passive if a scan tool queries DTCs.
- New CAN ID not seen during the first `--learn 20` seconds (for example a cluster warning or limp-mode frame).
- Optional `--poll-dtc 2` active OBD mode 03/07 requests on 29-bit functional ID 0x18DB33F1; switches the dongle to normal TX mode (not listen-only).
- Manual Enter always still triggers a save.

```powershell
cd C:\Users\jcian\lilygo-can-sniffer
python scripts\rolling_capture.py --port COM23 --speed 500 --pins 27,26
```

For a live dashboard with decoded RPM/coolant/heights, sparklines, recent frames and trigger events, add `--tui` (requires `rich`). In TUI mode press Enter to save or `q` to quit; auto-triggers still work.

Add `--poll-dtc 2` only if you want the logger to ask for DTCs itself. Without it the link is listen-only. Trigger reason is written into the CSV (`trigger_reason` column).

### Armed run command (PCM DTC + rail pressure + VCV/PCV DIDs)

```powershell
python C:\Users\jcian\lilygo-can-sniffer\scripts\rolling_capture.py --port COM27 --speed 500 --pins 27,26 --tui --poll-pcm 1.5 --poll-live 0.5 --poll-fuel 0.25
```

- `--poll-pcm 1.5` reads PCM DTCs via UDS `19 02 FF` on `0x18DA10F1`.
- `--poll-live 0.5` reads Mode 01 PID 0x23 (rail pressure, 10 kPa/bit) and PID 0x0C (RPM).
- `--poll-fuel 0.25` cycles UDS 0x22 DIDs `03C2` (VCV %), `03C3` (PCV %), `03DC` (rail desired raw), `F423` (rail measured raw), `1297` (PCV 2B), `1298` (VCV 2B).
- Before a drive, run `probe_pcm_fuel_dids.py COM27` (optionally `--extended`) to confirm which DIDs answer `62` vs `7F 22 31`, and to pin the pressure scaling against PID 0x23 at idle (~248 bar).
- Detail: `PCM-FUEL-LIVE-DIDS-2026-12-19.md` in this folder.

## Live-data list to log (highest priority first)

- Actual fuel rail pressure
- Desired/requested fuel rail pressure (if available)
- PCV / fuel pressure regulator duty
- VCV / fuel metering valve duty
- Fuel temperature
- Engine RPM and throttle position
- Injection quantity / load (if available)
- Battery voltage and coolant temperature
- Fuel pressure sensor voltage (if available)
- Injector correction/leak-off values (if available)
- DTC status / pending vs confirmed state

## Trigger conditions to record

- Reproduce only at light throttle as previously seen; note road speed, gear, RPM, throttle %, ambient temp, fuel level, engine warm-up state and how long after start.
- Note whether the fault occurs on a gentle tip-in, steady light throttle, or after a coast.
- When limp mode/suspension lowering occurs: do not clear codes. Stop safely, save the log, record the timestamp and current live values, then capture the freeze frame/DTC snapshot.
- If the fuel temperature sensor is tested disconnected, record ambient temp, fuel temp value, DTCs and whether the fault behaviour changes; reconnect right after the test.

## Deliverables back to the project

- Saved live-data log file(s), scan-tool export(s)/screenshots.
- Freeze-frame data for P0087/P2290.
- Notes on exact conditions and whether the fault tripped.
- Any CAN/UDS capture file from the LilyGO if used.

## Tuning sensitivity note

Do not change calibration or suppress the DTC before the fault is measured. A sensitivity change needs the matching ECU binary, threshold/filter/timer addresses and a bench/offline validation; without that we cannot safely "tune out" the trip. Current priority is to distinguish a real rail-pressure drop from a transient or sensor/temperature/wiring fault.
