# Read-Only 29-Bit OBD Probe and Vitals UI

The archived `obd 0C` attempt used 11-bit functional CAN ID `0x7DF` and produced no recognizable OBD positive response. The LilyGO sniffer firmware now has an `obd29 <pid>` command and browser controls that send standard Mode 01 requests using the 29-bit functional OBD ID `0x18DB33F1`.

ISO 15765-4 defines `0x18DB33F1` as the 29-bit functional OBD request ID and `0x18DAF1xx` as the physical response ID pattern ([ISO 15765-4:2011/Amd.1](https://preview.sist.si/sist-preview/59867/f2037a509c12412286d5010b5b800e5f/ISO-15765-4-2011-Amd-1-2013.pdf)). This is a standards-based addressing attempt; it does not prove that the Discovery 3 PCM responds to it.

## Touch browser workflow

The ESP32 keeps its listen-only default. Open the LilyGO web page on a touch device, tap **Enable OBD TX**, then tap **Start live polling**. The poller requests support PID `40` automatically, retrying every five seconds while support is unknown. PID `5C` is polled only after a complete positive PID `40` response reports it supported. PID `5C` is in the `41-60` range; in the PID `40` support bitmap, its support bit is `0x10` in the fourth bitmap byte. PID support `00` remains available as a manual request.

The web dashboard decodes standard single-frame OBD responses for PIDs `0C` (RPM), `05` (coolant), and `5C` (oil temperature), with the standard formulas:

- PID `0C`: `((A * 256) + B) / 4` RPM
- PID `05`: `A - 40 °C`
- PID `5C`: `A - 40 °C` ([SAE J1979, Table B73](https://www.autonerdz.com/yabbfiles/Attachments/1979v3.pdf))

A reply value remains displayed with its age; it is never presented as live after it becomes stale. The coolant tile accepts the SDD-derived UDS DID `F405` positive response (`62 F4 05 A`), decoded as `A - 40 °C`. The browser can manually read DIDs `F405`, `F40C`, and `3B68`; each request is `03 22 DID-high DID-low` to the entered 11-bit ID, with the response expected at request ID + 8 following the SDD 11-bit physical-channel logic found in Ghidra. The ECU request ID must be recovered from the vehicle XML; the field is now blank until supplied. For DID `F40C`, Ghidra found a two-byte big-endian value labelled `EngineRpm`, checked against 5200 and 6800 RPM thresholds; the dashboard shows it in a separate SDD RPM tile without applying an additional factor. DID `3B68` returns a two-byte value SDD calls `Pressure`; it is shown raw because the sensor identity and units are unknown. PID `5C` is the standard OBD oil-temperature tile and is polled only if the PCM reports it supported. No SDD oil-temperature DID has been confirmed; the earlier inferred `F45C` probe was removed from the firmware.

Passive CAN cards also show the DBC RPM `/64` candidate, raw byte 3 from coolant-candidate CAN ID `0x17E80420`, EAS height sensor bytes as raw counts, the DBC compressor state codes (`0x20` on, `0x24` off), and the transmission state byte (only state `0` is annotated P/N by the DBC). In one drive capture, byte 1:2 forms a counter from `0x0148` to `0x026E`, while byte 3 changes from `0x4D` to `0x50`; this is consistent with warm-up but not independently confirmed as coolant or Celsius. These cards update only when those exact extended CAN IDs arrive. The RPM factor is unverified; height counts have no length conversion; nonzero transmission states are left unmapped.

Tap **Start live polling** for periodic PID requests. It requests PID support `40` first while the support state is unknown, then cycles through RPM and coolant; it adds oil temperature only after a complete positive support response (`41 40 A B C D`) reports PID `5C` as supported. An incomplete response or no response leaves support unknown and the poller retries after five seconds. Tap **Stop polling** or **Listen only** to stop requests. The individual request buttons remain available for manual reads. Raw frames remain visible in the table. The decoder currently handles single-frame replies only, which covers these small PID responses.

For SDD-format values, enter the 11-bit request ID and tap **Start SDD live reads**. The firmware alternates only the DLL-confirmed DIDs `F405` coolant and `F40C` RPM, about once per second each. It stops OBD polling when SDD polling starts, and vice versa. `3B68` remains a manual raw read. The address must come from the matching SDD vehicle XML before sending.

## Firmware files and verification status

- `C:\Users\jcian\lilygo-can-sniffer\src\main.cpp` adds the 29-bit OBD request path, configurable manual UDS F405/F40C/3B68 reads, touch browser controls, single-frame response decoding, and age-labelled diagnostic and passive CAN tiles.
- Manual SDD reads are allow-listed to DIDs `F405`, `F40C`, and `3B68`; their actual responses and the candidate CAN addressing still need live confirmation.
- Manual UDS reads use a configurable 11-bit request ID and leave the field blank until the address is recovered from SDD's vehicle XML.
- Periodic OBD polling is opt-in; after enabling TX and starting CAN in normal mode, it requests PID support `40` itself and polls PID `5C` only when the complete support bitmap confirms it.
- Periodic SDD polling is opt-in and limited to F405 coolant and F40C RPM; it also requires enabling TX and starting CAN in normal mode.
- `C:\Users\jcian\lilygo-can-sniffer\include\d3_signal_decode.h` contains the pure decoders.

These source changes have **not been compiled or flashed**. No live vehicle response has yet confirmed PID support or oil temperature.
