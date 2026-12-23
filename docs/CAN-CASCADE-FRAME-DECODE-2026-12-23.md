# CAN frame decode notes — 2026-12-23

Offline review of `tools/can_fault_sim/cascade.py`, SavvyCAN Bunnings captures, and 19 Dec LilyGO rolling captures. Byte indexes below are zero-based. Confidence describes only what data supports.

## Verified

### 071C0AA0

DLC is 6; observed cadence is about 10 ms. Data groups naturally into three adjacent big-endian-looking 16-bit words: `[b0,b1] [b2,b3] [b4,b5]`. Bytes 1, 3, and 5 repeat the same value in the reviewed examples. Thus bytes 0, 2, and 4 hold three different upper bytes while bytes 1/3/5 share a common low byte. This is a byte-pattern description, not proof of word endianness or signal packing.

At 15:58:25.899, `05 A8 05 A8 3D A8`; at 15:58:25.971, `05 AB C5 AB 05 AB`. Shared byte changed `A8→AB`; upper bytes changed `05/05/3D→05/C5/05`. The cascade state `(b2 >> 6, b4 >> 4)` changed `(0,3)→(3,0)`. In raw masks, `b2 & C0` changed `00→C0`; `b4 & 30` changed `30→00`. Other bits within b2/b4 may change too; do not treat these two masks as the only changed bits.

At 12:42:48.446 and 13:11:56.412, the same extracted state transition `(0,3)→(3,0)` occurred. It returned `(3,0)→(0,3)` at 13:14:27.485 and 15:59:10.379. Two baseline Bunnings SavvyCAN captures and parked-lift reference have 261,084 samples total, all `(0,3)`. The transition is unique in those references, but not established as globally unique. **Confidence: high** for bytes, cadence, transition and baseline comparison; low for semantics.

The shared low byte varies in normal traffic (example `04 0C 04 0C 3C 0C`) and at event (`A8→AB`), so it is not a fixed constant. No reliable vehicle-speed/RPM/steering correlation was established. The nearby RPM candidate (`17BDFFE0`) changes, but available event samples and serial undersampling do not identify the shared byte as RPM, speed, steering, counter, or checksum. **Unresolved.**

### 0979BAB0

Integer ID matching (`int(id,16) == 0x0979BAB0`) confirms this frame in both baseline Bunnings SavvyCAN captures and many Dec 19 rolling captures. The drive-to-Bunnings capture has 61,990 frames; its top complete values include `89 A0 00 86 C2 F7 FF 4D` (14,732), `89 90 00 86 C2 F7 FF 2D` (10,758), `89 98 00 86 C2 F7 FF 3D` (6,782), `89 88 00 85 48 F7 FF 1C` (6,700), `89 90 00 86 C2 F7 FF 2C` (3,291), and `89 A8 00 86 79 F7 FF 5D` (2,497). Drive-home has 115,632 frames; top values include `89 A0 00 86 C2 F7 FF 4D` (21,537), `88 80 00 C5 C5 77 FF 0C` (19,184), `89 88 00 85 48 F7 FF 1C` (13,163), and `89 90 00 86 C2 F7 FF 2D` (11,996).

Bench/forum examples (disco3.co.uk post 2278996, cited in `GEARBOX-F-CASCADE.md`) assign byte 0 selector states: `80` N, `87` R, `88` P, `89` D; `89 A0 00 B6...` Sport D; `8A A0 00 BE...1D` through `...6D` Command Shift 1–6. Baseline examples agree at broad level: `89 A0 ... 4D` matches D, `89 90 ... 2D` is reported CS2, and `89 98 ... 3D` plus `89 A8 ... 5D` are selector variants. Baseline also contains `89 88 ... 1C` and `89 90 ... 2C`; byte 7 is not a simple gear number by itself. Byte 0 carries selector/gear-family information; byte 7 changes with state and other conditions. These two fields should be read together, not treated as a single standalone gear code. Confidence: medium-high for bench pattern; medium for mapping baseline variants.

