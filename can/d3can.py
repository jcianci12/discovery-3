#!/usr/bin/env python3
"""Small Discovery 3 CAN log helper for LilyGO serial captures."""

from __future__ import annotations

import argparse
import csv
import bisect
import math
import re
import socket
import struct
import statistics
import threading
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

try:
    import serial
except ImportError:  # pragma: no cover - handled at runtime by capture command.
    serial = None


FRAME_RE = re.compile(
    r"^(?P<t>\d+)\s+ID=(?P<id>0x[0-9A-Fa-f]+)\s+DLC=(?P<dlc>\d+)\s+"
    r"DATA=(?P<data>[0-9A-Fa-f ]+?)(?:\s+(?P<ext>EXT))?\s*$"
)

ALT_FRAME_RE = re.compile(
    r"^(?P<t>\d+)\s+-\s+(?P<id>[0-9A-Fa-f]+)\s+(?P<ext>[SX])\s+\d+\s+"
    r"(?P<dlc>\d+)(?:\s+(?P<data>[0-9A-Fa-f ]+))?\s*$"
)


@dataclass(frozen=True)
class Frame:
    t_ms: int
    can_id: int
    dlc: int
    data: bytes
    extended: bool

    @property
    def id_hex(self) -> str:
        width = 8 if self.extended or self.can_id > 0x7FF else 3
        return f"0x{self.can_id:0{width}X}"

    @property
    def data_hex(self) -> str:
        return " ".join(f"{b:02X}" for b in self.data)


def parse_log(path: Path) -> list[Frame]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if text.startswith("Time Stamp,ID"):
        return _parse_savvycan_csv(text)
    return _parse_lilygo_text(text)


def _parse_lilygo_text(text: str) -> list[Frame]:
    frames: list[Frame] = []
    last_alt_t_us: int | None = None
    for line in text.splitlines():
        line = line.strip()
        match = FRAME_RE.match(line)
        if match:
            data = bytes(int(part, 16) for part in match.group("data").split())
            dlc = int(match.group("dlc"))
            if len(data) != dlc:
                continue
            frames.append(
                Frame(
                    t_ms=int(match.group("t")),
                    can_id=int(match.group("id"), 16),
                    dlc=dlc,
                    data=data,
                    extended=bool(match.group("ext")),
                )
            )
            continue

        match = ALT_FRAME_RE.match(line)
        if not match:
            continue
        t_us = int(match.group("t"))
        if last_alt_t_us is not None and t_us < last_alt_t_us:
            continue
        last_alt_t_us = t_us
        data_text = match.group("data") or ""
        data = bytes(int(part, 16) for part in data_text.split())
        dlc = int(match.group("dlc"))
        if len(data) != dlc:
            continue
        frames.append(
            Frame(
                t_ms=t_us // 1000,
                can_id=int(match.group("id"), 16),
                dlc=dlc,
                data=data,
                extended=match.group("ext").upper() == "X",
            )
        )
    return frames


def _parse_savvycan_csv(text: str) -> list[Frame]:
    frames: list[Frame] = []
    reader = csv.reader(text.splitlines())
    header = next(reader, None)
    if not header or "Time Stamp" not in header[0]:
        return frames
    col_idx = {name.strip(): i for i, name in enumerate(header)}
    ts_col = col_idx["Time Stamp"]
    id_col = col_idx["ID"]
    ext_col = col_idx.get("Extended", -1)
    len_col = col_idx["LEN"]
    d_start = min(i for i, name in enumerate(header) if name.startswith("D") and name[1:].isdigit())

    for row in reader:
        if len(row) < d_start + 1:
            continue
        try:
            ts_us = int(row[ts_col].strip())
            can_id = int(row[id_col].strip(), 16)
            dlc = int(row[len_col].strip())
            extended = row[ext_col].strip().lower() == "true" if ext_col >= 0 else can_id > 0x7FF
            data_bytes = []
            for i in range(dlc):
                val = row[d_start + i].strip()
                data_bytes.append(int(val, 16) if val else 0)
            data = bytes(data_bytes)
        except (ValueError, IndexError):
            continue
        frames.append(
            Frame(
                t_ms=ts_us // 1000,
                can_id=can_id,
                dlc=dlc,
                data=data,
                extended=extended,
            )
        )
    return frames


def command_stats(args: argparse.Namespace) -> int:
    frames = parse_log(args.log)
    if not frames:
        print(f"{args.log}: no frames parsed")
        return 1

    counts = Counter(frame.can_id for frame in frames)
    by_id: dict[int, list[Frame]] = defaultdict(list)
    for frame in frames:
        by_id[frame.can_id].append(frame)

    duration_ms = max(frame.t_ms for frame in frames) - min(frame.t_ms for frame in frames)
    print(f"file: {args.log}")
    print(f"frames: {len(frames)}")
    print(f"unique_ids: {len(counts)}")
    print(f"duration_ms: {duration_ms}")
    if duration_ms > 0:
        print(f"frames_per_sec: {len(frames) / (duration_ms / 1000):.1f}")
    print()
    print("top_ids:")
    for can_id, count in counts.most_common(args.limit):
        sample = by_id[can_id][0]
        print(
            f"{sample.id_hex:>10} count={count:<6} dlc={sample.dlc} "
            f"sample={sample.data_hex}"
        )
    return 0


def command_csv(args: argparse.Namespace) -> int:
    frames = parse_log(args.log)
    with args.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["t_ms", "id_hex", "id_dec", "dlc", "data_hex", "extended"])
        for frame in frames:
            writer.writerow(
                [frame.t_ms, frame.id_hex, frame.can_id, frame.dlc, frame.data_hex, frame.extended]
            )
    print(f"wrote {len(frames)} frames to {args.out}")
    return 0


