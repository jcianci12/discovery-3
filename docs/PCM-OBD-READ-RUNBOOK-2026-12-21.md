# PCM OBD read runbook + firmware UDS service map (Lane B, 2026-12-21)

Scope: offline static analysis of `NNV505100.bin` (base `0x80000`, SHA-256
`7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`) and
preparation of a read-only car script. No car, COM port, serial monitor, ECU
write, seed/key request, or network access was used by this lane.

## 1. Ready-to-run car script

New file (no existing script modified):

`C:\Users\jcian\lilygo-can-sniffer\scripts\pcm_obd_read.py`

SHA-256 (round 5): `69a143a78a3816cbaf4d0c1aab3fde61cfab2aae1239a40774452114b47023b0`
(round 4 hash was `841c230e1a78dcbe28bc95e19d4b403d7291e44722fd8d0482c17c844786c10f`;
round 2 hash was `550f583ce72aff2e2f26a63475617d194cd108ea6a4019698ce1ed8091bee330`;
round 1 hash was `e94ac0b5babbe432718b3cdd4aeda118b19db96d63770ccfba874459ddd06fd7`)

It reuses the proven transport in `probe_pcm_config.Probe` (CH9102 auto-detect,
115200 serial, CAN 500 kbps, pins 27/26, `filter diag`, request `0x18DA10F1`,
response `0x18DAF110`). It adds the missing ISO-TP **send** path for a 10-byte
request (First Frame -> Flow Control -> Consecutive Frame) and robust multi-frame
receive reassembly.

Read-only guarantee: the script sends only `22 F1 88`, `22 16 71` (rail pressure
sensor DID, added round 5), and `23 44 <addr4> <size4>`. The `22 16 71` result is
informational; a negative or missing answer does not stop the `0x23` probes. It
contains no `0x27`, `0x2E`, `0x2F`, `0x31`, `0x34`, `0x35`, `0x36`, `0x37`,
`0x11`, `0x14`, or `0x10` request. No key, write, erase, routine, reset, or
session change.

Round 4 adds an offline decode of known RAM locations from bytes already
collected during the dump. It sends no additional requests. The console and
report JSON include `known_ram_decoded` for PCV duty (`0x7FA454`), VCV duty
(`0x7FA452`), fuel temperature before/after FMEM (`0x7FBEA2`/`0x7FBEA3`),
rail pressure sensor raw (`0x7FA7DA`, candidate SDD scaling only), requested
fuel mass (`0x7FBE38`), driver requested torque raw (`0x7FA93C`), and swirl
valve raw (`0x7F9F78`). Values absent from the collected blocks are omitted.
Each entry states its scaling and whether it is live-confirmed, candidate, or
raw-only.

### Offline self-test

```powershell
python C:\Users\jcian\lilygo-can-sniffer\scripts\pcm_obd_read.py --self-test
```

Result (offline, no serial port opened): exit 0, output:

`SELF-TEST PASS: request encoding, DID 0x1671 parse, ISO-TP segmentation/reassembly, NRC handling, known-RAM decode, SHA-256. No serial port opened.`

The self-test checks: 10-byte request encoding `2344007fa7da00000002`; firmware
address-filter acceptance/rejection; VBF manifest coverage parsing; `22 16 71`
positive/negative/timeout/wrong-DID parsing; multi-frame
response reassembly; First Frame -> Flow Control -> Consecutive Frame send;
positive `0x63` parse; negative `7F 23 13` NRC parse; known-RAM decode; SHA-256
vector.

### Car procedure (owner)

1. Ignition ON, engine OFF. Do not start the engine during the read.
2. Plug the LilyGO CH9102 USB-CAN adapter into the car OBD connection and the
   laptop USB. Confirm no serial monitor, terminal, or other script is using the
   adapter port.
3. Run:

```powershell
cd C:\Users\jcian\lilygo-can-sniffer
python scripts\pcm_obd_read.py --wait 300
```

Optional: `--port COM27` (actual port), `--out <directory>`, `--probe-only`
(identity + DID `0x1671` + the two `0x23` probes only), `--timeout 3.0`, `--chunk 254`.

4. Expected console progress:

- `Adapter port: COMxx` and `Read-only mode: ...`
- `PCM identity: NNV505100 | 62 F1 88 4E 4E 56 35 30 35 31 30 30 ...`
- DID probe: `Reading DID 0x1671 (rail pressure sensor, candidate scaling)...`
  followed by `OK 0C xx = ... bar (candidate)` (positive `62 16 71 xx xx`), or a
  clear NEGATIVE/timeout line. This is informational only.
