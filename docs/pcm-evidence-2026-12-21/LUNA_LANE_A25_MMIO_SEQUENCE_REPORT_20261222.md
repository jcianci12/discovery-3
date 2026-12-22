# Lane A25: low-level MMIO sequence audit

## Scope and integrity

- Offline, static, read-only firmware review. No PCM, vehicle, network, or email access.
- Image: `C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin`.
- SHA-256: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- Load base: `0x00080000`; inspected saved PPC disassembly near `0x0009C900–0x0009CB78`.

## Verified sequence

Two adjacent code sequences near `0x0009C92C–0x0009C99C` and `0x0009C9BC–0x0009CB78` contain similar halfword command/poll behavior. `0x0009C92C` is an instruction address, not a proven function entry. The second sequence starts at `0x0009C9BC` in the saved listing.

- First routine writes `0x556C`, then `r29` (loaded as `0xAA39`), to `0x0E(r31)`. It polls bit 29 of `0x10(r31)`. It then stores byte zero to `0xFF000000` and loops forever.
- Second routine sets `r30 = 0x7000C000`, writes `0x556C` and `0xAA39` to `0x7000C00E`, and polls bit 29 at `0x7000C010`.
- Second routine repeats a similar sequence with fields at offsets `0x240`, `0x244`, and `0x280`; it polls bit 7 of `0x7000C240`.
- It later accesses `0x70006000 + 0x100`, reads the time base, and polls the first status bit again. A final failure/timeout path writes zero to `0xFF000000` and loops forever.
- The embedded timeout comparison is `elapsed >= 0x222E` time-base ticks. Tick frequency and real-time duration are not established here.

## Interpretation boundary

The code proves accesses and control flow, not peripheral identity. `0x7000C000`, `0x70006000`, and `0xFF000000` remain unattributed. Command values and status-bit polling alone do not identify CAN or any named device.

The raw aligned branch scan found no direct relative branches to the tested offsets (`0x0009C92C`, `0x0009C9BC`, `0x0009C990`, or `0x0009CB50`). These are not all proven function entries. This does not rule out indirect dispatch, relocation, or incomplete disassembly; call reachability remains unresolved.

Nothing in this sequence proves CAN initialization, CAN transmission, torque serialization, or a CAN-related failure path. No new evidence changes the prior CAN non-discovery conclusion.

## Reproduction artifacts

- Prior saved disassembly: `laneB\dis_code.txt`, around lines 28910–29075.
- Read-only helper scripts: `laneB\a25_branchrefs.py`, `laneB\a25_ptrrefs.py`.
- Hash rechecked by `a25_ptrrefs.py`; binary matches expected digest.

## Next static step

Resolve these MMIO ranges only with matching MPC555 board integration data, SDD engineering metadata, or an independently verified register map. Then trace indirect dispatch and callers. Do not assign CAN semantics from address shape or command constants alone.
