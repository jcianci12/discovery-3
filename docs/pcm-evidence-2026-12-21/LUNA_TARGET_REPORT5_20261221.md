# Target-chain round 5 — 2026-12-21
- Offline/read-only; SHA-256 reverified: `7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d`.
- D564 linkage confirmed by `dec_45a2c0.c`: `FUN_00407040(&PTR_DAT_0040D564, u16 r13-0x5646, u8 r13-0x415E)` returns to `r13-0x4D22`; that base plus two signed correction products is saturated by `FUN_00408C04` and stored at `r13-0x5B4A` = `0x7FA4A6`.
- Descriptor confirmed `[data=0x84A480, axis1=0x840A06, axis2=0x840F53]`; helper `FUN_00407040` bilinearly interpolates 16-bit cells, axis1-major with axis2 contiguous.
- Axis1 decode: `[250,300,400,600,800,900,1000]`; input is `0x7FA9AA`, identified elsewhere as engine-speed/RPM variable DID `0x128C`; axis numeric scaling is not established.
- Axis2 decode: `[20,25,30,35,40,45,50,55,60,70,90,130]`; input is `0x7FBE92`; its physical identity/unit remains unresolved, so do not label values as °C.
- 84 BE16 cells range 8010..14563 normalized = ~244.4..444.4 bar. Output decreases across much of both axes; scale and context make D564 a strong rail-target base-map interpretation, not proof of full candidate pressure at every point.
- D580/D58C outputs are byte corrections centered at `0x80`; D570/D578 supply correction factors. Their combined effects mean D564 alone is not final A4A6 output.
- `0x7FBBEE` is dynamic; normal warm-idle selected path still needs runtime snapshot of `0x7FBBEE`, `0x7FBE3A`, `0x7FBD3E`, and clamp flags `0x7FBD8D/8B/8E`.
- Decode script: `luna5_d564_decode.py`; linkage evidence: `dec_45a2c0.c`, `dec_407040.c`; axis-1 identity cross-check: `FUELTEMP-DERATE-OUTPUT-2026-12-21.md` lines 175–176.
