# UDS read-only access to TCM and ABS (2026-12-23)

**Correction:** [Recovered SDD evidence and updated first contact procedure](GEARBOX-F-CASCADE.md). The initial extraction below was incomplete. TCM target 18 has L319 support; ABS target 28 remains speculative. A reply alone cannot prove module identity.

## Purpose

Prepare read-only UDS communication with the Discovery 3 transmission control
module (TCM) and ABS/DSC module so the next vehicle session can record their
identity, DTCs and live DIDs alongside PCM data.

## SDD evidence reviewed

Extracted SDD 130 tree:
`C:\Users\jcian\AppData\Local\Temp\opencode\sdd130_files\Program Files\JLR\IDS`.

- `Xml\L319_200400\PCM.exml.decrypted`, `L319_201000\PCM.exml.decrypted`,
  `L319_201000\MDX_PCM.exml.decrypted` and
  `SPA\JLR5E\WORKING\L319MY07\pids\PCM.xml` are the only module definitions in
  the extraction. All declare the 29-bit VERONA pair `srcId="0x18"
  targetId="0x10"`, matching the live PCM IDs `0x18DA10F1` / `0x18DAF110`.
- No TCM, ABS, GEM or other module PID/EXML files are present. A scan of the
  extracted `.xml` and `.decrypted` files found no TCM/ABS diagnostic address
  or DID table. The 2.4 MB `SDD\data\en\odyssey-deliverable\L319_MY05_00.xml`
  contains procedure text (for example `L3XX_TCM02`/`TCM03` pinpoint titles)
  but no CAN addresses or live-data DIDs.
- The full SDD VM/extraction is not available on this host, so TCM/ABS live
  data definitions cannot be derived from SDD offline yet.

## Address derivation and confidence

The PCM pair proves the request/response pattern on this vehicle:
request `0x18DA<target>F1`, response `0x18DAF1<target>` with target `0x10`.

| Module | Request ID | Response ID | Basis | Confidence |
|---|---|---|---|---|
| PCM | `0x18DA10F1` | `0x18DAF110` | VERONA EXML + live vehicle read (F188 = `NNV505100`) | Verified |
| TCM | `0x18DA18F1` | `0x18DAF118` | JLR/Ford 29-bit convention, target `0x18`; public JLR/ELM327 reports | Unverified on this vehicle |
| ABS/DSC | `0x18DA28F1` | `0x18DAF128` | JLR/Ford 29-bit convention, target `0x28`; common UDS ABS address | Unverified on this vehicle |

First contact procedure: send one `22 F188` request to each candidate pair.
A positive response proves the module. A negative response (`7F 22 xx`) also
proves a module answered at that address. Silence is not proof of absence until
adapter health and ignition state are confirmed. Do not change to a scan loop
or retry aggressively.

## Tool

`uds/uds_module.py` (new). Read-only by construction: it sends only service
`0x22` (ReadDataByIdentifier) and service `0x19 0x02 0xFF`
(ReadDTCInformation, reportDTCByStatusMask). It has no code path for session
change, security access, writes, clear DTC, reset, routine control, tester
present or transfer services.

Capabilities:

- `--module pcm|tcm|abs` presets, or `--tx-id`/`--rx-id` override.
- `--ident` reads identity DIDs (`F180`, `F181`, `F187`, `F188`, `F189`,
  `F18A`, `F18B`, `F18C`, `F190`-`F195`, `F197`), printing raw hex and ASCII.
- `--did <list>` reads specific DIDs.
- `--dtc` sends `19 02 FF` and decodes 3-byte UDS DTCs plus the status byte,
  including a failure-type string, for example `P0087` status `0x2F`.
- `--json` for machine-readable output; `--self-test` runs offline assertions.
- Reuses the LilyGO serial protocol and ISO-TP flow-control receive path used
  by the existing PCM probe (`filter diag` accepts diagnostic response IDs with
  mask `0x1FFFFF00 == 0x18DAF100`, which includes `0x18DAF118` and
  `0x18DAF128`).

Usage:

```console
python C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\uds\uds_module.py ^
  --port COMx --module tcm --ident --dtc
python C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\uds\uds_module.py ^
  --port COMx --module abs --ident --dtc
```

## Not yet available

- TCM and ABS live-data DID lists. SDD extraction does not include them; the
  next source is a live identity read, then a read-only DID sweep or a UDS
  read sequence captured from a scan tool.
- ABS and TCM DTC meaning tables. The reader decodes the DTC code and status
  byte; understanding the specific failure needs JLR documentation or SDD text.

## Safety

Stationary, read-only. No frame injection on a moving vehicle. No DTC clear
before saving all-module codes and freeze frames. No security access or
session change. If a module answers unexpectedly or the adapter drops, stop
and record the state.
