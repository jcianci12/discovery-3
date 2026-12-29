# PCM VCV/PCV pulse test via UDS 0x2F - static findings and tool (2026-12-28)

Offline static analysis of `NNV505100.bin` (base `0x80000`, sha256
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`, r13
`0x7FFFF0`, r2 `0x848230`) plus the script written for a bench/car pulse test.
No 0x2F request has been sent to any PCM.

## Goal

Briefly override VCV (volume control valve) or PCV (pressure control valve)
duty for ~0.5 s at idle and log rail pressure so the operator can see whether
pressure rises and falls. This is a diagnostic actuator test, not a repair.

## 0x2F handler and control table

- Service dispatch: `0x2F` -> handler `0xA6A7C` (dispatch table `0xADDEC`,
  entry `0xADE58`; flags `00 00 0f 00 00 00 00` - meaning not decoded).
- Control table at `0xADEF4`, 15 entries x 20 bytes, ends at `0xAE020` (the
  0x22 DID descriptor table starts there). Entry DIDs:
  `4926, 000F, 12A6, 1290, 1257, 1291, 1292, 1292, 1294, 1297, 1298, 091F,
  096E, 128D, 128D`.
- Relevant entries (bytes as stored):

  | DID | Entry bytes | Value ptr | Flag ptr |
  |---|---|---|---|
  | `0x1297` PCV duty | `12 97 01 02 00 00 01 20 02 09 00 00 00 7f 8a 42 00 7f 8a 44` | `0x7F8A42` | `0x7F8A44` |
  | `0x1298` VCV duty | `12 98 01 02 00 00 01 20 02 0a 00 00 00 7f 8a 46 00 7f 8a 48` | `0x7F8A46` | `0x7F8A48` |

- This agrees with the prior valve trace: `FUN_0045710C` copies `0x7F8A42`
  into `0x7FA454` (PCV, PWM channel 5) when flag `0x7F8A44` is set, and
  `0x7F8A46` into `0x7FA452` (VCV, PWM channel 7) when flag `0x7F8A48` is set.
  DIDs `0x1297`/`0x1298` read those same RAM halfwords, so a forced value is
  visible through the DID read.

## Wire format (from handler disassembly, capstone)

Handler request buffer starts after the SID byte:

```
2F <DID hi> <DID lo> <controlOption> [data...]
```

- `0x03` shortTermAdjustment: data = 2 bytes big-endian duty raw (DID length
  field = 2). Request payload: `2F 12 97 03 <hi> <lo>` (6 bytes).
- `0x00` returnControlToECU: no data (`2F 12 97 00`, 4 bytes). The option-0
  path in `0xA7884` writes 0 to the value pointer and 0 to the flag pointer
  (0xA7ABC/A7ACC for 1/2-byte value types).
- Positive reply: `6F <DID hi> <DID lo> <controlOption> [echo data]`.
- Result codes from the numeric control implementation: 1 = success,
  3 = already controlled, 4 -> NRC `0x22` conditionsNotCorrect, 5 -> NRC `0x31`.

## Blocking gate found: 0x7FBBED must be non-zero

- Numeric IO control implementation `0xA7884` first checks
  `0x7FBBED` (`lbz -0x4403(r13)` at `0xA78B8`). If zero it returns result 4,
  which the handler turns into NRC `0x22` (`0xA73F8`).
- `0x7FBBED` is set to 1 only at init (`stb` at `0x88D48`). The only other
  direct store is `0x42A188`, in engine-state routine `0x42A0E4`: when the
  state advances to 2 at `rpm >= r2-0x4362` (`0x843ECE` = 30), it clears
  `0x7FBBED` to 0.
- Therefore in normal running (rpm > 30) `0x7FBBED = 0` and a `0x2F`
  shortTermAdjustment on `0x1297`/`0x1298` should be refused with NRC
  `0x22`. IO control appears to be allowed only before the engine rotates
  (ignition on, engine off), where no rail pressure is available to watch.
- Not proven live; a harmless option-0 probe (`2F 12 97 00`) tells the
  truth. If it returns `7F 2F 22`, the gate applies and idle pulsing needs a
  different mechanism (no such route identified yet; 0x31 routines found so
  far are speed limit, lift pump reset, and three unknown/unusable RIDs).

## Script

`C:\Users\jcian\lilygo-can-sniffer\scripts\pcm_valve_pulse.py`

- Default run: read-only baseline (F188, gate 0x7FBBED via 0x23, DID 0x1671,
  DID 0x1297/0x1298, OBD PID 0x23 rail pressure, PID 0x0C rpm).
- `--probe-only`: sends only option 0 (`returnControlToECU`) for the valve
  DIDs; no actuation; reveals whether 0x2F is accepted in the current state.
- `--execute --confirm VALVE-TEST`: does the pulse test. It re-probes with
  option 0 first and aborts if refused; then per valve: 0.5 s pre-baseline,
  `2F <did> 03 <target>` for `--pulse-ms` (default 500), restore the
  pre-pulse value, returnControlToECU, 1 s post log. Default step is
  `--delta-pct 5` of the current duty (clamped 0..0x9000). Aborts on rpm
  deviation (`--max-rpm-dev 400`) or rail drop (`--max-rail-drop-pct 50`).
  Logs CSV + JSON to `captures/valve_pulse/`.
- `--self-test` passes offline (request encoding, clamp, summary).

## Safety

- Actuator test on a running fuel system. Only on a stationary vehicle at
  idle, with sound hardware and a person ready to switch ignition off.
- Never leave the override flag set: script restores value, then sends option
  0 in a finally block, and releases both DIDs at the end.
- No 0x27, 0x2E, 0x31, 0x14, 0x11, no flash services.

## Cross-reference: calibration mismatch note

Bench PCM read 2026-12-28: F124 = `NNS505550 - 4269`, F188 = `NNV505100`.
Our VBF image's embedded calibration string at VA `0x843a28` is
`NNS504500 - 4269`. Same strategy, but the calibration ID differs; see
`BENCH-PCM-VS-IMAGE-CALIBRATION-MATCH-20261228.md`.

## Live result 2026-12-29 (car PCM, engine idling 752-755 rpm)

- Security: `10 03` -> `50 03 00 64 17 70`; `27 01` seed -> key via SDD DC0027
  secret `…(SDD security constant redacted)` (corrected Ford KeyGenMkI) -> `67 02` (level 1
  unlocked; RAM 0x7FFC53 went 0x01 -> 0x05). Many seeds accepted.
- RAM gate 0x7FBBED = 0x00 (as expected with engine running).
- `2F 12 97 00` -> `6F 12 97 00` and `2F 12 98 00` -> `6F 12 98 00`:
  option 0 (returnControlToECU) is ACCEPTED even with 0x7FBBED = 0.
- `2F 12 97 03 <target>` and `2F 12 98 03 <target>` -> `7F 2F 22`
  (conditionsNotCorrect) for all four pulses (+/-5%). Option 3 is REFUSED while
  the engine idles. No valve was actuated; override block 0x7F8A40 stayed zero.
- Interpretation: the 0x7FBBED != 0 condition applies to shortTermAdjustment
  (and possibly freeze), not to option 0. The pulse test at idle therefore
  cannot proceed through normal 0x2F.
- Baseline at idle: rail PID 0x23 240-251 bar, PCV 13.5-13.6%, VCV 30.7%.
  Log: captures/valve_pulse/valve_pulse_20261229-145952.csv (scripts dir).

## Live result 2026-12-29 (engine off, ignition on)

- Gate `0x7FBBED` = 0x01 with engine not rotating.
- Unlock (`10 03` -> `27 01` -> key via DC0027 -> `27 02`) -> `67 02`.
- `2F 12 97 03 20 00` -> `6F 12 97 03 20 00`: DID 1297 read back `0x2000`;
  RAM 0x7F8A40 block = `00 00 20 00 01 00 00 00 00 00 00 00 00`
  (value at 0x7F8A42 = 0x2000, flag 0x7F8A44 = 1). `2F 12 97 00` -> DID back
  to `0000`.
- `2F 12 98 03 20 00` -> 1298 read back 0x2000; block shows value 0x7F8A46 =
  0x2000, flag 0x7F8A48 = 1; option 0 returns 0x0000.
- `27 61` -> `67 61 e2 9a 6a ff` (4 seed bytes from 0x6930..0x6933).
- Conclusion: 0x2F shortTermAdjustment works fully (write + DID readback +
  override flags) ONLY while RAM 0x7FBBED != 0 (engine not rotating).
  At idle rpm (0x7FBBED = 0) the same request returns NRC 0x22. The idle
  VCV/PCV pulse test is therefore blocked by the engine-state gate; needs a
  code/calibration patch or a different actuation route.
- Note: one accidental dummy `27 62 00000000` was sent after the 27 61 seed
  during the first engine-off script (one failed level-0x61 attempt).
