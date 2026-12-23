# Discovery 3 Capture Signal Status

> **Correction 2026-12-23:** the `0x108CF1F0` RPM candidate below is rejected;
> paired OBD PID 0C logs disagree. Verified candidate is `0x17BDFFE0`
> (raw `((b2&0x1F)<<8)|b3`, 39 pairs within 18 rpm). See
> [Gearbox F cascade](GEARBOX-F-CASCADE.md) and the updated DBC.


Date: 2026-10-08
Evidence: `../Archive/rediscovery3.dbc`, `../Archive/drive-capture.txt`, `../Archive/baseline-now.txt`, `../Archive/test-live.txt`, and the archived LilyGO OBD request capture.

## Signals found in existing captures

| Signal | CAN ID (extended) | Decode evidence | Status |
|---|---:|---|---|
| Engine speed candidate | `0x108CF1F0` | The DBC defines `RPM_raw` as a 16-bit big-endian field at payload bytes 5-6 and comments `/64`. The 8-minute `drive-capture.txt` has 1,475 frames: raw `0xC821` occurs 1,047 times (`800.52 rpm` by the candidate scale); the remaining raw values span 545-8,481 (`8.52-132.52 rpm`). | Consistent with an idle value and a low/decay sequence, but the capture has no samples above `800.52 rpm`. The factor and operating range are not validated. |
| EAS temperature-related raw value | `0x17C404B0` | The DBC defines `Temp_Value` as payload byte 1. The long capture has 1,514 frames with raw values `0x59-0x67` (89-103). | Keep raw-only. The variation supports the DBC's temperature-related label, but sensor identity and units are unknown; do not show as engine oil temperature or Celsius. |
| Coolant-temperature candidate | `0x17E80420` | `drive-capture.txt` contains 155 frames. Payload byte 1:2 behaves as a counter, increasing from `0x0148` to `0x026E` with no decreases. Payload byte 3 changes gradually through `0x4D`-`0x50` (77-80 decimal). This is consistent with engine warm-up, but there is no paired OBD/UDS coolant reply or independent thermometer reading. | Stronger coolant candidate, still unconfirmed. Dashboard exposes payload byte 3 as raw only; do not label it Celsius or use it as oil temperature until correlated. |
| Unclassified engine/load candidate | `0x17D5FFF0` | `Archive/NEXT_STEPS.md` labels it “engine temp or fuel rate” based on bytes 5-6 varying with load. In `drive-capture.txt`, it occurs 1,150 times; byte 4 spans `0x01-0x10`, byte 5 `0x68-0xEB`, byte 6 is mostly `0x03` with occasional `0xC3`, and byte 7 is fixed at `0x80`. The payload layout and scale are unknown; bytes 4-6 have low linear correlation (absolute Pearson <0.12) with the captured `0x108CF1F0` RPM raw field in this file. | Unclassified. Variation alone does not establish temperature, fuel rate, or oil temperature. Do not decode or display as a vital without controlled correlation or a definition. |
| OBD PIDs 0C / 5C / 05 | — | Archived captures contain no frames beginning with `41 0C`, `41 5C`, or `41 05`. `drive-capture.txt` does contain 18 frames `ID=0x17BDFFE0`, DLC 5, beginning `41 40`; each has only three following bytes and those bytes vary between frames. A standard PID `40` support response needs four bitmap bytes, and PID `5C` is represented by bit `0x10` in the fourth byte. No matching request was captured. The file `can_obd_request_2026-05-06_pid_0c.txt` documents issuing `obd 0C`, but not a positive reply. | The `41 40` frames cannot establish standard PID support or PID `5C`; standard OBD RPM, oil temperature, and coolant temperature remain unconfirmed by these captures. |

The archive has useful CAN data for RPM and EAS temperature investigation, but it does not prove an engine-oil-temperature signal. `d3_signal_decode.h` provides receive-only candidate decoders for the two DBC signals. The long capture does not validate RPM scaling at normal driving speeds. Oil temperature still needs a successful read-only OBD/UDS response or a correlated passive capture and verified scale.

Ghidra tracing of `SA_Arccalibration_01.dll` adds a verified SDD coolant-temperature path: DID `0xF405`, read through `ISO14229_ReadDataByIdentifier`, with the first data byte converted as `A - 40 °C`; the surrounding UI key is `@J_I_ENG_COOL_TEMP`. The expected complete UDS response is `62 F4 05 A`. This is coolant, not oil temperature.

SAE J1979 defines Mode 01 PID `0x5C` as engine oil temperature, with `A - 40 °C` conversion. This standard OBD PID remains available as a supported-only read in the firmware. Extending SDD's `F405` coolant DID to a hypothetical `F45C` is not supported by SDD code, so that inferred UDS DID has been removed from the firmware and is not treated as an oil-temperature path. PID `5C` support and a positive response still need confirmation on this vehicle ([SAE J1979, PID 5C](https://www.autonerdz.com/yabbfiles/Attachments/1979v3.pdf)).

The header also contains receive-only decoders for reassembled SAE J1979 Mode 01 positive responses: PID `0C` RPM uses `((A*256)+B)/4`; PIDs `5C` oil temperature and `05` coolant temperature use `A-40 °C`. These formulas describe the standard response format, not confirmed Discovery 3 support. SAE J1979 defines PID `5C` as engine oil temperature when the control module uses that parameter; vehicle support must be checked before displaying a value. The archived capture currently has no matching positive replies.

The LilyGO browser dashboard has separate, clearly qualified passive CAN tiles for the `/64` RPM candidate, the raw coolant candidate byte from `0x17E80420`, four EAS height counts, compressor state (`0x20` on / `0x24` off per the DBC comments), and the raw transmission state (only `0` is annotated P/N). It also has SDD UDS tiles for coolant DID `F405`, RPM DID `F40C`, and raw pressure DID `3B68`. No SDD oil-temperature DID has been established. CAN addressing and live replies are not yet confirmed. The decoder definitions are in `C:\Users\jcian\lilygo-can-sniffer\include\d3_signal_decode.h`; the receive-to-dashboard mapping is in `src/main.cpp`. The CAN readings are raw/candidate values, not verified oil/coolant signals or physical height units.

## Comparison with SDD decompilation

Ghidra found SDD engine-calibration code reading UDS DID `0xF40C` as a two-byte big-endian engine RPM value. That is a separate diagnostic data path from broadcast CAN ID `0x108CF1F0`; the SDD flow's threshold check is not enough to establish the CAN factor or a dashboard request sequence. The same function starts calibration routine `0x4004`; that write/control operation must not be copied into a read-only display.
