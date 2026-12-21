#!/usr/bin/env python3
"""Offline CAN frame-drop emulator for captured SavvyCAN vehicle traffic.

Reads a normal SavvyCAN CSV capture, learns the timing of PCM candidate frames,
then simulates a fault where selected frame(s) stop being sent or are skipped.
It reports the first dropped frame and the point where a receiver with a given
timeout would flag a missing/invalid message.

This is an offline model only. It does not prove TCM U2023 without a real
receiver or a full-bus fault capture; it defines exactly what to look for.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import statistics
from pathlib import Path


PCM_CANDIDATES = (
    "108CF1F0",  # DBC Engine_Data; 20 ms
    "17A9FFE0",  # RPM-correlated candidate; 20 ms
    "17B1FFF0",  # unknown engine candidate; 20 ms
    "17D5FFF0",  # unknown engine/load candidate; 40 ms
    "17E80420",  # coolant/engine-status candidate; 150 ms
)


def read_capture(path: Path):
    """Yield (relative_seconds_accumulated, id_hex_upper, length, data_bytes)."""
    opener = gzip.open if path.suffix.lower() == ".gz" else open
    prev = None
    acc = 0
    first = None
    with opener(path, "rt", errors="replace", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if not header:
            return
        for row in reader:
            if len(row) < 7:
                continue
            try:
                ts = int(row[0])
                idv = row[1].strip().upper().removeprefix("0X")
                ln = int(row[5])
                data = bytes(int(x, 16) for x in row[6 : 6 + ln] if x.strip())
            except (ValueError, IndexError):
                continue
            if prev is not None and ts < prev:
                acc += 1 << 32  # 32-bit device microsecond counter wrap
            prev = ts
            if first is None:
                first = acc + ts
            # Relative to the first frame in the capture.
            t = ((acc + ts) - first) / 1_000_000.0
            yield t, idv, ln, data


def load_timings(path: Path, watch_ids: set[str]):
    times: dict[str, list[float]] = {k: [] for k in watch_ids}
    samples: dict[str, list[bytes]] = {k: [] for k in watch_ids}
    total = 0
    t_max = 0.0
    for t, idv, _ln, data in read_capture(path):
        total += 1
        t_max = max(t_max, t)
        if idv in times:
            times[idv].append(t)
            if len(samples[idv]) < 5:
                samples[idv].append(data)
    return times, samples, total, t_max


def summarize(times: dict[str, list[float]]):
    out = {}
    for idv, arr in times.items():
        if len(arr) < 2:
            out[idv] = {"frames": len(arr)}
            continue
        dts = [b - a for a, b in zip(arr, arr[1:])]
        med = statistics.median(dts)
        out[idv] = {
            "frames": len(arr),
            "median_ms": med * 1000.0,
            "min_ms": min(dts) * 1000.0,
            "max_ms": max(dts) * 1000.0,
            "gaps_gt_3x_median": sum(1 for d in dts if d > 3 * med),
        }
    return out


def emulate_stop(
    arr: list[float],
    fault_at: float,
    timeout_ms: float,
):
    """Simulate the watched frame disappearing at fault_at (seconds)."""
    if not arr:
        return None
    # Last frame sent strictly before fault_at.
    before = [t for t in arr if t < fault_at]
    after = [t for t in arr if t >= fault_at]
    if not before:
        return {"error": "fault_at is before the first captured frame"}
    last_sent = before[-1]
    first_expected_after = after[0] if after else None
    # Receiver timeout crossing, from last sent frame.
    deadline = last_sent + timeout_ms / 1000.0
    timeout_crossed = deadline
    return {
        "fault_at_s": fault_at,
        "last_sent_s": last_sent,
        "first_missed_s": first_expected_after,
        "first_missed_after_fault_ms": (
            (first_expected_after - fault_at) * 1000.0
            if first_expected_after is not None
            else None
        ),
        "frame_period_ms_at_fault": (
            (after[0] - before[-1]) * 1000.0 if after else None
        ),
        "dropped_after_fault": len(after),
        "timeout_ms": timeout_ms,
        "receiver_timeout_at_s": timeout_crossed,
    }


def emulate_skip(arr, start_s, every_n, count):
    """Drop every Nth frame beginning at the first frame >= start_s."""
    start_i = next((i for i, t in enumerate(arr) if t >= start_s), len(arr))
    dropped = []
    for i in range(start_i, len(arr)):
        if len(dropped) >= count:
            break
        if (i - start_i) % every_n == 0:
            dropped.append({"time_s": arr[i], "index": i})
    return {
        "start_s": start_s,
        "every_n": every_n,
        "requested_count": count,
        "dropped": dropped,
        "first_dropped": dropped[0] if dropped else None,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--capture", required=True, type=Path)
    ap.add_argument(
        "--watch-id",
        action="append",
        default=[],
        help="29-bit CAN ID hex to model (repeatable; default: PCM candidates)",
    )
    ap.add_argument(
        "--list-ids", action="store_true", help="print captured frame stats"
    )
    ap.add_argument(
        "--fault-at", type=float, default=None, help="fault time in seconds"
    )
    ap.add_argument("--timeout-ms", type=float, default=100.0)
    ap.add_argument(
        "--mode",
        choices=("stop", "skip"),
        default="stop",
        help="stop: watched ID stops after fault-at; skip: drop periodic frames",
    )
    ap.add_argument("--every", type=int, default=2, help="skip mode: every Nth frame")
    ap.add_argument(
        "--count", type=int, default=5, help="skip mode: max dropped frames"
    )
    ap.add_argument("--stop-id", default="108CF1F0", help="ID used for stop mode")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = ap.parse_args()

    watch = {x.upper().removeprefix("0X") for x in (args.watch_id or PCM_CANDIDATES)}
    times, samples, total, t_max = load_timings(args.capture, watch)
    stats = summarize(times)

    result = {
        "capture": str(args.capture),
        "total_frames": total,
        "duration_s": t_max,
        "ids": stats,
    }

    if args.mode == "stop" and args.fault_at is not None:
        idv = args.stop_id.upper().removeprefix("0X")
        result["emulation"] = {
            "mode": "stop",
            "id": idv,
            **(
                emulate_stop(times.get(idv, []), args.fault_at, args.timeout_ms)
                or {"error": "no frames for watched ID"}
            ),
        }
    elif args.mode == "skip" and args.fault_at is not None:
        idv = args.stop_id.upper().removeprefix("0X")
        result["emulation"] = {
            "mode": "skip",
            "id": idv,
            **emulate_skip(times.get(idv, []), args.fault_at, args.every, args.count),
        }

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"capture={args.capture} frames={total} duration_s={t_max:.2f}")
    for idv, s in sorted(stats.items()):
        if "median_ms" in s:
            print(
                f"  0x{idv}: n={s['frames']} period_med={s['median_ms']:.1f} ms "
                f"min={s['min_ms']:.1f} max={s['max_ms']:.1f} "
                f"gaps>3x={s['gaps_gt_3x_median']}"
            )
        else:
            print(f"  0x{idv}: n={s.get('frames', 0)}")
    if "emulation" in result:
        print("emulation:", json.dumps(result["emulation"], indent=2))
        if result["emulation"].get("first_missed_s") is not None:
            print(
                "first dropped frame: "
                f"0x{result['emulation']['id']} at "
                f"{result['emulation']['first_missed_s']:.3f} s "
                f"(timeout crossing {result['emulation']['receiver_timeout_at_s']:.3f} s)"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
