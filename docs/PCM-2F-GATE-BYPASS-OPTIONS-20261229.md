# PCM 0x2F valve gate: offline bypass options (2026-12-29)

## Scope and evidence

Static-only PowerPC big-endian analysis. No CAN, serial, or PCM access was performed for this report. Image: `C:\Users\jcian\AppData\Local\Temp\opencode\d3pcm\NNV505100.original.bin`, 8,388,480 bytes, VA = file offset + `0x80000`, SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`. Capstone 5.0.7 / Python 3.13. Runtime facts below are supplied, previously verified car observations, not tests performed here.

## Conclusion and route ranking

1. **Engine-off 0x2F option 3 remains the only proven non-firmware actuator route.** Live test accepted DID `0x1297`/`0x1298` short-term adjustment only with engine stopped and `0x7FBBED=1`. At idle, both option-3 requests returned `7F 2F 22`; option 0 still succeeds. Level-1 security does not override this separate condition.
2. **No alternate UDS route to valve duty is established.** The main app dispatcher has no `0x34/0x35/0x36/0x37`; `0x35` was live-rejected with NRC `0x11`. 0x2E writes, routine control, other 0x2F DIDs, OBD services, and session 2 do not currently provide evidence of a safe duty command while running.
3. **A laboratory-only firmware change could in principle neutralize the interlock; no in-vehicle write path is established.** Static analysis identifies a conditional check whose outcome controls this error; out of caution this public note does not publish the patch bytes or how to apply them. Any such experiment belongs on a spare bench PCM, not the installed unit.
4. **Do not try to force `0x7FBBED` through an unverified DID/RID or spoof RPM.** The byte's direct stores are initialization and engine-state code, and modifying nearby state inputs can have broader control effects.

## `0x7FBBED` access and engine-state function

`r13=0x7FFFF0`; `r13-0x4403 = 0x7FBBED`. A full 4-byte-aligned decode of the executable ranges found two direct stores:

| VA | Bytes | Instruction | Meaning |
|---|---|---|---|
| `0x88D48` | `98 6D BB FD` | `stb r3,-0x4403(r13)` | Set byte to 1 in initialization helper at `0x88D30` (`li r3,1` at `0x88D30`). |
| `0x42A188` | `99 6D BB FD` | `stb r11,-0x4403(r13)` | Clear byte after engine-state transition to state 2. `r11=0` at `0x42A184`. |

The scan found many reads, not additional direct stores. As usual, this does not prove there is no indirect write through a pointer or DMA; no such path is identified in the inspected code. `0x42A0E4` is called directly at `0x404DC8` and `0x439930`. In state 1 it compares RPM-like RAM `0x7FA9AA` with calibration threshold `r2-0x4362 = 0x843ECE` (30); if threshold is met, it sets state 2 and clears `0x7FBBED`. It is therefore expected to clear promptly when engine runs.

`0x88D30..0x88D60` is a short initialization routine which sets `0x7FBBED=1` and initializes neighboring state bytes. The static scan did not establish a UDS service caller for this routine. The UDS ECU-reset handler at `0xA68C8` resets diagnostic/session state and does not call this helper in its inspected body. A reset with engine running is not a viable window: initialization may set the byte, but the periodic engine-state routine can clear it as soon as the RPM condition is observed. No reset test is recommended on a running vehicle.

## 0x2F control path and candidate patch

Service `0x2F` dispatches to `0xA6A7C`; control table begins at `0xADEF4`. Entries for the two valves point to override words/flags `0x7F8A42/0x7F8A44` (PCV DID `0x1297`) and `0x7F8A46/0x7F8A48` (VCV DID `0x1298`). Their normal consumer is `FUN_0045710C`, which routes PCV to PWM channel 5 and VCV to channel 7.

Numeric control implementation `0xA7884` evaluates a gate byte (initialised to 0x01 at start-up and cleared once the engine-state machine sees engine speed above a small threshold) before accepting any new value. Consequently a short-term adjust request returns NRC 0x22 while the engine is running, while a return-control request still succeeds. A laboratory experiment could in principle alter that check in a copied firmware image to change this behaviour for study, but this note does not describe the modification; it is not a production or road-use change. Any such work requires a spare bench PCM, a verified image, a full backup and an independent recovery path first. Any flash route would need a spare-PCM bench, verified image applicability, full backup, independent checksum/boot recovery, and a supported programming path first.

The other 0x2F table DIDs/selectors have multiple implementations, including `0xA7598` and `0xA7B70`; the common numeric routine's check is at `0xA78B8`. Their individual output targets and all side effects were not fully traced in this pass. No evidence establishes an alternate selector as VCV/PCV actuation, so do not infer that trying another DID bypasses the gate.

## Other UDS routes assessed

### `0x2E` WriteDataByIdentifier

Handler starts at `0xAAC20`; it delegates DID lookup/validation through `0xAD528` and write handling through `0xA5AE4`. Handler also checks internal service/session/security state. This pass did not recover the complete write descriptor table and writable-DID/target list, so it cannot assert that every writable DID is harmless or enumerate them reliably. No identified descriptor targets `0x7FBBED`, `0x7FA9AA`, or the valve override block. Therefore **indirect writability is unproven, not ruled out**. Do not test speculative 0x2E writes on the car. Next static task: trace `0xAD528` and `0xA5AE4`, decode their table pointers and enumerate each record's DID, length, flags, target/callback, then xref target writes.

### `0x31` RoutineControl

Table at `0xAEF8C` includes RIDs `0x0409`, `0xF000`, `0x4003`, `0x400C`, `0x400F`. RID `0x0409` is allowed by level-1 security callback `0xA4524` (bit `0x04`), but its start handler `0xA4530` calls `FUN_0008E948` with routine parameters; no evidence here shows it writes `0x7FBBED`, valve override variables, PWM channels 5/7, or the engine-state inputs. `0xF000` needs bit `0x08` plus extended session via callback `0xA4768`; this is not granted by level 1. The remaining RIDs have no demonstrated valve actuation or gate write. SDD PAG_SWDL RIDs `0x0203/0x0300/0x0301/0x0302/0xFF00` are absent from this app table. Do not equate the SDD routine names with accepted PCM routines.

### Engine state/RPM, `0x23`, session 2, and other services

`0x7FA9AA` is read as the RPM-like input by `0x42A0E4`. OBD `0x23` is read-only per known dispatch behavior; no evidence of a writable memory service is present. 0x2F override DIDs do not target this variable in their table records. No supported route to spoof it via `0x2E`, 0x2F, or a UDS write-memory service was found.

The app dispatch table omits `0x10`, so session handling is separate. Existing static/live evidence establishes extended session 3; it does not establish that `10 02` transfers control to a bootloader or changes the app dispatcher. The application table also omits `0x34/0x35/0x36/0x37`; prior live `0x35` returned NRC `0x11`. A bootloader-owned programming mode remains possible but unproven, and not an actuator command.

No evidence in this pass identifies OBD mode 04/08, periodic `0x2A`, or another service that writes these valve outputs. The known physical output path is the normal controller (`FUN_0045710C`) and its PWM setter; that is not a UDS direct-output interface.

## Next steps

1. Keep vehicle workflow read-only while engine runs; option 0 may be used only as release/return-control, not as a pulse.
2. Complete static trace of `0xAD528`/`0xA5AE4` and 0x2E table before making any statement about all writable DIDs.
3. Trace `FUN_0008E948` and all five routine callbacks for writes to `0x7FBBED`, `0x7FA9AA`, `0x7F8A42..0x7F8A48`, and PWM channels 5/7.
4. If running-engine duty pulse remains required, use a spare bench PCM and a reversible, fully understood patched image. Validate the image and programming/recovery chain before applying any code patch. Do not patch or flash the installed PCM.

## Limits

This report combines offline disassembly with the live facts supplied in the task and prior project notes. It does not prove universal absence of indirect writes, bootloader services, alternate calibration behavior, or an undocumented output test. 0x2E table enumeration and full routine dataflow remain open.
