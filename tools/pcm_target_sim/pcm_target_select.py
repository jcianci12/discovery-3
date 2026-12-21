#!/usr/bin/env python3
"""Read-only offline model for NNV505100 rail-target candidates.

Only D564 is modeled from ROM cells. Results that require persistent ECU state
or unresolved correction maps are explicitly UNKNOWN; no vehicle access occurs.
"""

from __future__ import annotations
import argparse, hashlib, os, struct
from pathlib import Path

IMAGE = Path(os.environ.get("PCM_IMAGE", "NNV505100.bin"))
SHA256 = "7f1d64009fc81a0bb6389820094a9217bc7a424c303c787c6afefe91e42a2b1d"
BASE = 0x80000
R2, R13 = 0x848230, 0x7FFFF0


def image_bytes():
    data = IMAGE.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("image SHA-256 mismatch")
    return data


def be16(data, address):
    return struct.unpack(">H", data[address - BASE : address - BASE + 2])[0]


def interp(x, axis, vals):
    """Firmware-style 16.16 linear interpolation with nearest rounding."""
    if x <= axis[0]:
        return vals[0]
    if x >= axis[-1]:
        return vals[-1]
    i = next(i for i in range(len(axis) - 1) if axis[i] <= x <= axis[i + 1])
    frac = ((x - axis[i]) << 16) // (axis[i + 1] - axis[i])
    delta = vals[i + 1] - vals[i]
    mag = abs(delta) * frac
    step = (mag >> 16) + ((mag >> 15) & 1)
    return vals[i] + (step if delta >= 0 else -step)


def d564(rpm, temp_like):
    data = image_bytes()
    cells = [be16(data, 0x84A480 + 2 * i) for i in range(84)]
    rpm_axis = [250, 300, 400, 600, 800, 900, 1000]
    second_axis = [20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 90, 130]
    rows = [cells[i * 12 : (i + 1) * 12] for i in range(7)]
    across = [interp(temp_like, second_axis, row) for row in rows]
    return interp(rpm, rpm_axis, across)


def bar(norm):
    return norm * 625 / 20480


def simulate(a0=None, rpm=None, temp_like=None, flags=None):
    flags = flags or {}
    a6 = d564(rpm, temp_like) if rpm is not None and temp_like is not None else None
    # A6 also needs two independently interpolated correction maps/factors.
    a6_full = "UNKNOWN: D580/D58C byte surfaces and D570/D578 factors not supplied"
    if flags.get("a6_corrections") is not None and a6 is not None:
        # Corrections are signed (map_byte - 128) * unsigned factor.
        c1, c2 = flags["a6_corrections"]
        a6_full = max(0, min(65535, a6 + int(c1) + int(c2)))

    state = flags.get("state")
    if state == 2:
        selected = a6_full
    elif state in (4,):
        selected = "UNKNOWN: update skipped; held prior 0x7FA4AA required"
    elif state in (8,):
        selected = "UNKNOWN: 0x7FA4A4 ramp requires prior state/counters"
    elif state is not None:
        selected = "UNKNOWN: selector state not mapped"
    else:
        selected = "UNKNOWN: selector flags 0x7FBBEE/0x7FBE3A/0x7FBD3E required"
    return {
        "0x7FA4A0": a0 if a0 is not None else "UNKNOWN",
        "0x7FA4A6_D564_base": a6 if a6 is not None else "UNKNOWN",
        "0x7FA4A6": a6_full,
        "0x7FA4A4": "UNKNOWN: ramp accumulator/state/counter history required",
        "0x7FA4AA": selected,
        "bar_D564_base": round(bar(a6), 2) if a6 is not None else "UNKNOWN",
        "bar_final": "UNKNOWN unless final normalized target known",
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--a0", type=int)
    p.add_argument("--rpm", type=int)
    p.add_argument("--temp-like", type=int)
    p.add_argument("--state", type=int, choices=[2, 4, 8])
    p.add_argument("--correction1", type=int)
    p.add_argument("--correction2", type=int)
    p.add_argument("--test", action="store_true")
    q = p.parse_args()
    if q.test:
        # Exact knot test anchors D564 decode and index ordering.
        assert d564(250, 20) == 14563
        assert d564(900, 90) == 8010
        assert d564(1000, 60) == 8010
        print("PASS D564 knots; SHA-256 verified")
        return
    corrections = (
        (q.correction1, q.correction2)
        if q.correction1 is not None and q.correction2 is not None
        else None
    )
    for k, v in simulate(
        q.a0, q.rpm, q.temp_like, {"state": q.state, "a6_corrections": corrections}
    ).items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
