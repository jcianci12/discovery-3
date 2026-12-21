# PCM CAN TX firmware trace — 2026-12-21
- Offline/read-only; image SHA-256 verified unchanged: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- DBC `can\rediscovery3.dbc` labels `0x108CF1F0` Engine_Data, 8 bytes, PCM TX; `Load_raw` byte 4 and `RPM_raw` bytes 5–6 BE. DBC documents candidate `/64` RPM scale only.
- DBC labels `0x17E80420` and `0x17D5FFF0` as no PCM TX entries; capture doc calls them coolant candidate and unclassified engine/load candidate, respectively.
- Raw image scan for exact 32-bit BE/LE constants `108CF1F0`, `17E80420`, `17D5FFF0`, `17B452B0`, `1544F9F0` found no occurrences. Direct-ID constant lookup therefore did not locate descriptors; packed/masked/generated IDs remain possible.
- No firmware TX descriptor table, cycle period, payload builder, or CAN-controller send path was recovered in this pass. PCM ownership of DBC Engine_Data is capture/DBC evidence, not firmware proof.
- Payload source mapping unresolved: no code evidence ties bytes 4–6 to internal `0x7FA9AA` RPM, load, `0x7FA920` torque setpoint, or `0x7FA93C` driver request; `/64` is not validated internally.
- No CAN payload fault/MIL/limp bit or message source was proven. P0087 event `0x2B`, reaction flags `0x7FBB00/01`, torque path and quantity `0x7FA506` are documented internally (see `B5_P0087_EVENT_TO_REPORT_TRACE.md`, `LUNA_P0087_CASCADE_REPORT2B_20261221.md`), but no CAN broadcast edge is established.
- Other observed IDs and candidate output signals remain unresolved as PCM TX; DBC also assigns wheel speed to ABS, transmission state to TCM, steering/yaw to ABS.
- Confidence: high for DBC/capture attribution and hash; low/none for firmware TX semantics or fault-field mapping. Next: inspect full CAN driver/configuration and generated-ID construction around firmware send routines, then trace payload stores back to RAM producers.
