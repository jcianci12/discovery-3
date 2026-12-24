# PCM car-access checklist (2026-12-22)

Stationary/read-only first. Confirm vehicle is safe and stationary; do not clear DTCs
before saving all-module codes/freeze frames. No writes, security access, routine
control, reset, output control, or calibration changes. No CAN frame injection on
a road-driven vehicle.

## Before connecting

1. Battery/charging healthy; ignition on; engine only where the test requires it.
2. Plug in the CH9102/LilyGO USB-CAN adapter; confirm the COM port appears.
3. Confirm no other tester/programmer is active on the vehicle.
4. Save baseline: all-module DTCs + freeze frames, battery voltage, ambient/coolant/
   fuel temperature, and PCM identity (`22 F188`). Keep before/after files.
5. Stop if the PCM/TCM resets unexpectedly, voltage drops, or any request gives an
   unexpected positive response outside this plan.

## 1. Adapter and identity check

```console
python C:\Users\jcian\lilygo-can-sniffer\scripts\pcm_obd_read.py --port COMx --probe-only
```

Expect PCM `22 F188` response (`NNV505100`). Record identity, DID `1671` result, and
the two safe probe results (`0x7FA7DA`, `0x150000`).

TCM identity and DTCs, read-only (SDD available systems table in
`L319-SDD-AVAILABLE-SYSTEMS-2026-12-24.md`):

```console
python uds\uds_module.py --port COMx --module tcm --did F188,F113,F124,F18C --json
python uds\uds_module.py --port COMx --module tcm --dtc --json
python uds\uds_module.py --port COMx --module tcm --did D100,F191,1FE9,1E12,1E1F,1E8B,D900,1FE8,F124,F18C --json
python uds\uds_module.py --port COMx --module tcm --snapids --json
python uds\uds_module.py --port COMx --module tcm --snapshot 008716:01 --extrecord 008716:01 --json
```

Snapshot/extrecord need the 3-byte DTC from the `--dtc` reply, e.g. `008716`
for P0087. Read-only 0x19 services only. Target 0x18 = TCM
(`0x18DA18F1`/`0x18DAF118`). `0x18DA1CF1 -> NNV502670` targets ATCM
(All Terrain Control Module, 0x1C), not TCM; TCCM is separate at 0x19
(`--module tccm`). There is no ABS module in the SDD L319 set; VDM is target
0x20 (`--module vdm`), PBM 0x2A, RLM 0x2B. Confirm each module's identity from
reply content before `--dtc --json` (see available-systems doc).

## 2. `0x23 44` read-memory test (stationary, read-only)

Request: `23 44 00 7F A4 AA 00 00 00 02` (address `0x7FA4AA`, size 2).
Expected positive: `63 xx xx`; else record exact negative response NRC and stop.

If positive, run the bounded target probe:

```console
python C:\Users\jcian\AppData\Local\Temp\opencode\pcm_read_targets.py COMx
```

Reads only: `0x7FA4AA` target, `0x7FA4A8`, `0x7FA4A6`, `0x7FA4A4`, `0x7FA4AE`
sensor, `0x7FA4B2` sensor copy, `0x7FA4AC` delta, `0x7FA920` torque setpoint,
`0x7FA93C` driver request, `0x7F9DA2` post-transient request. Note whether outer
session gate rejects it; the static handler has no inner session/security check.

Useful values to add if positive: `0x7FA46C` pressure error, `0x7FA4B0` raw
QADC left-shifted value, `0x7FA454/0x7FA452` PCV/VCV duty, `0x7FA776` pedal.

## 3. DID support/values

Read with `22 <DID>` (no writes): `1297` PCV %, `1298` VCV %, `168E` fuel temp,
`12BF` driver torque, `12C0` post-transient torque, `12C1` torque setpoint,
`128C` engine speed, `4926` temperature-like input, `0023` rail-pressure copy,
`1412` requested fuel mass. Note NRC `31`/`33` for unsupported/gated DIDs.

## 4. Stationary live comparison

Run the monitor with TUI polling (engine idle/stationary):

```console
python tools\monitor\rolling_capture.py --port COMx --speed 500 --pins 27,26 --tui --diag-only --poll-pcm 1.5 --poll-live 0.5 --poll-fuel 0.25
```

Watch: actual rail pressure PID `0x23`, `Calc rail SP (D564 base est.)`, DID `4926`
temp-like value, VCV/PCV, fuel temp, RPM. Record whether `0x7FA4AA`/PID values
match the model. The D564 estimate is only the state-2/idle base map, not the final
selected target.

## 5. Fault/F-U2023 capture (only when safe)

For a controlled stationary or off-road test with a second observer:

- Start a passive **full-bus** CAN capture (all IDs + timestamps), plus the rolling
  monitor if diagnostic polling is needed.
- Record PCM, TCM, ABS, instrument and suspension DTCs + freeze frames; capture
  exact time of `F`, U2023, P0087/P2290 and engine stop/restart (if any).
- Check candidate PCM frames (`0x108CF1F0` 20 ms, `0x17A9FFE0` 20 ms, `0x17B1FFF0`
  20 ms, `0x17D5FFF0` 40 ms, `0x17E80420` 150 ms, `0x0979BAB0` 10 ms) for missing,
  frozen, invalid or sentinel payloads before `F`; compare frame gaps.
- Do not inject or replay frames on the vehicle. Preserve capture + DTC files.

## Stop conditions

Any unexpected ECU reset, non-read-only service request, voltage sag, hot/unsafe
condition, or repeated unexpected NRC: stop, keep evidence, and report before the
next step.
