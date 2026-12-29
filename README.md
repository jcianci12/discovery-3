# Discovery 3 (L319) CAN bus research

Tools and reverse-engineering notes for the Land Rover Discovery 3 / LR3 (L319)
diagnostic systems. The work targets the Ride Level Module (RLM) air suspension,
the high-speed CAN bus, and the JLR SDD diagnostic application.

This repository holds source code, research notes, and CAN captures from the
author's own vehicle. It does not hold JLR binaries, extracted archives, or EXML
data files. See [NOTICE.md](NOTICE.md).

Published article series: [TekOnline, Discovery 3 CAN Part 10](https://www.tekonline.com.au/discovery-3-can-part-10-exml-and-calibration/).

## Contents

| Folder | Purpose |
|---|---|
| `decrypt_exml.py` | Decrypt JLR SDD EXML files |
| `REVERSE_ENGINEERING.md` | EXML decryption analysis and evidence |
| `can/` | CAN capture, decode, graphing, and a DBC file |
| `uds/` | UDS diagnostic transport, DID scan, and signal decoders |
| `security/` | Diagnostic security access algorithm |
| `calibration/` | Suspension calibration harness and guided capture |
| `j2534/` | Pass-Thru (J2534) DLL sources: logger and CAN bridge |
| `tools/` | Static analysis helpers and Ghidra scripts |
| `docs/` | Decompile notes, capture status, and investigation records (index: `docs/README.md`) |
| `dongle/` | D3 OBD dongle (ESP32 dual-CAN OBD adapter): EasyEDA snapshot, Gerber/BOM/placement exports, fit-proxy STLs and g-code |
| `captures/` | Real CAN captures from the vehicle, gzipped where large |

Dongle design docs: [PCB history](docs/D3-OBD-DONGLE-PCB-2026-12-28.md),
[production readiness review](docs/D3-OBD-DONGLE-PRODUCTION-READINESS-2026-12-30.md).

## Requirements

- Python 3.10 or later
- `cryptography` Python package
- `pyserial` for the CAN and UDS tools
- Microsoft Visual C++ build tools for the `j2534/` sources

Install the Python packages:

```console
python -m pip install -r requirements.txt
```

## EXML decryption

EXML files are JLR SDD diagnostic configuration files. They are 3DES ciphertext
in ECB mode. Their decrypted content is XML.

Do not use the ciphertext prefix as a file signature. Encrypted EXML files often
begin with the bytes `F1 22 C4 66 2C 2B 2F F2`. That value is not a header. It is
the 3DES-ECB encryption of the first 8 plaintext bytes, `<?xml ve`, and every
EXML file starts with the same XML declaration. In ECB mode an identical
plaintext block always produces an identical ciphertext block. Read the first
block as a hint only. A file that starts with different bytes is not necessarily
a different format; it can be a copy that was encrypted twice.

Static analysis of `exml.exe` showed that the decrypt path uses Windows
CryptoAPI with a 24-byte `CALG_3DES` key and ECB mode. The program reads and
writes data in chunks. `decrypt_exml.py` reproduces the resulting 3DES-ECB
decryption and removes PKCS#5 padding.

Write decrypted data to a new file:

```console
python decrypt_exml.py input.exml output.xml
```

Check decrypted bytes against a known plaintext:

```console
python decrypt_exml.py input.exml --against known-plaintext.xml
```

Without an output path, the tool prints a text preview and the SHA-256 hash.
The tool never overwrites the input file.

The embedded EXML key is a file-format key. It is not a UDS diagnostic
security key, and it does not unlock an ECU.

### Verification

The implementation was compared byte-for-byte with decrypted files produced by
the original utility. These checks passed:

| Input | Plaintext size | Plaintext SHA-256 |
|---|---:|---|
| `Security .exml` | 62,889 bytes | `c592e08a3d2bddcda08d51597a9e71057e56f1da8dc7be72c94f591287fa4fdd` |
| `MDX_RLM.exml` | 1,027 bytes | `af82060c4092dbe194caea5b51a9e8ee73f57ba9e969b3616d959dd187af633b` |
| `MDX_RLM_test.exml` | 1,032 bytes | `78595f44f1c0e428ab75873d8814611fb630d23b544b089a63765e3c4383bea1` |

Source EXML files and decrypted files are not included. Use files that you are
authorized to access.

## CAN bus

`can/d3can.py` captures and decodes high-speed CAN traffic at 500 kbps with
29-bit identifiers. `can/can_signal_viewer.py` serves a browser dashboard.
`can/can_graphs.py` plots recorded signals. `can/rediscovery3.dbc` defines the
known signals.

Run the capture tool:

```console
python can/d3can.py --help
```

## UDS diagnostics

`uds/uds_rlm.py` implements ISO-TP transport over the OBD-II 29-bit path. It
provides a DID scanner, a security unlock step, and a read-only probe mode.
`uds/d3_signal_decode.h` holds the pure signal decoders shared with the
firmware build.

Start with the read-only probe. Read `docs/OBD29_READONLY_PROBE.md` before you
send write requests to a vehicle.

## PCM P0087 and rail-pressure reverse engineering

Offline analysis of the L319 2.7 TDV6 PCM image (`NNV505100`) is in
`docs/`. The current findings are summarised in
[docs/FMEM-P0087-REACTION-TRACE-2026-12-20.md](docs/FMEM-P0087-REACTION-TRACE-2026-12-20.md)
and indexed in [docs/README.md](docs/README.md).

- Internal rail-pressure target: RAM `0x7FA4AA` (prefilter `0x7FA4A8`), compared directly with normalized sensor `0x7FA4AE`.
- OBD PID `0x23` reports actual pressure from `0x7FA450`; its converter (`out = (in * 625) >> 11`, `0.1 bar/bit`) proves the normalized sensor/target scale is approximately `0..2000 bar`.
- Target maps: state-2/idle-like path uses D564 (RPM-like x temperature-like, ~244-444 bar); state-8/driving path uses the `FUN_00459D70` torque/RPM map family (~244-1945 bar normalized). State 4 holds the target.
- P0087 event `0x2B` tracing covers monitor qualification, DTC queue insertion, and OBD Mode 03 reporting.
- P0087 reaction reaches final torque request `0x7FA920` and requested injection quantity `0x7FA506` via 4100-rpm candidate `0x7FA6CA` and fault curve `0x40D90C` (`0x7FA928`) → `FUN_0043FE7C` → `0x7FA956/954/958` → `FUN_0043F08C`. Delivered injector actuation remains unproven.
- Fuel temperature has no direct P0087 qualifier input; `0x7FBE92` is a separate temperature-like input feeding event `0x31`.
- Fuel-supply side: requested injection quantity `0x7FA506` is summed from six `FUN_00432910` components and feeds rail-valve request logic; `0x7FA7EC` can force it to zero. VCV/PCV overrides are `0x7F8A46/48` and `0x7F8A42/44`; SDD PCM086 identifies a PCM J4 fuel-pump-relay signal, but the firmware command path is unresolved.
- Torque monitoring: requested torque chain is exposed by `0x12BF/0x12C0/0x12C1` (`0x7FA93C -> 0x7F9DA2 -> 0x7FA920`); no proven delivered-torque variable or mismatch DTC found. `FUN_004655C0` is a candidate comparator (`0x7F9DA2` vs `0x7FA916`/`0x7FB740`) with unresolved inputs/flags.
- CAN outputs: only DBC-assigned PCM frame is `0x108CF1F0` Engine_Data (RPM candidate bytes 5:6, unverified `Load_raw` byte 4); no proven MIL/fault/torque-limit bit, and the P0087 capture is diagnostic-only. Other engine-related candidates `0x17E80420`/`0x17D5FFF0` lack PCM-origin proof.
- U2023 invalid-torque investigation: no confirmed CAN torque signal/validity encoding or firmware TX path yet; `0x108CF1F0` remains strongest PCM engine-data candidate. Missing-frame versus invalid-value cause unresolved; needs full-bus capture across a `F`/U2023 event.
- Limp-mode documentation review: JLR handbook/workshop-manual language and field reports summarised in [docs/P0087-LIMP-MODE-EXTERNAL-EVIDENCE-2026-12-22.md](docs/P0087-LIMP-MODE-EXTERNAL-EVIDENCE-2026-12-22.md): >85°C fuel-temperature derate and severe rail-pressure fail-safe are documented; severity is not by itself evidence of a firmware bug.
- Offline target simulators: `tools/pcm_target_sim/` provides partial Python models for the D564 idle map/selector path and the eight 16x16 driving target maps. They require a local `NNV505100.bin` and leave unresolved runtime state as `UNKNOWN`.

## J2534 pass-through

`j2534/` builds two replacement `monpj432.dll` variants:

- `monpj432_mitm.c` logs traffic and forwards it to the real driver.
- `monpj432_lilygo.c` bridges traffic to a LilyGO ESP32 CAN interface.

Build with the supplied batch files. Read `j2534/README.md` and
`j2534/MITM_README.md` before you install either DLL into a VM.

## Safety and scope

- This work ran on a bench ECU and a stationary vehicle. Do not replay a
  calibration sequence while the vehicle is moving.
- The calibration harness defaults to read-only. Keep the safety gates enabled
  until you verify the captured sequence.
- 3DES-ECB is legacy cryptography. This tool reproduces an existing file
  format. It is not suitable for protecting new data.

## License

Source code in this repository is available under the MIT License. See
[LICENSE](LICENSE). JLR SDD, its DLLs, EXML data, and related components remain
the property of their respective owners and are not redistributed here.