def repaired_times(frames: list[Frame]) -> list[int]:
    if not frames:
        return []
    repaired = [frames[0].t_ms]
    previous_fixed = frames[0].t_ms
    for frame in frames[1:]:
        raw = frame.t_ms
        fixed = raw
        if fixed < previous_fixed:
            if raw < 1000 and previous_fixed - raw < 10_000:
                fixed = previous_fixed
                repaired.append(fixed)
                previous_fixed = fixed
                continue
            digits = len(str(raw))
            block = 10**digits
            fixed = (previous_fixed // block) * block + raw
            if fixed < previous_fixed:
                fixed += block
        repaired.append(fixed)
        previous_fixed = fixed
    return repaired


def command_asc(args: argparse.Namespace) -> int:
    frames = parse_log(args.log)
    times = repaired_times(frames)
    if not frames:
        print(f"{args.log}: no frames parsed")
        return 1
    start = times[0] if args.relative_time else 0
    with args.out.open("w", encoding="ascii", newline="\n") as handle:
        handle.write("date Wed May 06 12:00:00.000 2026\n")
        handle.write("base hex  timestamps absolute\n")
        handle.write("internal events logged\n")
        handle.write("// exported from LilyGO text capture by d3can.py\n")
        handle.write("Begin Triggerblock\n")
        for frame, fixed_time in zip(frames, times):
            seconds = (fixed_time - start) / 1000.0
            can_id = f"{frame.can_id:X}x" if frame.extended or frame.can_id > 0x7FF else f"{frame.can_id:X}"
            data = " ".join(f"{byte:02X}" for byte in frame.data)
            handle.write(
                f" {seconds:12.6f} {args.channel}  {can_id:<10} Rx   d {frame.dlc} {data}\n"
            )
        handle.write("End TriggerBlock\n")
    print(f"wrote {len(frames)} frames to {args.out}")
    return 0


def command_diff(args: argparse.Namespace) -> int:
    left = parse_log(args.left)
    right = parse_log(args.right)
    left_counts = Counter(frame.can_id for frame in left)
    right_counts = Counter(frame.can_id for frame in right)
    all_ids = sorted(set(left_counts) | set(right_counts))

    print(f"left:  {args.left} ({len(left)} frames)")
    print(f"right: {args.right} ({len(right)} frames)")
    print()
    print(f"{'id':>10} {'left':>8} {'right':>8} {'delta':>8}")
    for can_id in all_ids:
        delta = right_counts[can_id] - left_counts[can_id]
        if args.changed_only and delta == 0:
            continue
        width = 8 if can_id > 0x7FF else 3
        print(f"0x{can_id:0{width}X} {left_counts[can_id]:8} {right_counts[can_id]:8} {delta:8}")
    return 0


def command_watch(args: argparse.Namespace) -> int:
    target = int(args.can_id, 16) if args.can_id.lower().startswith("0x") else int(args.can_id)
    frames = [frame for frame in parse_log(args.log) if frame.can_id == target]
    for frame in frames[: args.limit]:
        print(f"{frame.t_ms:>8} {frame.id_hex} [{frame.dlc}] {frame.data_hex}")
    print(f"shown={min(len(frames), args.limit)} total={len(frames)}")
    return 0


def iter_signals(frame: Frame, widths: set[int]) -> list[tuple[str, int]]:
    signals: list[tuple[str, int]] = []
    data = frame.data
    if 8 in widths:
        for index, value in enumerate(data):
            signals.append((f"u8_b{index}", value))
    if 16 in widths:
        for index in range(max(0, len(data) - 1)):
            be = (data[index] << 8) | data[index + 1]
            le = data[index] | (data[index + 1] << 8)
            signals.append((f"u16be_b{index}", be))
            signals.append((f"u16le_b{index}", le))
    return signals


def summarise_signals(frames: list[Frame], widths: set[int]) -> dict[tuple[int, str], dict[str, float]]:
    values: dict[tuple[int, str], list[int]] = defaultdict(list)
    for frame in frames:
        for signal_name, value in iter_signals(frame, widths):
            values[(frame.can_id, signal_name)].append(value)

    summary: dict[tuple[int, str], dict[str, float]] = {}
    for key, vals in values.items():
        if not vals:
            continue
        summary[key] = {
            "count": float(len(vals)),
            "min": float(min(vals)),
            "max": float(max(vals)),
            "mean": float(statistics.fmean(vals)),
            "stdev": float(statistics.pstdev(vals)) if len(vals) > 1 else 0.0,
        }
    return summary


def parse_widths(raw: str) -> set[int]:
    widths = {int(part.strip()) for part in raw.split(",") if part.strip()}
    invalid = widths - {8, 16}
    if invalid:
        raise argparse.ArgumentTypeError(f"unsupported widths: {sorted(invalid)}")
    return widths


def command_signals(args: argparse.Namespace) -> int:
    frames = parse_log(args.log)
    summary = summarise_signals(frames, args.widths)
    rows = []
    for (can_id, signal), stats in summary.items():
        if stats["count"] < args.min_count:
            continue
        if stats["max"] - stats["min"] < args.min_span:
            continue
        width = 8 if can_id > 0x7FF else 3
        rows.append(
            (
                stats["stdev"],
                stats["max"] - stats["min"],
                f"0x{can_id:0{width}X}",
                signal,
                stats,
            )
        )
    rows.sort(reverse=True)
    print(f"file: {args.log}")
    print(f"frames: {len(frames)}")
    print(f"signals: {len(rows)}")
    print()
    print(f"{'id':>10} {'signal':>10} {'count':>7} {'min':>8} {'max':>8} {'mean':>10} {'span':>8} {'stdev':>10}")
    for _, span, id_hex, signal, stats in rows[: args.limit]:
        print(
            f"{id_hex:>10} {signal:>10} {stats['count']:7.0f} "
            f"{stats['min']:8.0f} {stats['max']:8.0f} {stats['mean']:10.2f} "
            f"{span:8.0f} {stats['stdev']:10.2f}"
        )
    return 0


def command_candidates(args: argparse.Namespace) -> int:
    labelled: list[tuple[str, Path, dict[tuple[int, str], dict[str, float]]]] = []
    widths = args.widths
    for item in args.state:
        if "=" not in item:
            raise SystemExit(f"state must be label=path, got {item!r}")
        label, raw_path = item.split("=", 1)
        path = Path(raw_path)
        frames = parse_log(path)
        labelled.append((label, path, summarise_signals(frames, widths)))

    all_keys = set()
    for _, _, summary in labelled:
        all_keys.update(summary)

    rows = []
    for key in all_keys:
        per_state = []
        missing = False
        for label, _, summary in labelled:
            stats = summary.get(key)
            if not stats or stats["count"] < args.min_count:
                missing = True
                break
            per_state.append((label, stats))
        if missing:
            continue

        means = [stats["mean"] for _, stats in per_state]
        state_span = max(means) - min(means)
        if state_span < args.min_state_span:
            continue
        within_noise = statistics.fmean(stats["stdev"] for _, stats in per_state)
        score = state_span / (within_noise + 1.0)
        can_id, signal = key
        width = 8 if can_id > 0x7FF else 3
        rows.append((score, state_span, within_noise, f"0x{can_id:0{width}X}", signal, per_state))

    rows.sort(reverse=True)
    print("candidate signals by labelled state separation")
    print(f"states: {', '.join(label for label, _, _ in labelled)}")
    print()
    for score, state_span, noise, id_hex, signal, per_state in rows[: args.limit]:
        parts = " ".join(f"{label}={stats['mean']:.1f}" for label, stats in per_state)
        print(
            f"{id_hex:>10} {signal:>10} score={score:8.2f} "
            f"state_span={state_span:8.1f} noise={noise:8.1f} {parts}"
        )
    return 0


def command_eas(args: argparse.Namespace) -> int:
    frames = parse_log(args.log)
    ids = {0x12E9E6A0, 0x17CCE6A0, 0x04C1F6B0, 0x17C404B0, 0x17BDFFE0}
    labels = {
        0x12E9E6A0: "height-like 4-corner candidate",
        0x17CCE6A0: "height/target/status candidate",
        0x04C1F6B0: "pressure/height-related candidate",
        0x17C404B0: "state/status candidate",
        0x17BDFFE0: "state/status candidate",
    }
    print(f"file: {args.log}")
    print()
    for can_id in sorted(ids):
        selected = [frame for frame in frames if frame.can_id == can_id]
        if not selected:
            continue
        print(f"{Frame(0, can_id, 0, b'', True).id_hex} {labels[can_id]} count={len(selected)}")
        first = selected[0]
        last = selected[-1]
        print(f"  first: t={first.t_ms} data={first.data_hex}")
        print(f"  last:  t={last.t_ms} data={last.data_hex}")
        cols = list(zip(*[frame.data for frame in selected]))
        for index, col in enumerate(cols):
            uniq = sorted(set(col))
            if len(uniq) <= 10:
                unique_text = ",".join(f"{value:02X}" for value in uniq)
            else:
                unique_text = f"{len(uniq)} values"
            print(
                f"  b{index}: min={min(col):02X} max={max(col):02X} "
                f"mean={statistics.fmean(col):6.1f} unique={unique_text}"
            )
        if can_id == 0x12E9E6A0 and first.dlc == 8:
            values = [(first.data[i] << 8) | first.data[i + 1] for i in (0, 2, 4, 6)]
            print(
                "  height_u16be_guess: "
                f"b0:b1={values[0]} b2:b3={values[1]} "
                f"b4:b5={values[2]} b6:b7={values[3]}"
            )
        print()
    return 0


def extract_signal(frame: Frame, signal: str) -> int:
    if signal.startswith("u8_b"):
        return frame.data[int(signal[4:])]
    if signal.startswith("u16be_b"):
        index = int(signal[7:])
        return (frame.data[index] << 8) | frame.data[index + 1]
    if signal.startswith("u16le_b"):
        index = int(signal[7:])
        return frame.data[index] | (frame.data[index + 1] << 8)
    raise ValueError(f"unsupported signal {signal}")


def command_events(args: argparse.Namespace) -> int:
    frames = parse_log(args.log)
    if not frames:
        print("no frames")
        return 1
    times = repaired_times(frames)
    t0 = times[0]
    samples = []
    for frame, fixed_time in zip(frames, times):
        if frame.can_id != args.can_id:
            continue
        try:
            value = extract_signal(frame, args.signal)
        except (IndexError, ValueError):
            continue
        samples.append(((fixed_time - t0) / 1000.0, value, frame.data_hex))

    events = []
    in_event = False
    current = None
    baseline_window: list[int] = []
    previous_value = None
    for t, value, payload in samples:
        baseline_window.append(value)
        if len(baseline_window) > args.baseline_samples:
            baseline_window.pop(0)
        baseline = statistics.median(baseline_window)
        delta = value - baseline
        step = 0 if previous_value is None else value - previous_value
        previous_value = value
        trigger = abs(delta) >= args.threshold or abs(step) >= args.step_threshold
        if trigger and not in_event:
            in_event = True
            current = {
                "start": t,
                "end": t,
                "min": value,
                "max": value,
                "baseline": baseline,
                "payload_start": payload,
                "payload_end": payload,
            }
        elif in_event and current:
            current["end"] = t
            current["min"] = min(current["min"], value)
            current["max"] = max(current["max"], value)
            current["payload_end"] = payload
            if not trigger and (t - current["end"]) > args.merge_gap:
                pass
        if in_event and current and not trigger:
            # Close after the signal returns near baseline for one sample; nearby events are merged later.
            events.append(current)
            in_event = False
            current = None
    if current:
        events.append(current)

    merged = []
    for event in events:
        if merged and event["start"] - merged[-1]["end"] <= args.merge_gap:
            merged[-1]["end"] = event["end"]
            merged[-1]["min"] = min(merged[-1]["min"], event["min"])
            merged[-1]["max"] = max(merged[-1]["max"], event["max"])
            merged[-1]["payload_end"] = event["payload_end"]
        else:
            merged.append(event)

    id_hex = f"0x{args.can_id:X}"
    print(f"events for {id_hex}:{args.signal} threshold={args.threshold} step={args.step_threshold}")
    print(f"samples={len(samples)} events={len(merged)}")
    for i, event in enumerate(merged[: args.limit], 1):
        span = event["max"] - event["min"]
        print(
            f"{i:02d} {event['start']:8.2f}s-{event['end']:8.2f}s "
            f"dur={event['end']-event['start']:6.2f}s min={event['min']:6.1f} "
            f"max={event['max']:6.1f} span={span:6.1f} start={event['payload_start']} end={event['payload_end']}"
        )
    return 0


def command_window(args: argparse.Namespace) -> int:
    frames = parse_log(args.log)
    times = repaired_times(frames)
    if not frames:
        return 1
    t0 = times[0]
    wanted = {int(raw, 16) if raw.lower().startswith("0x") else int(raw) for raw in args.ids}
    for frame, fixed_time in zip(frames, times):
        t = (fixed_time - t0) / 1000.0
        if t < args.start or t > args.end or frame.can_id not in wanted:
            continue
        print(f"{t:8.3f}s {frame.id_hex} [{frame.dlc}] {frame.data_hex}")
    return 0


def height_values(frame: Frame) -> tuple[int, int, int, int] | None:
    if frame.can_id != 0x12E9E6A0 or frame.dlc < 8:
        return None
    return tuple((frame.data[i] << 8) | frame.data[i + 1] for i in (0, 2, 4, 6))


def command_event_report(args: argparse.Namespace) -> int:
    frames = parse_log(args.log)
    if not frames:
        print("no frames")
        return 1

    times = repaired_times(frames)
    t0 = times[0]
    height_samples: list[tuple[float, tuple[int, int, int, int], str]] = []
    for frame, fixed_time in zip(frames, times):
        values = height_values(frame)
        if values is None:
            continue
        height_samples.append(((fixed_time - t0) / 1000.0, values, frame.data_hex))

    if not height_samples:
        print("no 0x12E9E6A0 height samples found")
        return 1

    events = []
    active = None
    baselines = [[], [], [], []]
    previous: tuple[int, int, int, int] | None = None

    for t, values, payload in height_samples:
        medians = []
        for index, value in enumerate(values):
            baselines[index].append(value)
            if len(baselines[index]) > args.baseline_samples:
                baselines[index].pop(0)
            medians.append(statistics.median(baselines[index]))

        deltas = [value - baseline for value, baseline in zip(values, medians)]
        steps = [0, 0, 0, 0] if previous is None else [
            value - old for value, old in zip(values, previous)
        ]
        previous = values

        max_delta = max(abs(delta) for delta in deltas)
        max_step = max(abs(step) for step in steps)
        triggered = max_delta >= args.threshold or max_step >= args.step_threshold

        if triggered:
            if active is None:
                active = {
                    "start": t,
                    "last_trigger": t,
                    "end": t,
                    "mins": list(values),
                    "maxs": list(values),
                    "max_delta": max_delta,
                    "max_step": max_step,
                    "payload_start": payload,
                    "payload_end": payload,
                }
            else:
                active["last_trigger"] = t
                active["end"] = t
                active["max_delta"] = max(active["max_delta"], max_delta)
                active["max_step"] = max(active["max_step"], max_step)
                active["payload_end"] = payload
            for index, value in enumerate(values):
                active["mins"][index] = min(active["mins"][index], value)
                active["maxs"][index] = max(active["maxs"][index], value)
        elif active is not None:
            active["end"] = t
            for index, value in enumerate(values):
                active["mins"][index] = min(active["mins"][index], value)
                active["maxs"][index] = max(active["maxs"][index], value)
            if t - active["last_trigger"] >= args.merge_gap:
                events.append(active)
                active = None

    if active is not None:
        events.append(active)

    merged = []
    for event in events:
        if merged and event["start"] - merged[-1]["end"] <= args.merge_gap:
            previous_event = merged[-1]
            previous_event["end"] = event["end"]
            previous_event["last_trigger"] = event["last_trigger"]
            previous_event["max_delta"] = max(previous_event["max_delta"], event["max_delta"])
            previous_event["max_step"] = max(previous_event["max_step"], event["max_step"])
            previous_event["payload_end"] = event["payload_end"]
            previous_event["mins"] = [
                min(left, right) for left, right in zip(previous_event["mins"], event["mins"])
            ]
            previous_event["maxs"] = [
                max(left, right) for left, right in zip(previous_event["maxs"], event["maxs"])
            ]
        else:
            merged.append(event)

    candidate_ids = [
        0x17CCE6A0,
        0x04C1F6B0,
        0x17B80030,
        0x17C404B0,
        0x1544F9F0,
        0x0BD5FDF0,
    ]
    id_labels = {
        0x17CCE6A0: "target/status",
        0x04C1F6B0: "pressure/activity",
        0x17B80030: "compressor/status",
        0x17C404B0: "temp/status",
        0x1544F9F0: "4-lane activity",
        0x0BD5FDF0: "activity/status",
    }

    print(
        "height disturbance report "
        f"threshold={args.threshold} step={args.step_threshold} samples={len(height_samples)}"
    )
    print(f"events={len(merged)}")
    lane_names = ("b0:b1", "b2:b3", "b4:b5", "b6:b7")
    for index, event in enumerate(merged[: args.limit], 1):
        start = max(0.0, event["start"] - args.pad)
        end = event["end"] + args.pad
        print()
        print(
            f"{index:02d} {event['start']:8.2f}s-{event['end']:8.2f}s "
            f"dur={event['end'] - event['start']:5.2f}s "
            f"max_delta={event['max_delta']:5.1f} max_step={event['max_step']:5.1f}"
        )
        for lane, low, high in zip(lane_names, event["mins"], event["maxs"]):
            print(f"   height {lane:<5} min={low:5.0f} max={high:5.0f} span={high - low:5.0f}")
        print(f"   payload {event['payload_start']} -> {event['payload_end']}")

        by_id: dict[int, list[str]] = defaultdict(list)
        for frame, fixed_time in zip(frames, times):
            t = (fixed_time - t0) / 1000.0
            if t < start or t > end or frame.can_id not in candidate_ids:
                continue
            by_id[frame.can_id].append(frame.data_hex)

        for can_id in candidate_ids:
            payloads = by_id.get(can_id, [])
            if not payloads:
                continue
            unique = list(dict.fromkeys(payloads))
            id_hex = f"0x{can_id:08X}"
            if len(unique) <= 3:
                change_text = " | ".join(unique)
            else:
                change_text = f"{unique[0]} -> {unique[-1]} ({len(unique)} unique)"
            print(f"   {id_hex} {id_labels[can_id]:<17} {change_text}")
    return 0


def command_capture(args: argparse.Namespace) -> int:
    if serial is None:
        raise SystemExit("pyserial is required for live capture: pip install pyserial")

    if args.countdown > 0:
        print(f"Capture starts in {args.countdown}s")
        for remaining in range(args.countdown, 0, -1):
            print(f"\rpress control at 0: {remaining:>3}s", end="", flush=True)
            time.sleep(1)
        print("\rCAPTURING NOW - press the control now.          ")

    commands = [
        "mode listen",
        f"pins {args.tx_pin} {args.rx_pin}",
        f"speed {args.speed}",
        "start",
        "status",
    ]

    frame_count = 0
    unique_ids: set[int] = set()
    transcript_lines: list[str] = []
    last_alt_t_us: int | None = None
    started = time.time()

    def drain_for(handle, seconds: float, echo: bool = False) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            text = handle.read(4096).decode("utf-8", errors="replace")
            if echo and text:
                for raw_line in text.splitlines():
                    if raw_line.strip():
                        print(raw_line)

    with serial.Serial(args.port, baudrate=args.baud, timeout=0.05) as handle:
        handle.dtr = False
        handle.rts = False
        time.sleep(0.5)
        handle.reset_input_buffer()

        for command in commands:
            handle.write((command + "\n").encode("ascii"))
            handle.flush()
            drain_for(handle, 0.25, echo=args.verbose)

        print(
            f"capturing {args.duration}s from {args.port} "
            f"TX=GPIO{args.tx_pin} RX=GPIO{args.rx_pin} {args.speed}k -> {args.out}"
        )
        end = time.monotonic() + args.duration
        last_progress_second = -1
        while time.monotonic() < end:
            if args.progress:
                remaining = max(0, int(round(end - time.monotonic())))
                if remaining != last_progress_second:
                    print(
                        f"\rcapturing: {remaining:>3}s remaining, "
                        f"frames={frame_count}, ids={len(unique_ids)}",
                        end="",
                        flush=True,
                    )
                    last_progress_second = remaining
            text = handle.read(4096).decode("utf-8", errors="replace")
            for raw_line in text.splitlines():
                line = raw_line.strip()
                match = FRAME_RE.match(line)
                alt_match = ALT_FRAME_RE.match(line) if not match else None
                if alt_match:
                    alt_t_us = int(alt_match.group("t"))
                    if last_alt_t_us is not None and alt_t_us < last_alt_t_us:
                        continue
                    last_alt_t_us = alt_t_us
                if not match:
                    if not alt_match and args.verbose and line:
                        print(line)
                    if not alt_match:
                        continue
                transcript_lines.append(line + "\n")
                frame_count += 1
                unique_ids.add(int((match or alt_match).group("id"), 16))
                if args.print_frames:
                    print(line)
        if args.progress:
            print()

        status_text = ""
        if not args.no_status:
            handle.write(b"status\n")
            handle.flush()
            status_end = time.monotonic() + 0.6
            chunks: list[str] = []
            while time.monotonic() < status_end:
                chunks.append(handle.read(4096).decode("utf-8", errors="replace"))
            status_text = "".join(chunks)

    args.out.write_text("".join(transcript_lines), encoding="utf-8")
    elapsed = time.time() - started
    print(f"saved: {args.out}")
    print(f"frames: {frame_count}")
    print(f"unique_ids: {len(unique_ids)}")
    print(f"elapsed_s: {elapsed:.1f}")
    for line in status_text.splitlines():
        if "status:" in line:
            print(line)
    return 0


def configure_lilygo(handle, args: argparse.Namespace, verbose: bool = False) -> None:
    commands = [
        "mode listen",
        f"pins {args.tx_pin} {args.rx_pin}",
        f"speed {args.speed}",
        "start",
        "status",
    ]

    def drain_for(seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            text = handle.read(4096).decode("utf-8", errors="replace")
            if verbose and text:
                for raw_line in text.splitlines():
                    if raw_line.strip():
                        print(raw_line)

    handle.dtr = False
    handle.rts = False
    time.sleep(0.5)
    handle.reset_input_buffer()
    for command in commands:
        handle.write((command + "\n").encode("ascii"))
        handle.flush()
        drain_for(0.25)


def build_gvret_frame(timestamp_us: int, can_id: int, data: bytes, extended: bool = True) -> bytes:
    flags = 0x01 if extended else 0x00
    dlc = len(data)
    return struct.pack("<B I I B B", 0xF1, timestamp_us, can_id, flags, dlc) + bytes(data)


def command_bridge(args: argparse.Namespace) -> int:
    if serial is None:
        raise SystemExit("pyserial is required: pip install pyserial")

    print("SavvyCAN GVRET bridge")
    print(f"LilyGO: {args.port} TX=GPIO{args.tx_pin} RX=GPIO{args.rx_pin} {args.speed}k")
    print(f"Connect SavvyCAN via: Network -> GVRET -> 127.0.0.1:{args.bridge_port}")
    print()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", args.bridge_port))
    server.listen(4)
    server.settimeout(1.0)

    stop_event = threading.Event()
    clients: list[socket.socket] = []
    clients_lock = threading.Lock()

    def accept_clients() -> None:
        while not stop_event.is_set():
            try:
                client, addr = server.accept()
                client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                print(f"SavvyCAN connected from {addr}")
                with clients_lock:
                    clients.append(client)
            except socket.timeout:
                continue
            except OSError:
                break

    acceptor = threading.Thread(target=accept_clients, daemon=True)
    acceptor.start()

    frame_count = 0
    unique_ids: set[int] = set()

    with serial.Serial(args.port, baudrate=args.baud, timeout=0.05) as handle:
        configure_lilygo(handle, args, verbose=args.verbose)
        print("Streaming... Ctrl+C to stop.")
        stream_start = time.monotonic()
        last_progress = stream_start
        last_frame_count = 0

        try:
            while not stop_event.is_set():
                text = handle.read(4096).decode("utf-8", errors="replace")
                now = time.monotonic()
                for raw_line in text.splitlines():
                    line = raw_line.strip()
                    match = FRAME_RE.match(line)
                    if not match:
                        continue
                    data = bytes(int(part, 16) for part in match.group("data").split())
                    dlc = int(match.group("dlc"))
                    if len(data) != dlc:
                        continue
                    can_id = int(match.group("id"), 16)
                    extended = bool(match.group("ext")) or can_id > 0x7FF
                    timestamp_us = int((now - stream_start) * 1_000_000)

                    gvret = build_gvret_frame(timestamp_us, can_id, data, extended)
                    with clients_lock:
                        dead = []
                        for client in clients:
                            try:
                                client.sendall(gvret)
                            except (OSError, ConnectionError):
                                dead.append(client)
                        for client in dead:
                            clients.remove(client)
                            print("SavvyCAN client disconnected")
                    frame_count += 1
                    unique_ids.add(can_id)

                if args.progress and now - last_progress >= 2.0:
                    rate = (frame_count - last_frame_count) / (now - last_progress) if now > last_progress else 0
                    print(
                        f"\rframes={frame_count} ids={len(unique_ids)} "
                        f"rate={rate:.0f}/s clients={len(clients)}",
                        end="",
                        flush=True,
                    )
                    last_progress = now
                    last_frame_count = frame_count
        except KeyboardInterrupt:
            pass

    stop_event.set()
    server.close()
    with clients_lock:
        for client in clients:
            try:
                client.close()
            except OSError:
                pass
    elapsed = time.monotonic() - stream_start
    if args.progress:
        print()
    print(f"bridge stopped: {frame_count} frames, {len(unique_ids)} IDs, {elapsed:.1f}s")
    return 0


def command_leak(args: argparse.Namespace) -> int:
    """Monitor height sensor drift while vehicle is stationary (engine on, not touching controls).

    Captures 0x12E9E6A0 frames and reports if any corner value drifts
    by more than a threshold, which would indicate a slow valve-block leak
    rather than a sensor glitch.
    """
    if serial is None:
        raise SystemExit("pyserial is required: pip install pyserial")

    settle = args.settle
    duration = args.duration
    threshold = args.threshold

    print("Static leak monitor")
    print(f"LilyGO: {args.port} TX=GPIO{args.tx_pin} RX=GPIO{args.rx_pin} {args.speed}k")
    print("Ensure vehicle is stationary, engine running, doors closed, no controls touched.")
    print(f"Settle: {settle}s  Duration: {duration}s  Threshold: {threshold} counts")

    if settle > 0:
        print(f"\nWaiting {settle}s for suspension to settle...")
        time.sleep(settle)

    print("Starting capture...")
    frames: list[Frame] = []

    with serial.Serial(args.port, baudrate=args.baud, timeout=0.05) as handle:
        configure_lilygo(handle, args, verbose=False)
        capture_start = time.monotonic()
        while time.monotonic() - capture_start < duration:
            text = handle.read(4096).decode("utf-8", errors="replace")
            for raw_line in text.splitlines():
                match = FRAME_RE.match(raw_line.strip())
                if not match:
                    continue
                data = bytes(int(part, 16) for part in match.group("data").split())
                if len(data) != int(match.group("dlc")):
                    continue
                can_id = int(match.group("id"), 16)
                if can_id != 0x12E9E6A0:
                    continue
                frames.append(
                    Frame(
                        t_ms=int(match.group("t")),
                        can_id=can_id,
                        dlc=int(match.group("dlc")),
                        data=data,
                        extended=True,
                    )
                )

    if not frames:
        print("No 0x12E9E6A0 height frames captured.")
        return 1

    lane_names = ("b1 (corner A)", "b3 (corner B)", "b5 (gallery?)", "b7 (corner D)")
    lanes: list[list[tuple[float, int]]] = [[], [], [], []]
    t0 = frames[0].t_ms
    for frame in frames:
        t = (frame.t_ms - t0) / 1000.0
        lane_indices = (1, 3, 5, 7) if frame.dlc >= 8 else ()
        for lane_idx, values in zip(lane_indices, lanes):
            values.append((t, frame.data[lane_idx]))

    print(f"\nCaptured {len(frames)} height frames over {duration:.0f}s")
    print()

    drift_detected = False
    for lane_idx, (name, values) in enumerate(zip(lane_names, lanes)):
        if not values:
            continue
        byte_vals = [v for _, v in values]
        lo = min(byte_vals)
        hi = max(byte_vals)
        span = hi - lo
        mean = statistics.fmean(byte_vals)
        marker = " *** LEAK / DRIFT DETECTED ***" if span >= threshold else ""
        status = "DRIFT" if span >= threshold else "stable"
        print(
            f"  {name:<16} min={lo:3d} max={hi:3d} span={span:3d} "
            f"mean={mean:6.1f}  [{status}]{marker}"
        )
        if span >= threshold:
            drift_detected = True
            # Simple linear regression for drift rate
            times = [t for t, _ in values]
            n = len(times)

            def slope(xs, ys):
                mean_x = statistics.fmean(xs)
                mean_y = statistics.fmean(ys)
                num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
                den = sum((x - mean_x) ** 2 for x in xs)
                return num / den if den else 0.0

            rate = slope(times, byte_vals)
            print(f"          drift rate: {rate:+.2f} counts/s")

    print()
    if drift_detected:
        print(
            "CONCLUSION: Height drift detected while stationary.\n"
            "This points to a slow valve-block or air-spring leak,\n"
            "not an intermittent sensor fault."
        )
    else:
        print(
            "CONCLUSION: No height drift detected while stationary.\n"
            "If re-leveling still occurs while driving, the cause is likely\n"
            "an intermittent height sensor or wiring fault on bumps/turns."
        )
    return 0


def command_corners(args: argparse.Namespace) -> int:
    """Analyse a drive capture to suggest corner-to-byte mapping.

    Compares 0x12E9E6A0 lane values with 0x1544F9F0 body-accel or
    lateral/longitudinal cues to guess which byte is which corner.
    Also looks for the lane that moves opposite to others (cross-axle pattern).
    """
    frames = parse_log(args.log)
    if not frames:
        print("no frames")
        return 1

    height = [(frame, hv) for frame in frames if (hv := height_values(frame)) is not None]
    if not height:
        print("no 0x12E9E6A0 frames found")
        return 1

    lanes = [(1, "b1"), (3, "b3"), (5, "b5"), (7, "b7")]
    deltas_per_lane: dict[str, list[tuple[float, int, str]]] = {name: [] for _, name in lanes}

    times = repaired_times(frames)
    frame_time_map = {id(frame): (fixed - times[0]) / 1000.0 for frame, fixed in zip(frames, times)}
    time_by_frame = {id(f): t for f, t in zip(frames, [((rt - times[0]) / 1000.0) for rt in repaired_times(frames)])}

    for frame, hv in height:
        if frame.dlc < 8:
            continue
        t = time_by_frame.get(id(frame), 0)
        for byte_idx, name in lanes:
            deltas_per_lane[name].append((t, hv[byte_idx // 2], frame.data_hex))

    print(f"file: {args.log}")
    print(f"height frames: {len(height)}")
    print()

    total_spans = {}
    for name, values in deltas_per_lane.items():
        vals = [v for _, v, _ in values]
        total_spans[name] = max(vals) - min(vals)

    # Find correlations between lanes
    print("Corner correlation matrix (Pearson r):")
    print(f"{'':>6}", end="")
    lane_names = [name for _, name in lanes]
    for name in lane_names:
        print(f" {name:>8}", end="")
    print()

    for i, (_, name_i) in enumerate(lanes):
        vals_i = [v for _, v, _ in deltas_per_lane[name_i]]
        print(f"{name_i:>6}", end="")
        for j, (_, name_j) in enumerate(lanes):
            if i == j:
                print(f" {'1.00':>8}", end="")
            else:
                vals_j = [v for _, v, _ in deltas_per_lane[name_j]]
                n = min(len(vals_i), len(vals_j))
                if n < 2:
                    print(f" {'n/a':>8}", end="")
                    continue
                r = statistics.correlation(vals_i[:n], vals_j[:n]) if hasattr(statistics, "correlation") else 0
                print(f" {r:8.2f}", end="")
        print()

    print()
    print("Total span per lane:")
    for name, span in sorted(total_spans.items(), key=lambda x: -x[1]):
        label = " <- likely a corner" if span > 50 else " <- likely gallery/status"
        print(f"  {name}: {span:.0f} counts{label}")

    # Look at the 0x1544F9F0 lateral/long candidate
    accel = [(frame, frame.data) for frame in frames if frame.can_id == 0x1544F9F0]
    if accel:
        print()
        print("0x1544F9F0 lateral/long activity detected (may help corner mapping)")

    return 0


def command_record(args: argparse.Namespace) -> int:
    if serial is None:
        raise SystemExit("pyserial is required for live capture: pip install pyserial")

    print("Manual CAN recorder")
    print(f"port={args.port} TX=GPIO{args.tx_pin} RX=GPIO{args.rx_pin} speed={args.speed}k")
    print(f"output={args.out}")
    input("Press Enter to arm and configure the LilyGO...")

    stop_event = threading.Event()

    def wait_for_stop() -> None:
        input("Recording. Press Enter to stop...\n")
        stop_event.set()

    frame_count = 0
    unique_ids: set[int] = set()
    last_alt_t_us: int | None = None
    started = time.monotonic()
    last_progress = time.monotonic()

    with serial.Serial(args.port, baudrate=args.baud, timeout=0.05) as handle:
        configure_lilygo(handle, args, verbose=args.verbose)
        print("Ready.")
        input("Press Enter to START recording...")
        print("RECORDING NOW. Press Enter to stop.")
        started = time.monotonic()
        last_progress = started
        stopper = threading.Thread(target=wait_for_stop, daemon=True)
        stopper.start()

        with args.out.open("w", encoding="utf-8", newline="") as output:
            while not stop_event.is_set():
                text = handle.read(4096).decode("utf-8", errors="replace")
                for raw_line in text.splitlines():
                    line = raw_line.strip()
                    match = FRAME_RE.match(line)
                    alt_match = ALT_FRAME_RE.match(line) if not match else None
                    if alt_match:
                        alt_t_us = int(alt_match.group("t"))
                        if last_alt_t_us is not None and alt_t_us < last_alt_t_us:
                            continue
                        last_alt_t_us = alt_t_us
                    if not match and not alt_match:
                        continue
                    matched = match or alt_match
                    data_text = matched.group("data") or ""
                    data_len = len(data_text.split())
                    if data_len != int(matched.group("dlc")):
                        continue
                    output.write(line + "\n")
                    frame_count += 1
                    unique_ids.add(int(matched.group("id"), 16))

                now = time.monotonic()
                if args.progress and now - last_progress >= args.progress_interval:
                    elapsed = now - started
                    rate = frame_count / elapsed if elapsed else 0.0
                    print(
                        f"\relapsed={elapsed:7.1f}s frames={frame_count:<8} "
                        f"ids={len(unique_ids):<4} rate={rate:6.1f}/s",
                        end="",
                        flush=True,
                    )
                    last_progress = now
            if args.progress:
                print()

    elapsed = time.monotonic() - started
    print(f"saved: {args.out}")
    print(f"frames: {frame_count}")
    print(f"unique_ids: {len(unique_ids)}")
    print(f"elapsed_s: {elapsed:.1f}")
    if elapsed > 0:
        print(f"frames_per_sec: {frame_count / elapsed:.1f}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Discovery 3 CAN log helper")
    sub = parser.add_subparsers(dest="command", required=True)

    stats = sub.add_parser("stats", help="summarise a LilyGO serial capture")
    stats.add_argument("log", type=Path)
    stats.add_argument("--limit", type=int, default=20)
    stats.set_defaults(func=command_stats)

    csv_cmd = sub.add_parser("csv", help="convert a capture to CSV")
    csv_cmd.add_argument("log", type=Path)
    csv_cmd.add_argument("--out", type=Path, required=True)
    csv_cmd.set_defaults(func=command_csv)

    asc = sub.add_parser("asc", help="convert a capture to Vector ASC")
    asc.add_argument("log", type=Path)
    asc.add_argument("--out", type=Path, required=True)
    asc.add_argument("--channel", default="1")
    asc.add_argument("--absolute-time", dest="relative_time", action="store_false")
    asc.set_defaults(func=command_asc, relative_time=True)

    diff = sub.add_parser("diff", help="compare message counts between two captures")
    diff.add_argument("left", type=Path)
    diff.add_argument("right", type=Path)
    diff.add_argument("--changed-only", action="store_true")
    diff.set_defaults(func=command_diff)

    watch = sub.add_parser("watch", help="print frames for one CAN ID")
    watch.add_argument("log", type=Path)
    watch.add_argument("can_id")
    watch.add_argument("--limit", type=int, default=50)
    watch.set_defaults(func=command_watch)

    signals = sub.add_parser("signals", help="rank changing byte/word fields in one capture")
    signals.add_argument("log", type=Path)
    signals.add_argument("--widths", type=parse_widths, default={8, 16}, help="comma list: 8,16")
    signals.add_argument("--min-count", type=int, default=10)
    signals.add_argument("--min-span", type=float, default=1.0)
    signals.add_argument("--limit", type=int, default=30)
    signals.set_defaults(func=command_signals)

    candidates = sub.add_parser(
        "candidates",
        help="rank fields whose means separate labelled captures, e.g. normal=file access=file",
    )
    candidates.add_argument("state", nargs="+", help="label=logfile")
    candidates.add_argument("--widths", type=parse_widths, default={8, 16}, help="comma list: 8,16")
    candidates.add_argument("--min-count", type=int, default=10)
    candidates.add_argument("--min-state-span", type=float, default=5.0)
    candidates.add_argument("--limit", type=int, default=30)
    candidates.set_defaults(func=command_candidates)

    eas = sub.add_parser("eas", help="summarise current EAS-related candidate IDs")
    eas.add_argument("log", type=Path)
    eas.set_defaults(func=command_eas)

    events = sub.add_parser("events", help="detect excursions in one decoded signal")
    events.add_argument("log", type=Path)
    events.add_argument("--can-id", type=lambda x: int(x, 16) if x.lower().startswith("0x") else int(x), default=0x12E9E6A0)
    events.add_argument("--signal", default="u16be_b0")
    events.add_argument("--threshold", type=float, default=20.0)
    events.add_argument("--step-threshold", type=float, default=12.0)
    events.add_argument("--baseline-samples", type=int, default=20)
    events.add_argument("--merge-gap", type=float, default=2.0)
    events.add_argument("--limit", type=int, default=30)
    events.set_defaults(func=command_events)

    window = sub.add_parser("window", help="print selected IDs in a time window")
    window.add_argument("log", type=Path)
    window.add_argument("--start", type=float, required=True)
    window.add_argument("--end", type=float, required=True)
    window.add_argument("--ids", nargs="+", required=True)
    window.set_defaults(func=command_window)

    event_report = sub.add_parser("event-report", help="summarise likely suspension disturbance windows")
    event_report.add_argument("log", type=Path)
    event_report.add_argument("--threshold", type=float, default=35.0)
    event_report.add_argument("--step-threshold", type=float, default=18.0)
    event_report.add_argument("--baseline-samples", type=int, default=30)
    event_report.add_argument("--merge-gap", type=float, default=2.5)
    event_report.add_argument("--pad", type=float, default=1.0)
    event_report.add_argument("--limit", type=int, default=20)
    event_report.set_defaults(func=command_event_report)

    capture = sub.add_parser("capture", help="capture live LilyGO serial CAN output to a clean log")
    capture.add_argument("--port", default="COM23")
    capture.add_argument("--baud", type=int, default=115200)
    capture.add_argument("--tx-pin", type=int, default=27)
    capture.add_argument("--rx-pin", type=int, default=26)
    capture.add_argument("--speed", type=int, default=500, help="CAN bitrate in kbit/s")
    capture.add_argument("--duration", type=float, default=45.0)
    capture.add_argument("--out", type=Path, required=True)
    capture.add_argument("--print-frames", action="store_true")
    capture.add_argument("--verbose", action="store_true")
    capture.add_argument("--progress", action="store_true", help="show capture progress")
    capture.add_argument("--no-status", action="store_true", help="skip final firmware status query")
    capture.add_argument("--countdown", type=int, default=0, help="seconds to count down before capture starts")
    capture.set_defaults(func=command_capture)

    record = sub.add_parser("record", help="manual long capture: Enter to start, Enter to stop")
    record.add_argument("--port", default="COM23")
    record.add_argument("--baud", type=int, default=115200)
    record.add_argument("--tx-pin", type=int, default=27)
    record.add_argument("--rx-pin", type=int, default=26)
    record.add_argument("--speed", type=int, default=500, help="CAN bitrate in kbit/s")
    record.add_argument("--out", type=Path, required=True)
    record.add_argument("--progress", action="store_true", default=True)
    record.add_argument("--progress-interval", type=float, default=2.0)
    record.add_argument("--verbose", action="store_true")
    record.set_defaults(func=command_record)

    bridge = sub.add_parser("bridge", help="live SavvyCAN GVRET bridge over TCP")
    bridge.add_argument("--port", default="COM23")
    bridge.add_argument("--baud", type=int, default=115200)
    bridge.add_argument("--tx-pin", type=int, default=27)
    bridge.add_argument("--rx-pin", type=int, default=26)
    bridge.add_argument("--speed", type=int, default=500, help="CAN bitrate in kbit/s")
    bridge.add_argument("--bridge-port", type=int, default=35000, help="TCP port for SavvyCAN to connect to")
    bridge.add_argument("--progress", action="store_true", default=True)
    bridge.add_argument("--verbose", action="store_true")
    bridge.set_defaults(func=command_bridge)

    leak = sub.add_parser("leak", help="static leak test: capture height while vehicle is stopped")
    leak.add_argument("--port", default="COM23")
    leak.add_argument("--baud", type=int, default=115200)
    leak.add_argument("--tx-pin", type=int, default=27)
    leak.add_argument("--rx-pin", type=int, default=26)
    leak.add_argument("--speed", type=int, default=500, help="CAN bitrate in kbit/s")
    leak.add_argument("--settle", type=int, default=30, help="seconds to wait after connecting before capturing")
    leak.add_argument("--duration", type=float, default=120.0, help="capture duration in seconds")
    leak.add_argument("--threshold", type=float, default=5.0, help="height-count drift threshold for leak detection")
    leak.set_defaults(func=command_leak)

    corners = sub.add_parser("corners", help="analyse drive capture to suggest corner-to-byte mapping")
    corners.add_argument("log", type=Path, help="drive capture log to analyse")
    corners.set_defaults(func=command_corners)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