- Probe 1: `0x007FA7DA` size 2 (rail pressure sensor RAM, DID `0x1671` source).
  Expected if the route works: `OK 2 bytes: xx xx` (positive `0x63` response).
- Probe 2: `0x00150000` size 4 (first allowed 64 KB memory window; outside the
  VBF blocks, so its real content is unknown and the reference image is 0xFF).
  Expected if the route works: `OK 4 bytes: xx xx xx xx`.
- If either probe is positive: `Read path confirmed (0x63 positive response).`
  The script then reads the three firmware-allowed ranges and saves output:
  - `0x150000-0x15FFFF` (65,536 bytes)
  - `0x7F8000-0x7FE4D4` (25,813 bytes)
  - `0x7FE55C-0x7FFFFF` (6,820 bytes)
- If both probes fail: it stops (exit 4) and saves a JSON report with the exact
  negative responses or timeouts. It does not try writes, security, or routines.

5. Output files (default directory):

`C:\Users\jcian\lilygo-can-sniffer\captures\obd_read\`

- `pcm_obd_read_<timestamp>.json` — full report: identity, `did_1671`, probe
  raw responses, NRC decode, block map, failed chunks, `known_ram_decoded`,
  SHA-256 of saved bytes, and reference comparison.
- `pcm_obd_read_<timestamp>.bin` — concatenated raw bytes from successful blocks
  (present only when bytes were read; block addresses/lengths are in the JSON).

6. What to send back: the complete `captures\obd_read\` folder contents (both
   `.json` and `.bin`, if created) plus a copy of the console text or a
   screenshot. If it stops early, send the JSON and console text.

### Reference comparison (important)

The reference image is
`C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin`
(SHA-256 above). Its VBF blocks cover `0x80000-0x807FF`, `0x81400-0x14FFFF`,
`0x160000-0x17FFFF`, `0x400000-0x47FFFF`, `0x840000-0x87D0FF`, and
`0x87FF40-0x87FF7F`. The firmware `0x23` filter only permits `0x150000` and RAM
windows, which are 0xFF gap fill in the combined reference image. The script
therefore reports per-block SHA-256 and byte match/mismatch against the
reference with `in_programmed_vbf_blocks=false` and a caveat; mismatches there
are expected and are not a read failure. A full firmware image dump from
`0x80000-0x14FFFF` is **not** available through this `0x23` filter.

Important nuance for the `0x150000-0x15FFFF` window: the combined reference
image is 0xFF there only because neither VBF block covers it. The image does
contain data words equal to `0x00150000` at `0x40B248` and `0x40BA98`, plus
`0x00154000` at `0x40BB54`, and a generic 64 KB boundary table at
`0x411C88`/`0x411D68` also lists `0x00150000-0x0015FFFF`. The meaning of the
first three references is not decoded, but do not assume the real PCM flash is
empty or erased there. A real-car `0x63` reply from this window is new data,
not merely a reference mismatch; keep the raw bytes and examine them.

### Safe abort conditions

Stop with Ctrl+C and close the script if any of these occur:

- smoke, unusual smell, heat, or visible wiring/connector damage;
- dashboard warning lamps change unexpectedly, or the engine starts/cranks;
- battery voltage falls quickly or the vehicle electrical system resets;
- adapter disconnects/re-enumerates, or PCM stops answering;
- anything feels unsafe.

The script changes no ECU state. Do not retry security seeds/keys, do not send
`0x27`, `0x31`, or flash services, and do not leave ignition ON for a long time
without a charger. If the adapter is not found, check Device Manager for CH9102
and use `--port COMx`; if F188 gives no answer, check ignition, CAN wiring, and
close other serial clients.

## 2. Firmware UDS service map (NNV505100)

### Dispatch table found

A 22-entry service dispatch table is at `0xADDEC` (entries 12 bytes:
`[handler pointer BE4][SID][7 flag bytes]`; header pointers at `0xADDE0` ->
`0xADDE8`, `0xADE4` -> `0xADDEC`; bytes at `0xADDE8` = `01 02 03 60`; table ends
at `0xADEF4`). The per-session/security meaning of the 7 flag bytes was not
decoded this round. Service presence below is from this table plus decompiled
handlers; live observations are labelled separately.

| SID | Name | Handler | Static findings |
|---|---|---|---|
| `0x01`-`0x09` | OBD modes I-IX | `0x9748C` (same handler) | Nine entries. Live Mode 01 works (PID `0x23` rail pressure, PID `0x0C` RPM). |
| `0x11` | ECUReset | `0xA68C8` | Checks total length 2; accepts subfunction low 7 bits = 1 (`01`/`81`); safety/state checks; reset path. **Never sent by script.** |
| `0x14` | ClearDiagnosticInformation | `0xACD00` | Total length 4; group validation call; state-changing. **Never sent.** |
| `0x19` | ReadDTCInformation | `0xAC5A4` | Subfunctions `01`-`06`, `0A` implemented in handler; live `19 02 FF` works and reports P0087 status. |
| `0x22` | ReadDataByIdentifier | `0xA8328` -> `0xA8000` | Total request length odd, 3..`0x29` (1..20 DIDs); loops the 88 records at `0xAE020` (identical copy at `0xAE5D8`; a distinct 30-record table at `0xAEE24` is not a copy — see round 5); NRC `0x13` bad length, `0x31` unknown DID, `0x33` security-gated DID. Live-confirmed DIDs include `F188`, `1297`, `1298`, `168E`, `1412`, `1294`, `1126`, `12BF`. |
| `0x23` | ReadMemoryByAddress | `0xA991C` -> `0xA9858` | **Custom 10-byte format**, see below. **Main read route prepared this round.** |
| `0x27` | SecurityAccess | `0xA9BA4` | Levels `0x01`/`0x02` and `0x61`/`0x62` only, see below. **Never sent.** |
| `0x2A` | periodic identifier control | `0xAA2CC` | Subfunctions 1..4, checks `0xF2xx` identifiers, up to 30 slots; state-changing. **Never sent.** |
| `0x2C` | periodic/dynamic read helper | `0xA8FA4` | Subfunctions 1..3, validates `0xF2xx` identifiers and returns data; not used. |
| `0x2E` | WriteDataByIdentifier | `0xAAC20` | Write path; checks session/security and DID. **Never sent.** |
| `0x2F` | InputOutputControlByIdentifier | `0xA6A7C` | Uses control table at `0xADEF4`; actuation/state-changing. **Never sent.** |
| `0x31` | RoutineControl | `0xACDAC` | Five routine IDs, see below. All are control/service routines, not a general memory-read routine. **Never sent.** |
| `0xBA`, `0xBB` | unknown/legacy | `0xAD62C`, `0xAD638` | Table entries exist; handlers are tiny/unrecognized snippets ("No function contains target" in Ghidra). Purpose unknown; not sent. |

Not present in the 22-entry table: `0x10`, `0x34`, `0x35`, `0x36`, `0x37`,
`0x3D`, `0x3E`. `0x10`/`0x3E` are handled outside this table: live `10 03` ->
`50 03 00 64 17 70` and `10 01` succeeded. `0x35` live returned `7F 35 11`
(serviceNotSupported), matching its absence. No RequestDownload/TransferData/
RequestTransferExit or upload handler was found in the application dispatch
table; no firmware read/write flash path was established.

### `0x23` ReadMemoryByAddress (key finding)

Handler `0xA991C` requires total request length **10** and decompiles to:

```text
23 44 <address: 4 bytes big-endian> <size: 4 bytes big-endian>
```

`0x44` is ASCII `D`. Size must be 1..`0xFE` (254). The helper `0xA9858` checks
the address range against the three-entry table at `0xAEB90`:

| Index | Start | End | Size |
|---|---|---|---|
| 0 | `0x00150000` | `0x0015FFFF` | 64 KB |
| 1 | `0x007F8000` | `0x007FE4D4` | 25,813 bytes |
| 2 | `0x007FE55C` | `0x007FFFFF` | 6,820 bytes |

If in range, it returns positive `0x63` + `size` bytes (up to 254 per request).
This explains the earlier live `0x23` results: standard ALFID encodings are not
10 bytes, so the handler returned NRC `0x13`. The earlier `0x24` send failure was
transport truncation, not ECU evidence. No security bit is checked in the
`0x23` handler itself. `0x23` is allowed in default session by the script's
probe design; if the real car still returns `7F 23 13`, send the report back
without trying other services.

### `0x27` SecurityAccess levels

Handler `0xA9BA4` (never sent by this round's script):

- Odd subfunction = request seed, even = send key; total request length must be
  exactly 2 for seed and 5/6 for key.
- Level `0x01` seed -> subfunction `0x02` key: 3-byte key compare; transform
  initial value `0xC541A9` (matches prior SDD `ModuleSecurityAccess.dll`
  analysis); success sets security flag bit `0x04`.
- Level `0x61` seed -> subfunction `0x62` key: 4-byte key compare against bytes
  at `0x6934..0x6937`; success sets security flag bit `0x08` (also requires
  extended session `0x03` for routines that check it).
- NRCs seen in handler: `0x13` wrong length, `0x31` unsupported level/subfunction,
  `0x24` requestSequenceError, `0x37` requiredTimeDelayNotExpired, `0x35`
  invalidKey. Failed keys increment lockout/delay counters (3 attempts -> delay
  10; 6 attempts -> delay 150 in handler variables). **Do not send seeds/keys or
  try to unlock; lockout risk.**
- SDD plugin logs request `27 05`, `27 11`, `27 13`; this handler does not
  accept those levels. The mismatch is unresolved (SDD may use another path or
  a different module/session). No key or seed was sent here.

### `0x31` RoutineControl routine IDs

Routine table at `0xAEF8C`, 5 entries of 24 bytes: `[RID u16 BE][2 pad/flag
bytes][5 handler pointers: security check, condition check, start(0x01),
stop(0x02), requestResults(0x03)]`; count byte at `0xAF004` = 5.

| RID | Security pointer | Condition pointer | Start | Stop | Results | Assessment |
|---|---|---|---|---|---|---|
| `0x0409` | `0xA4524` requires security bit `0x04` (level `01`/`02`) | `0xA44EC` (snippet) | `0xA4530` | none | `0xA465C` | Control/service routine with 8-byte parameter/result block. Purpose not proven. |
| `0xF000` | `0xA4768` requires bit `0x08` + extended session (`session==3`) | `0xA4798` (`r13-0x4403`) | `0xA47A0` | none | none | Start expects total length 5, argument 0 or 1, calls `FUN_00098840(0/4)`. Control routine. |
| `0x4003` | none | `0xA4A78` | `0xA4A90` | `0xA4B78` | `0xA4C58` | Start/stop/results; calls `0xA7F0C`/`0xA7F4C`/`0xA7F8C`; supports `0x78` pending. SDD descriptor names `0x4003` vehicle speed limit (Lane A doc). State-changing. |
| `0x400C` | none | `0xA4960` | `0xA4978` | `0xA4A04` | none | Start/stop; calls `0x915D4` and `0xA4848`; SDD descriptor names `0x400C` lift pump reset (Lane A doc). State-changing. |
| `0x400F` | none | `0xA4CF8` | `0xA4D3C` | none | none | Start requires argument 0, calls `0x92C20`; purpose unresolved. |

Conclusion: none of the five routine IDs is a documented/general read-memory
routine. Do not send any `0x31` request on the car from this evidence.

### Mapped-but-needed static locations

- Service dispatch table: `0xADDEC`..`0xADEF3`; handlers listed above.
- `0x23` handler: `0xA991C`; memory copy/range check: `0xA9858`; range table:
  `0xAEB90` (`0x00150000-0x0015FFFF`, `0x007F8000-0x007FE4D4`,
  `0x007FE55C-0x007FFFFF`).
- `0x22` handler: `0xA8328`; DID formatter/loop: `0xA8000`; DID table:
  `0xAE020` (88 entries, 12 bytes each; identical copy at `0xAE5D8`; distinct
  30-entry table at `0xAEE24`-`0xAEF8B` using `0x7F93xx` pointers and `0xACxxx`
  function pointers, not an identical copy).
- `0x27` handler: `0xA9BA4`; routine table: `0xAEF8C`; routine count:
  `0xAF004` = 5.
- Session byte `r13-0x39e` (RAM `0x7FFC52`); security flags `r13-0x39d`
  (RAM `0x7FFC53`): bit `0x04` = level `01/02`, bit `0x08` = level `61/62`.

## 3. Proven / inferred / unknown

Proven (static + prior live where noted): 22-entry service dispatch table and
handler addresses; custom `0x23` format and address filter; `0x27` accepted
levels `01/02`, `61/62`; five `0x31` routine IDs; no download/upload services
in the dispatch table; prior live `0x35 -> 7F 35 11` and `10 03 -> 50 03 00 64
17 70`.

Inferred: `0x150000`/RAM reads will be accepted in default session (handler has
no session/security check; flag bytes not decoded); `0x4003`/`0x400C` names
from Lane A's SDD descriptor; the flag bytes likely encode session permissions
but are not decoded.

Unknown: real-car response to the corrected 10-byte `0x23 44 ...` format (not
yet tested); `0x10` handler location and programming-session (`10 02`) support;
`0xBA`/`0xBB` handler purposes; whether any `0x31` routine reveals memory;
whether extended session changes `0x23` acceptance. A full flash dump from this
route is not established; a full read would need a different authorized
transport (bench/BDM or dedicated tool).

## 4. Next question

After the owner runs `pcm_obd_read.py` at the car: does `23 44 00 7F A7 DA 00
00 00 02` return `63 xx xx`? If yes, inspect the saved `.bin`/`.json` and
compare live RAM windows; if no, use the saved raw response/NRC to revise the
request or stop. Do not send `0x27` seeds/keys or `0x31` routines without
separate authorization.

## 5. Email status (2026-12-21)

Email sent once to `jcianci12@gmail.com`, subject `Discovery 3 PCM read - ready
to go to the car` (gws message id `1a2963f354249136`; `relay\EMAIL_SENT.txt`
written). Preconditions checked first: Lane A `PCM-SDD-READ-PROTOCOL-2026-12-21.md`
exists, this runbook exists, script `--self-test` exits 0 offline, and
`relay\EMAIL_SENT.txt` did not exist.

## 6. Round 2 verification (2026-12-21)

Offline only; no serial port opened, no car contact, no email resent.

- **Script bug fixed:** `load_reference_coverage()` read manifest keys `addr`/`len`,
  but `NNV505100.manifest.json` uses `address`/`length` in hex strings. Coverage
  was therefore always empty and every block was mislabelled as outside VBF
  blocks. Fixed to parse `address`/`length` (with `addr`/`len` fallback) and to
  test coverage as a union of ranges rather than a single range. Verified parsed
  ranges: `0x80000-0x807FF`, `0x81400-0x14FFFF`, `0x160000-0x17FFFF`,
  `0x400000-0x47FFFF`, `0x840000-0x87D0FF`, `0x87FF40-0x87FF7F`.
  `0x150000` is correctly outside those blocks (gap fill `0xFF`); `0x80000` is
  correctly inside.
- **Self-test extended** with manifest coverage and union-boundary assertions.
  Result: `SELF-TEST PASS`, exit 0, no serial port opened.
  Script SHA-256: `550f583ce72aff2e2f26a63475617d194cd108ea6a4019698ce1ed8091bee330`.
- **Offline mock flow tests** (fake serial responder, no COM port):
  `laneB\mock_obd_flow_test.py` verified identity + two probes positive
  (`--probe-only` path, exit 0, JSON saved) and both probes NRC `0x13`
  (exit 4, JSON saved). `laneB\mock_obd_full_dump_test.py` verified the full
  388-block read path with multi-frame responses: 98,169 bytes saved, JSON and
  BIN written, zero failed chunks, SHA-256 and reference compare recorded.
- **Firmware map re-check:** service dispatch table at `0xADDEC` has 22 entries
  (`0xBA`, `0xBB`, `11`, `14`, `19`, `22`, `23`, `2A`, `2C`, `2F`, `27`, `2E`,
  `31`, `01`-`09`). `0x23` handler `0xA991C` requires total length 10 and first
  data byte `0x44`; helper `0xA9858` caps size at `0xFE` and checks the three
  ranges at `0xAEB90` (`0x150000-0x15FFFF`, `0x7F8000-0x7FE4D4`,
  `0x7FE55C-0x7FFFFF`), unchanged. `0x31` routine table at `0xAEF8C` has 5
  24-byte entries, RIDs `0x0409`, `0xF000`, `0x4003`, `0x400C`, `0x400F`;
  none is a general memory-read routine. No additional memory-read path found.

Open question unchanged: real-car response to `23 44 00 7F A7 DA 00 00 00 02`.
Do not retry `0x27` seeds/keys or `0x31` routines. Owner should run
`python scripts\pcm_obd_read.py --wait 300` at the car and send back the
`captures\obd_read\` `.json`, `.bin`, and console text.

## 7. Round 3 offline verification (2026-12-21)

Offline only; no COM port opened, no serial monitor, no car contact, no email
resent, script unchanged (SHA-256
`550f583ce72aff2e2f26a63475617d194cd108ea6a4019698ce1ed8091bee330`).

- **`0x23` request format confirmed at machine-code level.** Handler
  `0xA991C`: length `lhz r11,-0x3aa(r13) == 10` at `0xA992C`; request pointer
  `lwz r4,-0x4bc(r13)` at `0xA9938`; byte 0 compared with `0x44` (`'D'`) at
  `0xA993C-0xA9944`; bytes 1..8 copied to stack at `0xA9948` onward. Helper
  `0xA9858`: size-1 must be `<= 0xFD` (size 1..254), then loops 3 entries at
  `0xAEB90` checking `start <= addr` and `addr+size-1 <= end`. Raw table bytes
  confirm inclusive bounds `0x00150000-0x0015FFFF`,
  `0x007F8000-0x007FE4D4`, `0x007FE55C-0x007FFFFF`. Request remains
  `23 44 <addr4 BE> <size4 BE>`.
- **Buffer/session layout.** UDS init `0xA66D4-0xA6710`: session index
  `r13-0x39E` set to 0 (default); request pointer `r13-0x4BC` and response
  pointer `r13-0x4B8` both set to buffer `r13-0x4AF`; NRC is stored at
  `r13-0x399` (`0x7FFC57`). Session map pointer `0xADDE0 -> 0xADDE8` is bytes
  `01 02 03 60`; service table pointer `0xADDE4 -> 0xADDEC`.
- **Service permission columns (inferred, not live-proven).** The seven flag
  bytes per service record look like four per-session security masks + three
  other bytes. Matrix fits all 22 rows: `0x22` = `0F 0F 0F 0F` (all sessions),
  `0x23` = `0F 0F 0F 00` (session indices 0,1,2 = default, `0x02`, extended
  `0x03`; not index 3 = `0x60`), `0x27` = `00 0F 0F 0F`, `0x2E`/`0x2A`/
  `0x2C`/`0x2F` = `00 00 0F 00` (extended only), `0x11`/`0x14`/`0x19` =
  `0F 00 0F 00`. This supports `0x23` being allowed in default session with
  security level 0, but the enforcement code was not located; keep as
  inference.
- **`0xBA`/`0xBB` refined.** Handlers `0xAD62C` and `0xAD638` are 3-instruction
  stubs: `li r12,0x11; stb r12,-0x399(r13); blr` -> always NRC `0x11`
  serviceNotSupported. Not read paths.
- **Script re-verified offline.** `--self-test` exited 0 with no port opened.
  `laneB\mock_obd_flow_test.py` passed positive (exit 0, JSON) and NRC `0x13`
  (exit 4, JSON) paths; `laneB\mock_obd_full_dump_test.py` passed full
  388-block/98,169-byte multi-frame dump with zero failed chunks and reference
  compare recorded.

Open question unchanged: real-car response to
`23 44 00 7F A7 DA 00 00 00 02`. Safe steps unchanged: run
`python scripts\pcm_obd_read.py --wait 300` at the car; send back
`captures\obd_read\` files and console text; no `0x27` seeds/keys, no `0x31`
routines, no session change.

## 8. Round 4 offline improvements (2026-12-21)

Offline only; no COM port opened, no serial monitor, no car contact, no email
resent, no seed/key/session/routine request added.

- **Script now decodes known RAM from the collected dump.** Added
  `bytes_from_blocks()`, `decode_known_ram()`, `print_known_ram()` and the
  `KNOWN_RAM` table to `pcm_obd_read.py`. Decoding uses only bytes already
  saved by the read-only `0x23` dump and sends no extra request. Fields:
  - `0x7FA454` PCV duty, u16 BE, `raw*100/65535` % (live-confirmed scaling);
  - `0x7FA452` VCV duty, u16 BE, `raw*100/65535` % (live-confirmed scaling);
  - `0x7FBEA2` fuel temperature before FMEM, u8, `raw*1.111111-144` C;
  - `0x7FBEA3` fuel temperature after FMEM, u8, same formula marked candidate;
  - `0x7FA7DA` rail pressure sensor raw, u16 BE, candidate SDD scaling
    `raw*7.8125 Pa/bit` = `raw*0.078125 bar/bit`, explicitly not car-verified;
  - `0x7FBE38` DID `0x1412` requested fuel mass, raw only;
  - `0x7FA93C` DID `0x12BF` driver requested torque, raw only;
  - `0x7F9F78` DID `0x1294` swirl valve, raw only.
  Decoded results appear on the console and in JSON as `known_ram_decoded`;
  missing blocks are omitted.
- **Self-test updated.** New assertions cover block coverage, PCV/VCV percent
  conversion, pre/post-FMEM temperature, candidate rail sensor conversion,
  missing-address omission, and boundary handling. Offline result: exit 0,
  `SELF-TEST PASS: request encoding, ISO-TP segmentation/reassembly, NRC
  handling, known-RAM decode, SHA-256. No serial port opened.`
- **Mock regressions re-run.** `mock_obd_flow_test.py` passed positive (exit 0)
  and NRC `0x13` (exit 4) probe paths. `mock_obd_full_dump_test.py` passed the
  388-block, 98,169-byte multi-frame dump with zero failed chunks, JSON + BIN
  output, reference comparison, and known-RAM decode output.
- **Script SHA-256 (round 4):**
  `841C230E1A78DCBE28BC95E19D4B403D7291E44722FD8D0482C17C844786C10F`.
- **Static check of the allowed `0x150000-0x15FFFF` window.** The combined
  reference image is all `0xFF` there (confirmed: 65,536 bytes, one unique
  value `0xFF`), because VBF blocks 2 and 3 end at `0x14FFFF` and start at
  `0x160000`. But block-4 data words reference that address range:
  `0x40B248` = `0x00150000` followed by pointer `0x0040B250`; `0x40BA98` =
  `0x00150000`, `0x0000FFFF`, `0x00000000`, `0x0040BA78`; `0x40BB54` =
  `0x00154000` inside a longer address-like table. A generic 64 KB block
  boundary table at `0x411C88` onward lists `0x00150000`/`0x0015FFFF` at
  `0x411D68`/`0x411D6C`. Role of the first three tables is unresolved. Treat
  real-car bytes from this window as potentially meaningful, not as a
  reference mismatch to discard.
- **Service map unchanged.** No new read-memory handler or service was found.
  The read-only request set stays `22 F1 88` and the custom 10-byte
  `23 44 <addr4> <size4>`.

Open question unchanged: real-car response to
`23 44 00 7F A7 DA 00 00 00 02`. Safe car steps unchanged: run
`python scripts\pcm_obd_read.py --wait 300` at the car; send back
`captures\obd_read\` files and console text; no `0x27` seeds/keys, no `0x31`
routines, no session change.

## 9. Round 5 offline improvements (2026-12-21)

Offline only; no COM port opened, no serial monitor, no car contact, no email
resent, no seed/key/session/routine request added.

- **Decoded the 88-record DID table at `0xAE020`.** Layout per 12-byte record:
  `[DID u16 BE][type byte][length byte][ptr u32 BE][access flag byte][formatter
  index byte][2 pad bytes]`. Type `0x80` = direct RAM value (46 rows); type
  `0x20` = direct data copy (10 rows); type `0x40` = function/formatter-backed
  DID (32 rows). Access flag byte is `0` for 75 rows and `1` for `FD00`-`FD0C`
  only (13 rows). The `0x22` loop at `0xA8000` checks access flag `1` rows
  against security flag bit `0x08` and session byte `3` (`0x03` extended); those
  rows fail with NRC `0x33` otherwise. The `0x1671` row is not gated.
- **DID `0x1671` row confirmed.** Record 13 at `0xAE0BC`:
  `16 71 80 02 00 7F A7 DA 00 0A 00 00` -> DID `0x1671`, direct RAM type
  `0x80`, length 2, pointer `0x007FA7DA`, access flag `0`, formatter index
  `0x0A`. It is therefore a safe default-session `0x22` read, independent of
  the custom `0x23` path.
- **Correction to earlier copy note.** `0xAE5D8` is byte-identical to
  `0xAE020` (both SHA-256 prefix `bbd1a596647684b9` over 88 records). The table
  at `0xAEE24` is **not** a third 88-record copy: it is a distinct 30-record
  table ending exactly at `0xAEF8B` (the routine table starts at `0xAEF8C`;
  SHA-256 prefix `ae2e0a7058bdcff5`). It uses a different DID order, points
  mostly into `0x7F93CE`/`0x7F93D0` (examples: `0x396C -> 0x7F93D0`, `0x1671 ->
  0x7F93D0`, `0x1297 -> 0x7F93D0`) and its function-backed rows call `0xACxxx`
  handlers instead of the main table's `0xA8xxx` handlers. Its consumer is
  unresolved; do not treat it as another copy of the live `0x22` table.
- **Script round 5 update.** Added one informational read-only DID request
  `22 16 71` after the `F188` identity check and before the `0x23` probes.
  Positive response `62 16 71 xx xx` is decoded with the candidate SDD scaling
  `raw*7.8125 Pa/bit` = `raw*0.078125 bar/bit`; negative/timeout/wrong-DID
  responses are reported clearly and do not stop the `0x23` probes. The JSON
  report now includes `did_1671`; `services_sent` lists `0x22 F188`, `0x22
  1671`, and the custom `0x23`. No other request or state-changing service was
  added.
- **Verification.** `python pcm_obd_read.py --self-test` passed offline (exit
  0, no port opened), now including DID `0x1671` parsing cases. Both offline
  mock suites passed: `mock_obd_flow_test.py` (positive exit 0 with DID value
  250.0 bar candidate and NRC `0x13` exit 4 with DID NRC `0x31`) and
  `mock_obd_full_dump_test.py` (388 blocks, 98,169 bytes, zero failed chunks).
  `ruff check pcm_obd_read.py` passed. Script SHA-256:
  `69A143A78A3816CBAF4D0C1AAB3FDE61CFAB2AAE1239A40774452114B47023B0`.
- **Service map unchanged otherwise.** No new memory-read service or routine
  was found. `0x23` custom format, 10-byte length rule, three allowed ranges,
  and the no-security/no-write request set are unchanged.

Open question: real-car answers to `22 16 71` and to
`23 44 00 7F A7 DA 00 00 00 02`. If the car answers `62 16 71`, compare it to
the RAM bytes later read from `0x7FA7DA`. Do not retry `0x27` seeds/keys or
`0x31` routines. Owner should run
`python scripts\pcm_obd_read.py --wait 300` at the car and send back the
`captures\obd_read\` `.json`, `.bin`, and console text.

## 10. Round 6 offline verification (2026-12-21)

Offline only; no COM port opened, no serial monitor, no car contact, no email
resent. Script unchanged this round (SHA-256
`69a143a78a3816cbaf4d0c1aab3fde61cfab2aae1239a40774452114b47023b0`).

- **Service permission enforcement located (upgrades Round 3 inference).**
  `FUN_000a67d8` (call site `0xa686c`) is the per-service permission checker.
  It takes the flag array pointer (`entry + 5`), reads
  `flags[session]` (`lbzx` with session index at `r13-0x39e`), keeps its low
  nibble, and:
  - nibble == 0 -> NRC `0x7F` serviceNotSupportedInActiveSession;
  - `(nibble & security_flags) != 0` -> NRC clear (allowed); else NRC `0x33`
    securityAccessDenied (security flags byte `r13-0x39d`).
  Caller `FUN_000a6828` walks a descriptor: count at `+1` (22 = `0x16`),
  stride at `+2` (12 = `0x0C`), entries pointer at `+8`.
- **Descriptor and table confirmed.** Descriptor bytes at `0xADDDC`:
  `04 16 0C 00 | 00 0A DDE8 | 00 0A DDEC` = count 22, stride 12, session map
  `0xADDE8` (`01 02 03 60`), service rows `0xADDEC`. Row layout
  `[handler u32 BE][SID byte][session flag nibbles x4][3 spare bytes]`.
  The dispatcher is registered through the pointer table at `0x80600`
  (`0x80608 -> 0x000A6828`).
- **Consequence for the read attempt.** `0x23` row flags are
  `0F 0F 0F 00` (sessions 0, 1, 2 = default `0x01`, `0x02`, extended `0x03`;
  not `0x60`). Baseline security flags are seeded at startup by `FUN_000a662c`
  (`0x01` or `0x03`, optionally OR `0x0C` from config bytes at `0x6938` and
  `0x200380`), so nibble `0x0F` overlaps the baseline and `0x23` passes without
  any `0x27` unlock. This agrees with the earlier live `7F 23 13` replies: the
  handler was reached in default session and failed only on length.
  `0x22` row `0F 0F 0F 0F` likewise passes in default session.
- **Not sent, do not send.** `0x27` row flags are `00 0F 0F 0F` (not allowed in
  session index 0 per this table); `0x2E`/`0x2A`/`0x2C`/`0x2F` are extended-only
  (`00 00 0F 00`). No request set change.
- **Re-verification this round.** `pcm_obd_read.py --self-test` exit 0 (no port
  opened; hash unchanged). Offline mock suites both pass: `mock_obd_flow_test.py`
  positive (exit 0, DID 0x1671 = 250.0 bar candidate, probes OK) and NRC `0x13`
  (exit 4, report saved); `mock_obd_full_dump_test.py` 388 blocks / 98,169 bytes,
  zero failed chunks, reference compare and known-RAM decode recorded.
- **Runbook wording fix.** `--probe-only` description now includes the DID
  `0x1671` read, matching the script.

Open question unchanged: real-car answers to `22 16 71` and
`23 44 00 7F A7 DA 00 00 00 02`. Owner runs
`python scripts\pcm_obd_read.py --wait 300` at the car and sends back the
`captures\obd_read\` `.json`, `.bin`, and console text. Do not send `0x27`
seeds/keys, `0x31` routines, or any session change.
