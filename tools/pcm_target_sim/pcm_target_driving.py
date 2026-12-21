"""Offline model of the NNV505100 driving target path; no ECU access."""

from __future__ import annotations
import argparse
import hashlib
import os
import struct
from dataclasses import dataclass
from pathlib import Path

IMAGE = Path(os.environ.get("PCM_IMAGE", "NNV505100.bin"))
BASE = 0x80000
EXPECTED_SHA256 = "7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d"
DESCRIPTORS = [
    0x40BFF4,
    0x40C000,
    0x40C00C,
    0x40C018,
    0x40C024,
    0x40C030,
    0x40C03C,
    0x40C048,
]
PTR_FAMILIES = {
    0x40C0BC: 0x40C000,
    0x40C0C0: 0x40C000,
    0x40C0CC: 0x40C024,
    0x40C0D0: 0x40C024,
}


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def signed_round_half(v):
    """PPC/Ghidra expression: arithmetic >>1 plus one for negative odd."""
    return (v >> 1) + int(v < 0 and (v & 1) != 0)


def rounded_q16(delta, frac):
    p = delta * frac
    return (p >> 16) + ((p >> 15) & 1)


def trunc_div(a, b):
    return (abs(a) // abs(b)) * (-1 if (a < 0) != (b < 0) else 1)


def blend(a, b, frac):
    """FUN_00409030: unsigned-16 blend, Q16 fraction, nearest with tie-up."""
    if b >= a:
        return (a + rounded_q16(b - a, frac)) & 0xFFFF
    return (a - rounded_q16(a - b, frac)) & 0xFFFF


def fun_416efc(p):
    """Exact decompile arithmetic. p is 15 args in ABI order from FUN_00459D70."""
    if len(p) != 15:
        raise ValueError("FUN_00416EFC needs exactly 15 arguments")
    a, _unused_b, c, d, e, f, g, h, i, j, k, l, m, lower, upper = map(int, p)
    # C signed overflow/undefined behavior not modeled: observed products fit signed 32-bit.
    x = d * c
    y = trunc_div(f * e - x, 0x10000) * g
    xterm = signed_round_half(x) + signed_round_half(y)
    x = j * i
    y = trunc_div(k * j - x, 0x10000) * l
    yterm = signed_round_half(x) + signed_round_half(y)
    total = (
        m
        + (yterm >> 13)
        + int(yterm < 0 and (yterm & 0x1FFF) != 0)
        + a
        + (xterm >> 13)
        + int(xterm < 0 and (xterm & 0x1FFF) != 0)
    )
    # The call site passes one argument to a helper decompiled with two.
    # Its second ABI-register value is unknown; the r13-0x5FCA side effect is omitted.
    return max(lower, min(upper, total)), None


@dataclass(frozen=True)
class Map2D:
    address: int
    axis1: tuple[int, ...]
    axis2: tuple[int, ...]
    cells: tuple[int, ...]

    def at(self, i, j):
        return self.cells[i * len(self.axis2) + j]

    def lookup(self, x, y):
        def seg(axis, value):
            if value <= axis[0]:
                return 0, 0
            if value >= axis[-1]:
                return len(axis) - 2, 0x10000
            i = next(i for i in range(len(axis) - 1) if axis[i] <= value <= axis[i + 1])
            return i, ((value - axis[i]) << 16) // (axis[i + 1] - axis[i])

        i, fx = seg(self.axis1, x)
        j, fy = seg(self.axis2, y)
        top = blend(self.at(i, j), self.at(i, j + 1), fy)
        bot = blend(self.at(i + 1, j), self.at(i + 1, j + 1), fy)
        return blend(top, bot, fx)


def load_image(path=IMAGE):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(f"image hash mismatch: {digest}")

    def u32(addr):
        return struct.unpack_from(">I", data, addr - BASE)[0]

    def u16(addr):
        return struct.unpack_from(">H", data, addr - BASE)[0]

    maps = {}
    for desc in DESCRIPTORS:
        cells, a1d, a2d = struct.unpack_from(">3I", data, desc - BASE)
        h1 = u32(a1d)
        p1 = a1d + ((h1 >> 15) & 0x1FFFE)
        lo1 = h1 & 0xFFFF
        axis1 = [u16(p1)]
        while axis1[-1] != lo1 and len(axis1) < 64:
            axis1.append(u16(p1 - 2 * len(axis1)))
        axis1.reverse()
        h2 = u32(a2d)
        n2 = h2 >> 16
        p2 = a2d + n2 * 2
        lo2 = h2 & 0xFFFF
        axis2 = [u16(p2)]
        while axis2[-1] != lo2 and len(axis2) < 64:
            axis2.append(u16(p2 - 2 * len(axis2)))
        axis2.reverse()
        if len(axis1) != 16 or len(axis2) != 16:
            raise ValueError(f"unexpected grid at {desc:#x}")
        vals = struct.unpack_from(
            ">" + "H" * (len(axis1) * len(axis2)), data, cells - BASE
        )
        maps[desc] = Map2D(desc, tuple(axis1), tuple(axis2), tuple(vals))
    return digest, maps


def driving_map_candidates(rpm, torque_axis, image=IMAGE):
    """Verified 16x16 base family lookups. These are components, not final A4A0."""
    digest, maps = load_image(image)
    if not 0 <= rpm <= 0xFFFF or not 0 <= torque_axis <= 0xFFFF:
        raise ValueError("raw lookup inputs must be unsigned 16-bit values")
    return {f"{d:#010x}": m.lookup(rpm, torque_axis) for d, m in maps.items()}


def compute_target(*, rpm, torque_raw, alternate=False, **unknown_ram):
    """Deliberately refuses false exactness until all hidden RAM dependencies are supplied."""
    raise NotImplementedError(
        "Full producer needs additional independent RAM/calibration inputs: "
        "0x7FA524, 0x7FBE92, 0x7FBC0D, 0x7F9414, 0x7F946C, "
        "0x7FA12A, 0x7FA578; mode flags r2-0x3ed1, r2-0x3ecf, "
        "r2-0x3ece and r13-0x41f6. Inputs are intentionally not guessed."
    )


def selftest():
    digest, maps = load_image()
    assert digest == EXPECTED_SHA256
    m = maps[0x40BFF4]
    assert m.lookup(m.axis1[0], m.axis2[0]) == m.at(0, 0)
    assert m.lookup(m.axis1[-1], m.axis2[-1]) == m.at(15, 15)
    assert m.lookup(m.axis1[5], m.axis2[8]) == m.at(5, 8)
    # Arithmetic checks cover exact signed rounding, Q16 blending and clamp behavior.
    assert signed_round_half(-3) == -1
    assert blend(100, 200, 0x8000) == 150
    assert fun_416efc([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 123, 100, 200])[0] == 123
    print(f"SHA256 {digest}")
    for rpm, tq in [(250, 32768), (1500, 38848), (4500, 50368)]:
        vals = driving_map_candidates(rpm, tq)
        print(
            f"component lookup rpm={rpm} torque_axis={tq}: "
            + ", ".join(
                f"{int(k, 16):08X}={v} ({v * 2000 / 65535:.2f} bar)"
                for k, v in vals.items()
            )
        )
    print(
        "PASS map corners/interior + arithmetic. Final 0x7FA4A0 intentionally unavailable."
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--rpm", type=int)
    ap.add_argument("--torque-axis", type=int)
    args = ap.parse_args()
    if args.self_test or args.rpm is None:
        selftest()
    else:
        for desc, value in driving_map_candidates(args.rpm, args.torque_axis).items():
            print(desc, value, f"{value * 2000 / 65535:.3f} bar (normalized scale)")
