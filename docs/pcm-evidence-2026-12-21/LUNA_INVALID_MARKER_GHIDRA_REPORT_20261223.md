# Invalid-frame / torque-validity marker static review — 2026-12-23

## Scope and integrity

- Offline static evidence only. No PCM, vehicle, network, email, or repository writes.
- Image `NNV505100.bin`; SHA-256 verified after review: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- Address assumptions: base `0x80000`, `r13=0x7FFFF0`, `r2=0x848230`.
- Prior evidence read: event-6E and CAN torque follow-ups, CAN TX deep scan, diagnostic/fault reports, function/call-edge artifacts, and `discovery-3/docs/CAN-ECU-INVALID-NO-BUS-UPSKILL-2026-12-22.md`.

## Result

**No torque-validity marker or invalid-frame serializer path was positively identified.** There is still no verified edge from torque RAM, event state, or fault reaction to transmitted bytes of candidate frame `0x108CF1F0`. This is bounded non-discovery, not proof that such code is absent; CAN driver/peripheral attribution and payload-builder recovery remain incomplete.

### Sentinel/status search

- Existing static searches for `0xFFFF`, `0x8000`, and `0x7FFF` found scheduler state, internal sensor/engine-control sentinels, signed/fixed-point conversion, saturation, and calibration arithmetic. None is linked to a torque field or CAN payload.
- `0xFFFF` examples at scheduler logic (`A28_41479C.c`) and internal engine-control (`cascade_42acc0.c`) are not torque-validity evidence.
- No relevant explicit range/sentinel branch, validity bit, TX descriptor, 8-byte packer, checksum/counter routine, or transmit edge was recovered in previous broad scans and this evidence pass.
- Candidate CAN frame `0x108CF1F0` remains capture/DBC-derived only (DLC 8, nominal 20 ms). Fixed bytes `b0=0C`, `b1=C0`, `b3=04`, `b6=21`; varying bytes lack validated signal/status semantics. In particular `b2` variation is not proof of validity.

### Torque-near candidate

- `FUN_004655C0` remains strongest candidate for torque-related status logic: it compares `0x7F9DA2` against `0x7FA916` and `0x7FB740`, with directional conditions and persistence counters.
- `0x7F9DA2` is request conditioning from `FUN_004481C4`, not confirmed delivered torque. Meaning/units of `0x7FA916` and `0x7FB740` remain unresolved.
- Reported halfword stores/loads: `0x7FA916` store `0x4655B8`, loads `0x465614`/`0x46580C`; `0x7FB740` store `0x465618`, loads `0x465664`/`0x4656EC`/`0x465A10`.
- Candidate status bytes `0x7FBB70..73` lack a demonstrated writer-to-input-to-consumer chain relevant to CAN. Known references for `0x7FBB71` include stores at `0x087E0C`, `0x087EC8`, `0x47960C`; for `0x7FBB73`, stores at `0x087E08`, `0x087EC4`, `0x479290`. `0x7FBB72` read at `0x45D770`. These references do not establish marker meaning.
- `FUN_004655C0` has no direct `FUN_00468CBC` event-maturation call in reviewed decompile. No proven DTC, output arbitration, or CAN path from its status outputs.

### Event and master-reaction checks

- Event records use `0x40FAB4 + event*0x14`. Event `0x6E` record `0x41034C`: handler-like field `0x0008D830`, status `0x7FBC85`, data `0x868B3C`, state `0x7FA21C`, flags `0x00020000`.
- `FUN_0008D830` is a four-byte `blr` stub. Event `0x6E` and `0x6F` share this target. This does not prove no monitor exists: common dispatch/state code may own qualification.
- Event `0x6E` data has P0087 at offset `+6`; unlike event `0x2B` data at `0x86846E`, it is not evidence that the known `0x2B` DTC selector/maturation path applies.
- Known event `0x2B` chain is event status `0x7FBB00/01` → aggregate `0x7FBD9B` → master reaction `0x7FBD5C` → torque/RPM candidates → internal request `0x7FA920`. This is a derate/limit path, not invalid-torque status. No evidence shows `0x7FBD5C` disables TX or alters a CAN torque payload.

## Classification

### Verified

- Image SHA matches requested digest.
- The internal event `0x2B` P0087 reaction reaches request/limit arbitration.
- `FUN_004655C0` has torque/request-adjacent comparisons and persistence logic, but semantics of operands/outputs are not proven.
- `FUN_0008D830` is a `blr` stub; `0x6E` event record points to it.
- Searches cited above yielded generic sentinel/status arithmetic, not a proven torque/CAN invalid marker.

### Inferred, not established

- `FUN_004655C0` may represent a request/limit transition or plausibility calculation. Its status bytes could be internal state; no basis to label them “torque valid.”
- Candidate frame bytes may encode state, signal, counter, or other content. Current payload distributions cannot distinguish these.

### Unresolved

- Exact semantics of `0x7FA916`, `0x7FB740`, `0x7FBB70..73`, and event `0x6E` status/state fields.
- Whether a separate module/peripheral transmits `0x108CF1F0`, and whether any internal torque estimate reaches its payload.
- Any relationship between P0087, an invalid torque value, TCM rejection, and U2023.
- Missing frame versus stale frame versus present-but-rejected frame during a real event.

## Recommended next Ghidra step

Use a fresh copy of the verified Ghidra project and recover decompiles plus complete references for `FUN_004655C0`, every reader/writer of `0x7FBB70..73`, and consumers of event record/state fields. Resolve the two comparison operands first. Then classify the low-level regions near `0x9C990` and `0x9CB50` using the correct MPC555 peripheral map, and trace identified CAN init/ISR/queue to payload stores. Do not infer CAN from MMIO address shape alone.

## Concrete passive car-capture test (only if separately authorized)

Do not inject frames or induce a fault. Before a naturally occurring event, save PCM/TCM DTCs and freeze frames without clearing codes. Passively capture all CAN IDs with high-resolution timestamps and capture-overrun/error counters across ignition-on, crank, stable idle, natural key-off, and safe restart. In parallel, record read-only PCM RPM/torque DIDs `0x128C`, `0x12BF`, `0x12C0`, `0x12C1`, and TCM engine-speed/current-torque/DTC values.

For `0x108CF1F0`, compare cadence, DLC, all raw bytes, and first timestamp of any change/gap against diagnostic-value changes and the first TCM DTC/`F` transition. A candidate marker requires repeatable byte/bit behavior correlated with a receiver rejection while full-length frames continue, plus authoritative signal mapping. A gap indicates possible missing communication; a frozen field indicates possible stale data. Neither alone proves invalid torque. Preserve raw capture and distinguish logger loss from ECU silence.
