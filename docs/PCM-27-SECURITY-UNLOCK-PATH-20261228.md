# PCM UDS 0x27 security path (2026-12-28)

## Scope and evidence

Offline PowerPC big-endian static analysis only. No CAN, serial, PCM, or vehicle access.

Image: `C:\Users\jcian\AppData\Local\Temp\opencode\d3pcm\NNV505100.original.bin`, 8,388,480 bytes, base `0x80000`, SHA-256 `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.

Relevant handlers: `0x27` at `0xA9BA4`; seed generator at `0xA9AA8`; fixed seed copy at `0xA9B40`; app service table at `0xADDEC`. The five-byte record `DC0027 (value redacted)(SDD security constant redacted)`, SDD index 26, is consistent with the L319 descriptor. It is not proven to be the bytes read at `0x4081`.

## Exact 0x27 behavior

The handler reads the subfunction from request byte 0. Odd subfunctions request seed; even subfunctions submit key. It first requires a two-byte seed request or an exact five-/six-byte key request, else NRC `0x13`.

| Request | Static behavior |
|---|---|
| `27 01` | Service permission row excludes default session and permits the other three session-map entries. Requires the internal seed-pending state clear and delay clear; returns `67 01 <seed3>`. |
| `27 02 <3 bytes>` | Requires saved seed state and request length 5. Runs level-1 transform, compares all three bytes. Positive path sets security flag `0x04`. |
| `27 61` | Generates/copies four bytes from absolute `0x6930..0x6933`; returns `67 61 <seed4>`. |
| `27 62 <4 bytes>` | Requires saved 0x61 seed and length 6; compares key against absolute `0x6934..0x6937`. Positive path sets flag `0x08`. |

Unsupported subfunctions return NRC `0x31`. Key before accepted seed, or seed while corresponding pending state exists, returns `0x24`. Failed level-1 key returns `0x35`; it increments failure count at `r13-0x625b`. At 3 failures it invokes delay setup and sets `r13-0x6caf` to 10; at 6 it resets count, invokes delay setup, and sets it to 150. Level `0x61` has its own pending byte at `r13-0x6cae`; its delay path is related but not fully decoded. Do not probe by guessing.

Level-1 seed generation reads the processor time base (`mftb`) and calls helpers at `0x41214C` and `0x41212C`. It emits three bytes from helper/time-base results and stores the resulting value at `r13-0x6cb4`. This proves a runtime/time-dependent seed; no F18C, VIN, or DID input is referenced in this generator. Handler state `r13-0x3aa` is sequence state (seed-ready / key-expected), not diagnostic-session index.

### Level-1 transform and required input

At `0xA9D74..0xA9FA4`, state starts at `0xC541A9`. The routine forms two 32-bit words from the three seed bytes and five bytes loaded from absolute address `0x4081`, iterates 64 times, feeds back `state bit 0 XOR input bit 0`, shifts state right, and conditionally toggles tap bits 3, 5, 12, 15, and 28. At iteration 32 it switches to the second input word. It extracts three output bytes from state bits 4–11, 12–15/20–23, and 0–3/16–19. This corresponds to the documented SDD 64-step `0x109028`-family transform, but the exact five firmware bytes remain unavailable.

`0x4081` is below the supplied image base. Its bytes are not present in this image, and the app's custom `0x23` reader only allows `0x150000` or specified RAM windows. The inspected `0x22` DID table provides no proven route to this low address. Therefore a `27 01` response alone is insufficient to calculate a reliable key. The SDD constant record is not proof that it equals the firmware's low-memory bytes. Script `pcm_27_unlock.py` accepts a supplied five-byte constant but has no validated seed/key test vector; do not submit a key until that constant and algorithm are independently confirmed.

## Level 0x61/0x62

The handler copies seed bytes from `0x6930..0x6933` and compares submitted key against `0x6934..0x6937`. These addresses are also below the `0x80000` image base; this dump cannot establish their values or whether they are ROM, boot/config data, or RAM mapped by the platform. No evidence supports calling `0x30` a simple fixed-key unlock: accepted pairs are `0x61/0x62`, and level `0x61` seed itself is copied from low memory. Do not infer an unlock value from an absent image region.

## Security privileges and gates

- Flag byte is RAM `0x7FFC53` (`r13-0x39d`).
- `0x04`: level `01/02`. RID `0x0409` security callback at `0xA4524` tests this bit. It also contributes to service permission masks.
- `0x08`: level `61/62`. RID `0xF000` callback at `0xA4768` requires this bit **and** session index 3 (`0x03`, extended). `0x22` gated DID records with access flag 1 require bit `0x08` and extended session.
- Service dispatcher applies each SID's per-session mask against the security flag byte. `0x2E`, `0x2F`, `0x2A`, and `0x2C` are extended-session rows with `0x0F` mask, so they require at least one matching security bit. Static checks in the `0x2E` handler include this dispatcher gate. `0x2F` additionally has its independent I/O-condition gate: RAM `0x7FBBED` must be nonzero; security does not bypass that condition.
- Other `0x31` RIDs (`0x4003`, `0x400C`, `0x400F`) have no security callback in the table. Their conditions and operations remain separate gates.

## Session and programming path

Application's main dispatch table omits `0x10`, `0x34`, `0x35`, `0x36`, and `0x37`. Session control is handled separately; previous live observations show `10 01` and `10 03` accepted, not `10 02`. Static analysis of this image round did not yet locate/verify the separate `0x10` handler, so support and response for `10 02` are unproven.

SDD `PAG_SWDL` evidence in `PCM-SDD-READ-PROTOCOL-2026-12-21.md` proves its intended programming template: `10 02`, poll `22 D1 00` for session byte `02`, stay-awake `3E 80`, `27 01`, `27 02 <key>`, then configured `31` routines and `34/36/37`. That is SDD-client behavior, not proof the app image implements it. The application table has no download/transfer handlers, and live `35` previously returned `7F 35 11` in default/extended sessions. A bootloader/SBL or another mode may own programming; exact path remains unknown.

## Bench-safe verification and limits

`pcm_27_unlock.py --self-test` is offline and opens no port. Live mode is behind `--execute --confirm UNLOCK`; without `--secret` it requests only `27 01`. Key submission additionally requires `--i-accept-lockout-risk` and a five-byte `--secret`. Script never sends write, erase, routine, download, or transfer services. A positive `67 02` response is the protocol-level confirmation; security flag RAM is not directly verified by this script.

Do not use an installed PCM or guess values. Current evidence cannot establish a usable level-1 key from UDS-readable data: seed is readable, but key also needs the five bytes at `0x4081`. Level `0x61` constants are likewise absent. Remaining work: establish low-memory values through an authorized bench/image source, recover an authoritative vector, inspect the separate session handler, then test only on a spare bench PCM with lockout budget understood.

## Script algorithm caveat

The script contains a direct transform transcription and validates input lengths/determinism. There is no known seed/key test vector in inspected artifacts. Treat output as unverified until a verified test vector and the real five-byte input are available. The default invocation is offline; it does not open COM or transmit.

## Addendum 2026-12-28: algorithm verified, repo Python fixed

- The `0x27` level-1 transform at `0xA9D74` is identical to the SDD
  `SecAlg.dll` legacy selector-`0x20` transform `FUN_100011e0` (and to the
  original C# `KeyGenMkI` in the Ford-ECU-Bruteforcer repo):
  `r = 0xC541A9`, 64 rounds, `fb = (x ^ r) & 1`, `r >>= 1`,
  `if fb: r = (r | 0x800000) ^ 0x109028` (taps 20,15,12,5,3), `64-bit`
  input shift register from `word0 = secret[0]<<24 | seed bytes transposed`
  and `word1 = secret[1:5]` little-endian; output byte mangling as in
  `FUN_100011e0`.
- Known vector (verified by three independent implementations): seed
  `0x123456`, secret `"COLIN"` -> key `81 1B 7F`.
- The GitHub `security/ford_security.py` and `uds/uds_rlm.py`
  `_ford_keygen_mk1` Python ports had bugs (used the new state where the C#
  used the old `sknum8`, tap 28 instead of 20); corrected on 2026-12-28 and
  cross-checked against the SDD legacy transform on 300 random seed/secret
  pairs (0 mismatches).
- Missing input remains the 5-byte secret at absolute `0x4081`. Best
  candidate: SDD `Security.exml` `L319_PCM_DV6` (group index 26)
  `DC0027 (value redacted)(SDD security constant redacted)` (matches `SWDL_PARAM_KEY_CONST_REF=26`), or one of
  the 36 keybag strings. One-shot attempt only: `27 01` seed then
  `27 02 <key>`; 3 wrong keys -> 10 s delay, 6 -> 150 s.
- `pcm_27_unlock.py --secret …(redacted) --execute --confirm UNLOCK
  --i-accept-lockout-risk` is prepared (not run).
