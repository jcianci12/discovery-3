# CAN/ECU upskill: how ECUs send invalid data or go silent (2026-12-22)

Broader industry view to interpret the Discovery 3 PCM/TCM behaviour. Offline
research summary, not a vehicle repair instruction.

## 1. "Invalid message" vs "no message"

Receivers distinguish two basic faults:

- **Missing message / no bus from a node:** expected frame is absent or late.
  Typical code class: lost communication (`U0100`, `U0101`) or bus-off (`U0073`).
- **Invalid message:** a frame arrives, but the receiver rejects its content,
  range, status/validity flag, counter, checksum, or plausibility.
  Typical code class: invalid data (`U0401`, `U0416`, `U2023`). 🍒

The distinction matters: a quiet node and a talking-but-untrusted node have
different fault trees. `U2023` in the ZF 6HP26/TCM context means the TCM
received invalid engine-torque information from an external node.

## 2. How an ECU can transmit invalid data

1. **Source sensor/calculation fault.** A sender can deliberately mark a value
   invalid when its own input is bad or when the calculation is not valid. Some
   protocols use explicit sentinel values (e.g. `0xFFFF`), status bits, or
   separate validity flags. AUTOSAR E2E describes sender behaviour as sending
   valid data, explicitly invalid data, or no data. 🍒
2. **Software/state fault.** Stale data, a task not running, wrong variant/coding,
   a selector branch, clamping at a map edge, overflow/saturation, or an
   initialization/default value can make a transmitted number technically
   present but implausible. 🍒
3. **Serialization/gateway fault.** Wrong packing, signal swapped in a gateway,
   wrong frame length, or a gateway forwarding a stale signal. E2E protection
   (CRC, alive/sequence counter, Data ID, timeout) exists specifically because
   the CAN frame CRC only protects one hop, not the sender-to-receiver chain. 🍒
4. **Counter/checksum failure.** Receiver rejects a frame when alive/sequence
   counter does not advance, a CRC/checksum is wrong, or a message is repeated or
   lost beyond the allowed delta. Many legacy ECUs use simpler validity flags,
   range checks, or `0xFFFF` sentinels; ZF 6HP26 diagnostics explicitly list
   `0xFFFF` torque/speed values and a 0.500 s missing-message timeout in one
   Jaguar 6HP26 document. 🍒

## 3. How an ECU can send no bus / stop communicating

- **CAN fault confinement (ISO 11898):** nodes track transmit/receive error
  counters (TEC/REC). Error-active below 128; error-passive at >=128; bus-off at
  TEC >=256. A bus-off node stops transmitting; recovery requires 128 sequences
  of 11 recessive bits (plus controller-specific restart policy). 🍒
- **Physical layer:** CAN_H/CAN_L open or short to power/ground, missing
  termination (~60 ohm across the pair, engine off/battery disconnected), broken
  transceiver, noise/EMI, moisture/corrosion, loose pins, or a node jamming the
  bus. One bad node or harness section can corrupt or silence the segment. 🍒
- **Power/ground/reset:** weak battery, voltage sag below module operating
  minimum (roughly 9 V during cranking; some modules drop offline sooner), bad
  ground, blown fuse/relay, alternator ripple, or short brownout. A reset module
  is a silent module; other nodes log lost-communication codes. 🍒
- **Processor/watchdog/software hang:** module stays powered but stops executing
  its periodic send task; watchdog reset or internal fault (e.g. `P0606`) may be
  logged if it survives to record it. 🍒
- **Normal shutdown:** engine stopped/stalled, ignition off, or sender in reset
  can legitimately stop engine-data frames; receivers must then apply their
  timeout strategy. 🍒

## 4. Discovery 3 correlation

- The ZF 6HP26 TCM has its own turbine speed, output shaft speed, fluid temp
  and selector sensors. Without valid engine speed/torque CAN messages it adopts
  electrical limp home with a fixed gear and displays `F`; it can still move the
  car. 🍒
- Our PCM/6HP26 evidence points to `F` as a **consequence** of engine speed/torque
  messages becoming invalid or absent, not the TCM being unable to drive.
  P0087 reaction reduces engine torque request (`0x7FA920`) and requested
  quantity (`0x7FA506`), which can feel like no throttle. 🍒
- We did **not** find a PCM fault-conditioned CAN-TX disable or torque-valid flag
  in the code reviewed. Missing frames are plausible if the engine stalls or the
  PCM resets/loses power; invalid content could come from an undiscovered PCM
  torque-message field, a sensor/calculation substitute, or bus/power corrupting
  the frame. Full-bus capture synchronized with the event is needed to separate
  these. 🍒

## 5. Practical diagnostic checklist

1. Scan **every** module first; record the reporting module and exact code suffix.
   Separate `U0100/U0101` (missing) from `U0401/U0416/U2023` (invalid) and
   `U0073`/bus-off. Fix higher-priority P/C/B faults first. 🍒
2. Read PCM and TCM freeze frames/live values: rail pressure, torque request
   DIDs `0x12BF/0x12C0/0x12C1`, RPM, PCM/TCM supply voltage, DTC status.
3. Check power/ground at PCM/TCM under load (battery/charging, B+, ignition feed,
   ground voltage drop), not just unloaded voltage.
4. With battery disconnected/engine off, measure CAN_H-CAN_L termination (~60 Ω)
   and inspect connectors for corrosion/pin spread; scope CAN_H/CAN_L for
   shorts/noise/error frames during the fault.
5. Capture full-bus CAN (all IDs with timestamps) plus diagnostic polling:
   check whether the engine/torque frame disappears, freezes, changes counter,
   or sends a sentinel/invalid payload before `F`/U2023. Compare against normal
   frame periods (Discovery 3 candidates: `0x108CF1F0` 20 ms, `0x17A9FFE0`
   20 ms, `0x17B1FFF0` 20 ms, `0x17D5FFF0` 40 ms, `0x17E80420` 150 ms). 🍒
6. Check module software/coding/variant mismatch after replacements or updates. 🍒

## 6. Primary concepts to remember

- `U0100`: I did not hear the ECM/PCM.
- `U0401`: I heard the ECM/PCM, but I rejected the data.
- `U2023`: I rejected engine-torque information from an external node.
- Bus-off: CAN controller's own error counter crossed TEC >=256; it stops
  transmitting and must recover.
- E2E: sender adds counter/CRC/ID/timeout; receiver detects lost, repeated,
  delayed, corrupted or misaddressed data.
- A frame can be present-but-invalid (value/flag/checksum/counter) or absent
  (timeout/power/reset/bus fault). Always identify which before chasing a part. 🍒