At 15:58:21.014, `8A A0 00 BE C2 F7 FF 4D` (bench-pattern Command Shift 4). It remains unchanged through 15:58:25.993. At 15:58:26.026 it becomes `8A A0 00 BE C2 F7 FF 4C`: byte 7 flips one low bit, while byte 0 and bytes 3/4 remain `8A` and `BE/C2`. Byte 4 then varies rapidly: `B4` at 26.137, `6A` at 26.214, `2F` at 26.407. At 26.490 byte 3 changes `BE→96` while byte 4 is `2F`; later byte 4 rises through `38`, `46`, `55`, `75`, `A6`, `C2`. Byte 7 stays `4C` in these samples. This byte3/4 activity follows the 071C0AA0 transition at 15:58:25.971; it does not look like byte 3/4 being a fixed F code. The changes may reflect a live value, but meaning is unproven.

Baseline byte3/byte4 pairs are dominated by `86/C2` (39,181 of 61,990 frames in drive-to-Bunnings; 53,865 of 115,632 in drive-home). Other frequent pairs include `85/48` and `86/79`. Across the 155855_7 rolling capture, `BE/C2` is common while Command Shift is selected; after the event the frame also shows `96/C2`, with transient byte4 values under both `BE` and `96`. Thus byte 3 can vary (`86`, `85`, `BE`, `96`, among others) and byte 4 is not a stable fault constant. The data supports correlation with an event-associated transition, not a fault encoding.

No 0979 frame contains a locally validated F/overheat marker. Public Russian D3 CAN list associates 0x1F with fault+overheat, 0x20 with transmission fault, 0x30 with sport, and 0x08 with command-shift selection; these reported values do not establish bit masks or byte positions in this vehicle. **Confidence: high** for frame presence, listed counts, and exact event samples; medium for bench selector interpretation; low for byte3/4 semantics and any F/overheat assignment.

### Other cluster frames at transition

- `17ADBF70`: data[0] steps through values in the event, e.g. 15:58 window `01` before transition; published notes associate this message with “Transmission Fault Traction Reduced” and low-range lamp. State is suggestive only; no exact field mapping verified.
- `108CF1F0`: at 15:58:25.253 `0C C0 00 04 62 C8 21 C8`; later event-side sample 15:58:26.341 `0C D4 00 8C 64 C8 B5 C8`. Earlier cascade notes show bytes 1/3 change `C0/04→D4/8C`. Published bench interpretation is cluster/HDC/ABS/DSC lamp status, not RPM. No lamp state confirmed from capture alone.
- `17D80420`: at 15:58:25.568 `8B 89 90 FB FF 80`; at 15:58:25.983 `8B 89 90 FC 00 87`. Earlier comparison identified byte 5 low-three-bit change `0→7`. Reported as coolant gauge/emissions-warning frame; exact changed field is not decoded here.
- `17E012B0`: `00 10` before; `55 17` at 15:58:26.429, then `00 17` at 15:58:31.712. Reported as terrain-response knob. Do not decode `55` as gear.
- `0BD5FDF0`: `00 00 E0 14 17 28 FE` to `00 00 E3 F4 17 4A FE` in 15:58:26.015–26.142 comparison; bytes 2:3 change `E014→E3F4`. Reported as speedometer frame; no independent speed conversion verified.

## Inferred

- The 071C0AA0 pattern is consistent with three repeated measurements/status words sharing a byte, or a packed status plus common rolling field. Exact physical meaning is unknown.
- The three repeated 071C0AA0 status transitions and accompanying cluster-frame changes strongly associate this pattern with the reported transmission-fault episode. They do not prove which module initiated it or that the status is the root cause.
- 0979BAB0 appears to carry selector/gear display state: baseline frames and event frames show values that broadly fit third-party bench examples. Local fault-flag meaning remains unverified.

## Unresolved

- 071C0AA0 sender, word endianness, units, validity, shared-byte meaning, and whether any bits encode F/overheat directly.
- 0979BAB0 exact mapping of byte 0/byte 7 variants and fault/overheat flags. Event capture has 0979 samples before and after transition, but no valid vehicle-side mapping for H/F/0x1F/0x20.
- Whether common-byte values correlate with speed, RPM, steering angle, timing, or another signal. Required comparison needs synchronized full-bus capture plus trusted signals.
- The other cluster frames’ exact field/bit meanings and causal order. LilyGO serial capture undersamples bus; observed first frame is not necessarily first transmission.

