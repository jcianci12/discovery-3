#!/usr/bin/env python3
"""Rolling CAN capture for LilyGO serial logs with automatic fault-trip triggers.

Keeps a rolling window (default: last 60 seconds) in memory while listening.
Press Enter at any time to save the previous window plus a post-trigger tail to
CSV. Auto-triggers when it sees:
  * P0087 or P2290 in an OBD/UDS DTC response (passive, or active with --poll-dtc)
  * a new CAN ID that was not present during the initial --learn period
  * a raw serial line matching --match (repeatable regex)

Usage:
  python scripts/rolling_capture.py --port COM23 --speed 500 --pins 27,26
  python scripts/rolling_capture.py --poll-dtc 2.0
  python scripts/rolling_capture.py --match "P0087|P2290|DTC"

Default mode is listen-only. --poll-dtc switches the interface to normal mode
and sends raw 29-bit OBD mode 03/07 DTC requests; use only if you are happy
for the dongle to transmit diagnostic requests.
"""

import argparse
import csv
import datetime as dt
import queue
import re
import sys
import threading
import time
from collections import deque
from pathlib import Path

try:
    import serial
except ImportError:
    sys.exit("pyserial is required: py -m pip install pyserial")

FRAME_RE = re.compile(
    r"(?P<ms>\d+)\s+ID=0x(?P<id>[0-9a-fA-F]+)\s+DLC=(?P<dlc>\d+)\s+DATA=(?P<data>[0-9a-fA-F ]*)(?:\s+(?P<flags>.*))?$"
)

# OBD / UDS DTC encoding for our target codes.
# P0087 -> two-byte OBD pair 00 87 (also present in 3-byte UDS DTC records)
# P2290 -> 22 90
DTC_PATTERNS = {
    "P0087": (0x00, 0x87),
    "P2290": (0x22, 0x90),
}
DTC_SERVICES = {0x43, 0x47, 0x4A, 0x59}  # OBD modes 03/07/0A positive, UDS 0x59

# PCM fuel-system UDS 0x22 DIDs confirmed on the car 2026-12-19:
#   1297 pressure control valve % (2 bytes, raw*100/65535)
#   1298 volume control valve % (2 bytes, raw*100/65535)
#   168E fuel rail temperature before FMEM (1 byte, raw*1.111111-144 C)
#   4926 temperature-like byte 0x7FBE93 -> used by D564 map axis (1 byte)
# Rejected with 7F 22 31: 03C2, 03C3, 03DC, F423, 0376, 0377, 1670, 12D4,
# 0324, 041F, F40A, 12D5, 12D3.
FUEL_DIDS = ["1297", "1298", "168E", "4926"]

# NNV505100 D564 base map (0x84A480), axes 0x840A06 (RPM) x 0x840F53
# (temperature-like 0x7FBE92). Used by the state-2/idle target candidate.
# This is a base-map estimate only: correction maps and final selector state
# are still unresolved, so the final rail target can be higher/lower.
D564_AXIS_RPM = (250, 300, 400, 600, 800, 900, 1000)
D564_AXIS_TEMP = (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 90, 130)
D564_CELLS = (
    (
        14563,
        14563,
        14563,
        14563,
        14563,
        14563,
        14563,
        14563,
        14563,
        14563,
        14563,
        14563,
    ),
    (
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
    ),
    (
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
        14200,
    ),
    (
        13447,
        13107,
        12926,
        12743,
        12561,
        12379,
        12197,
        12014,
        11833,
        11651,
        11469,
        11287,
    ),
    (12347, 11914, 11393, 10774, 10074, 9747, 9330, 8908, 8823, 8713, 8580, 8422),
    (11818, 11408, 10857, 10149, 9369, 9002, 8622, 8391, 8190, 8041, 8010, 8010),
    (11833, 11476, 10864, 9799, 9077, 8667, 8369, 8108, 8010, 8010, 8010, 8010),
)


def _interp_u16(x, axis, vals):
    x = min(max(x, axis[0]), axis[-1])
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


def calc_d564_setpoint_bar(rpm, temp_like):
    """Return D564 base-map pressure estimate in bar, or None without inputs."""
    if rpm is None or temp_like is None:
        return None
    # Internal RPM 0x7FA9AA is in rpm; OBD/CAN RPM is already converted to rpm.
    rows = [_interp_u16(temp_like, D564_AXIS_TEMP, row) for row in D564_CELLS]
    norm = _interp_u16(rpm, D564_AXIS_RPM, rows)
    return norm * 625.0 / 20480.0


QUIET = False


def sparkline(values, width=48):
    vals = list(values)[-width:]
    if not vals:
        return "-"
    lo, hi = min(vals), max(vals)
    levels = "▁▂▃▄▅▆▇█"
    if hi == lo:
        return levels[3] * len(vals)
    return "".join(levels[min(7, int((v - lo) / (hi - lo) * 7))] for v in vals)


def update_telemetry(frame, tele):
    idv = frame["id"]
    d = frame["data"]
    tele["rows"] += 1
    tele["recent"].append(frame)
    if idv == "17BDFFE0" and len(d) == 5 and d[2] & 0xE0 == 0x20:
        rpm = ((d[2] & 0x1F) << 8) | d[3]
        if rpm > 5500:
            tele["rpm"] = None
            return
        tele["rpm"] = rpm
        tele["rpm_hist"].append(rpm)
    elif idv.lstrip("0") == "71C0AA0" and len(d) == 6:
        tele["cascade"] = (d[2] >> 6, d[4] >> 4)
        tele["cascade_071c_raw"] = " ".join(f"{b:02X}" for b in d)
        tele["cascade_071c_fault_candidate"] = bool(d[2] & 0xC0)
    elif idv.lstrip("0") == "979BAB0" and len(d) >= 8:
        tele["cascade_0979"] = {
            "b0": d[0],
            "b3": d[3],
            "b7": d[7],
            "gear_nibble": d[7] & 0x0F,
        }
    elif idv == "17E80420" and len(d) >= 4:
        tele["cool_raw"] = d[3]
        tele["cool_hist"].append(d[3])
    elif idv == "12E9E6A0" and len(d) >= 8:
        # b7=FL, b5=FR, b1=RL, b3=RR per D3 capture notes
        tele["heights"] = (d[7], d[5], d[1], d[3])
        tele["fl_hist"].append(d[7])
        tele["rl_hist"].append(d[1])
    elif idv == "17B80030" and len(d) >= 1:
        tele["comp"] = d[0]
    elif idv == "17ADBF70" and len(d) >= 1:
        tele["trans"] = d[0]
    elif idv == "17CCE6A0" and len(d) >= 4:
        tele["eas_mode"] = d[3]


def parse_frame(line):
    m = FRAME_RE.search(line)
    if not m:
        return None
    data_text = m.group("data").strip()
    data = [int(p, 16) for p in data_text.split()] if data_text else []
    return {
        "host_ts": time.time(),
        "device_ms": int(m.group("ms")),
        "id": m.group("id").upper(),
        "dlc": int(m.group("dlc")),
        "data": data,
        "flags": (m.group("flags") or "").strip(),
        "line": line,
    }


def dtc_hit(frame):
    """Return P0087/P2290 if this frame looks like a DTC response containing one."""
    data = frame["data"]
    if not data:
        return None
    idv = int(frame["id"], 16)
    is_obd_resp = (0x7E8 <= idv <= 0x7EF) or ((idv & 0x1FFFFF00) == 0x18DAF100)
    # Require the service byte near the start of the ISO-TP payload (index 0-2),
    # not a random payload byte deeper in an unrelated broadcast frame.
    service_idx = None
    for i in range(min(3, len(data))):
        if data[i] in DTC_SERVICES:
            service_idx = i
            break
    if service_idx is None and not is_obd_resp:
        return None
    if service_idx is None:
        return None
    svc = data[service_idx]
    if svc == 0x59 and service_idx + 1 < len(data) and data[service_idx + 1] == 0x02:
        # UDS 59 02 <availabilityMask> then 4-byte records: DTC(3) + status.
        recs = data[service_idx + 3 :]
        for i in range(0, len(recs) - 3, 4):
            status = recs[i + 3]
            if not (status & 0x01):
                continue
            for code, pair in DTC_PATTERNS.items():
                if recs[i] == pair[0] and recs[i + 1] == pair[1]:
                    return code
        return None
    payload = data[service_idx + 1 :]
    for code, pair in DTC_PATTERNS.items():
        for i in range(len(payload) - 1):
            if payload[i] == pair[0] and payload[i + 1] == pair[1]:
                return code
    return None


def parse_uds_dtc_payload(payload):
    """Parse UDS 0x59 0x02 payload into [(code, ftb, status), ...]."""
    if len(payload) < 3 or payload[0] != 0x59 or payload[1] != 0x02:
        return []
    body = payload[3:]
    out = []
    for i in range(0, len(body) - 3, 4):
        rec = body[i : i + 4]
        b1, b2, ftb, status = rec
        if status == 0:
            continue
        sysc = "PCBU"[(b1 >> 6) & 3]
        d1 = (b1 >> 4) & 3
        d2 = b1 & 0xF
        d3 = (b2 >> 4) & 0xF
        d4 = b2 & 0xF
        out.append((f"{sysc}{d1}{d2:X}{d3:X}{d4:X}", ftb, status))
    return out


def send_line(ser, line):
    ser.write((line + "\n").encode("ascii"))
    ser.flush()
    if not QUIET:
        print(f"> {line}")


class Reader(threading.Thread):
    def __init__(self, ser, lines_q, frames_q):
        super().__init__(daemon=True)
        self.ser = ser
        self.lines_q = lines_q
        self.frames_q = frames_q
        self.running = True

    def run(self):
        while self.running:
            try:
                raw = self.ser.readline()
            except Exception:
                return
            if not raw:
                continue
            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            self.lines_q.put(line)
            frame = parse_frame(line)
            if frame:
                self.frames_q.put(frame)


def drain(q):
    items = []
    while True:
        try:
            items.append(q.get_nowait())
        except queue.Empty:
            return items


def wait_for_enter(reasons_q, stop_evt):
    while not stop_evt.is_set():
        try:
            sys.stdin.readline()
        except Exception:
            return
        if not stop_evt.is_set():
            reasons_q.put("manual Enter")


def main():
    ap = argparse.ArgumentParser(
        description="Rolling passive CAN capture with automatic fault-trip triggers."
    )
    ap.add_argument("--port", default="COM23")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--speed", type=int, default=500, choices=[125, 250, 500, 1000])
    ap.add_argument("--pins", help="TX,RX pin pair, e.g. 27,26")
    ap.add_argument(
        "--seconds",
        type=float,
        default=60.0,
        help="pre-trigger history to keep (default 60)",
    )
    ap.add_argument(
        "--post",
        type=float,
        default=15.0,
        help="seconds captured after trigger (default 15)",
    )
    ap.add_argument("--out-dir", default=None)
    ap.add_argument(
        "--match",
        action="append",
        default=[],
        help="regex on raw serial line to auto-trigger (repeatable)",
    )
    ap.add_argument(
        "--cooldown",
        type=float,
        default=10.0,
        help="minimum seconds between triggers (default 10)",
    )
    ap.add_argument(
        "--learn",
        type=float,
        default=20.0,
        help="baseline seconds before new-CAN-ID trigger (default 20)",
    )
    ap.add_argument(
        "--no-dtc",
        action="store_true",
        help="disable P0087/P2290 DTC response auto-trigger",
    )
    ap.add_argument(
        "--no-new-id", action="store_true", help="disable new CAN ID auto-trigger"
    )
    ap.add_argument(
        "--poll-dtc",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help="actively poll OBD DTCs (mode 03/07) every SECONDS; switches to normal TX mode",
    )
    ap.add_argument(
        "--poll-pcm",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help="actively read PCM DTCs via UDS 19 02 FF on 0x18DA10F1 every SECONDS",
    )
    ap.add_argument(
        "--poll-live",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help="actively poll PCM OBD PID 0x23 rail pressure and 0x0C RPM every SECONDS",
    )
    ap.add_argument(
        "--poll-fuel",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help=(
            "actively poll PCM fuel DIDs via UDS 22 (PCV 1297, VCV 1298, "
            "fuel temp 168E, temp-like 4926) every SECONDS; 4926 feeds the "
            "D564 calculated setpoint estimate"
        ),
    )
    ap.add_argument(
        "--diag-only",
        action="store_true",
        help="send 'filter diag' so only diagnostic response frames are printed; keeps UDS polling responsive",
    )
    ap.add_argument(
        "--tui",
        action="store_true",
        help="rich terminal dashboard with live decoded CAN values and sparklines",
    )
    args = ap.parse_args()

    console = live = None
    if args.tui:
        try:
            from rich.console import Console, Group
            from rich.live import Live
            from rich.panel import Panel
            from rich.table import Table
        except Exception:
            sys.exit("--tui requires rich: py -m pip install rich")

    global QUIET
    QUIET = bool(args.tui)

    out_dir = (
        Path(args.out_dir)
        if args.out_dir
        else Path(__file__).resolve().parents[1] / "captures" / "rolling"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    matches = [re.compile(x, re.I) for x in args.match]

    lines_q = queue.Queue()
    frames_q = queue.Queue()
    reasons_q = queue.Queue()
    hist = deque()
    stop_evt = threading.Event()
    known_ids = set()
    start_ts = time.time()
    last_trigger = 0.0

    tele = {
        "mode": "normal TX"
        if (
            args.poll_dtc > 0
            or args.poll_pcm > 0
            or args.poll_live > 0
            or args.poll_fuel > 0
        )
        else "listen-only",
        "rows": 0,
        "rpm": None,
        "rail_kpa": None,
        "vcv_pct": None,
        "pcv_pct": None,
        "rail_des_raw": None,
        "rail_meas_raw": None,
        "pcv16_pct": None,
        "vcv16_pct": None,
        "fuel_temp_c": None,
        "temp_like": None,
        "cool_raw": None,
        "comp": None,
        "trans": None,
        "eas_mode": None,
        "heights": None,
        "rpm_hist": deque(maxlen=80),
        "cool_hist": deque(maxlen=80),
        "fl_hist": deque(maxlen=80),
        "rl_hist": deque(maxlen=80),
        "recent": deque(maxlen=7),
    }
    events = deque(maxlen=8)

    def log_event(msg):
        line = f"{dt.datetime.now().strftime('%H:%M:%S')} {msg}"
        events.append(line)
        if not args.tui:
            print(msg)

    def render_dashboard(active_state):
        status = "CAPTURE" if active_state else "ARMED"
        header = Table.grid(expand=True)
        header.add_column(justify="left")
        header.add_column(justify="right")
        header.add_row(
            "[bold cyan]LilyGO rolling CAN[/bold cyan]",
            f"{args.port} @ {args.speed} kbps | {tele['mode']} | [bold yellow]{status}[/bold yellow]",
        )
        header.add_row(
            f"history={len(hist)} frames ({args.seconds:.0f}s) | session frames={tele['rows']} | known IDs={len(known_ids)}",
            f"post={args.post:.0f}s | drop={args.seconds:.0f}s",
        )

        engine = Table(title="Engine / behaviour", show_header=True, expand=True)
        engine.add_column("Signal", style="cyan", no_wrap=True)
        engine.add_column("Value", justify="right")
        engine.add_column("Recent trend")
        rpm = tele["rpm"] if tele.get("rpm") is not None else tele.get("obd_rpm")
        engine.add_row(
            "RPM candidate 17BDFFE0" if tele.get("rpm") is not None else "RPM OBD",
            f"{rpm:.0f}" if rpm is not None else "--",
            sparkline(tele["rpm_hist"]),
        )
        state = tele.get("cascade")
        engine.add_row("071C0AA0 status (raw)", str(state) if state else "--", "")
        engine.add_row(
            "071C0AA0 bytes / 0xC0 candidate",
            f"{tele.get('cascade_071c_raw', '--')} / {tele.get('cascade_071c_fault_candidate', '--')}",
            "",
        )
        c979 = tele.get("cascade_0979")
        engine.add_row(
            "0979BAB0 b0 / b3 / b7 / gear nibble",
            (
                f"{c979['b0']:02X} / {c979['b3']:02X} / {c979['b7']:02X} / "
                f"{c979['gear_nibble']:X}"
            )
            if c979
            else "--",
            "",
        )
        rail = tele.get("rail_kpa")
        engine.add_row(
            "Rail pressure PID 0x23",
            f"{rail / 1000:.1f} bar" if rail is not None else "--",
            "",
        )
        calc_sp = calc_d564_setpoint_bar(rpm, tele.get("temp_like"))
        engine.add_row(
            "Calc rail SP (D564 base est.)",
            f"{calc_sp:.1f} bar" if calc_sp is not None else "--",
            "",
        )
        engine.add_row(
            "Temp-like DID 4926",
            str(tele.get("temp_like")) if tele.get("temp_like") is not None else "--",
            "",
        )
        vcv16 = tele.get("vcv16_pct")
        engine.add_row(
            "VCV DID 1298",
            f"{vcv16:.1f}%" if vcv16 is not None else "--",
            "",
        )
        pcv16 = tele.get("pcv16_pct")
        engine.add_row(
            "PCV DID 1297",
            f"{pcv16:.1f}%" if pcv16 is not None else "--",
            "",
        )
        ftemp = tele.get("fuel_temp_c")
        engine.add_row(
            "Fuel temp DID 168E",
            f"{ftemp:.1f} C" if ftemp is not None else "--",
            "",
        )
        cool = tele["cool_raw"]
        engine.add_row(
            "Coolant raw 0x17E80420 b3",
            str(cool) if cool is not None else "--",
            sparkline(tele["cool_hist"]),
        )
        comp = tele["comp"]
        engine.add_row(
            "Compressor 0x17B80030", f"0x{comp:02X}" if comp is not None else "--", ""
        )
        trans = tele["trans"]
        engine.add_row(
            "Trans 0x17ADBF70 b0", f"0x{trans:02X}" if trans is not None else "--", ""
        )
        eas_mode = tele["eas_mode"]
        engine.add_row(
            "EAS mode 0x17CCE6A0 b3",
            f"0x{eas_mode:02X}" if eas_mode is not None else "--",
            "",
        )

        eas_tbl = Table(
            title="EAS corner heights (raw counts)", show_header=True, expand=True
        )
        eas_tbl.add_column("Corner", style="cyan")
        eas_tbl.add_column("Raw", justify="right")
        eas_tbl.add_column("Recent trend")
        heights = tele["heights"]
        for idx, lbl in enumerate(("FL", "FR", "RL", "RR")):
            val = str(heights[idx]) if heights else "--"
            if idx == 0:
                trend = sparkline(tele["fl_hist"])
            elif idx == 2:
                trend = sparkline(tele["rl_hist"])
            else:
                trend = ""
            eas_tbl.add_row(lbl, val, trend)

        recent_tbl = Table(title="Recent frames", show_header=True, expand=True)
        recent_tbl.add_column("Time")
        recent_tbl.add_column("ID")
        recent_tbl.add_column("Data")
        for fr in list(tele["recent"])[-5:]:
            recent_tbl.add_row(
                dt.datetime.fromtimestamp(fr["host_ts"]).strftime("%H:%M:%S.%f")[:-3],
                "0x" + fr["id"],
                " ".join(f"{b:02X}" for b in fr["data"]),
            )

        ev = Panel(
            "\n".join(events) if events else "(armed; no triggers yet)",
            title="Events / triggers",
        )
        return Group(
            Panel(header, title="LilyGO rolling CAN capture", border_style="cyan"),
            engine,
            eas_tbl,
            recent_tbl,
            ev,
        )

    if not args.tui:
        print(f"Opening {args.port} @ {args.baud}")
    with serial.Serial(args.port, args.baud, timeout=0.2) as ser:
        reader = Reader(ser, lines_q, frames_q)
        reader.start()
        time.sleep(1.0)
        if not args.tui:
            for line in drain(lines_q)[-8:]:
                print(line)

        send_line(ser, f"speed {args.speed}")
        time.sleep(0.4)
        send_line(ser, "filter diag" if args.diag_only else "filter all")
        time.sleep(0.25)
        send_line(
            ser,
            "mode normal"
            if (
                args.poll_dtc > 0
                or args.poll_pcm > 0
                or args.poll_live > 0
                or args.poll_fuel > 0
            )
            else "mode listen",
        )
        time.sleep(0.4)
        send_line(ser, "status")
        time.sleep(0.3)
        if args.pins:
            tx, rx = args.pins.split(",", 1)
            send_line(ser, f"pins {tx.strip()} {rx.strip()}")
            time.sleep(0.4)
        for line in drain(lines_q):
            if not args.tui:
                print(line)

        if not args.tui:
            threading.Thread(
                target=wait_for_enter, args=(reasons_q, stop_evt), daemon=True
            ).start()
            print(
                f"Rolling {args.seconds:.0f}s history. Auto-trigger on DTC P0087/P2290 + new CAN IDs after {args.learn:.0f}s."
            )
            if args.poll_dtc > 0:
                print(
                    f"Active OBD DTC poll every {args.poll_dtc:.1f}s (29-bit functional ID)."
                )
            if matches:
                print("Auto-trigger patterns:", " | ".join(args.match))

        live = None
        if args.tui:
            console = Console()
            live = Live(
                render_dashboard(None),
                console=console,
                refresh_per_second=4,
                screen=True,
            )
            live.start()

        active = None
        file_counter = 0
        poll_index = 0
        next_poll = time.time()
        next_pcm_poll = time.time()
        pcm_payload = []
        pcm_total = None
        next_live_poll = time.time()
        live_poll_index = 0
        next_fuel_poll = time.time()
        fuel_poll_index = 0

        def save_active(state):
            nonlocal file_counter
            file_counter += 1
            stamp = dt.datetime.fromtimestamp(state["trigger_ts"]).strftime(
                "%Y%m%d-%H%M%S"
            )
            path = out_dir / f"rolling_{stamp}_{file_counter}.csv"
            rows = state["pre"] + state["post"]
            rows.sort(key=lambda r: r["host_ts"])
            with path.open("w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(
                    [
                        "trigger_time",
                        "trigger_reason",
                        "segment",
                        "host_time",
                        "device_ms",
                        "id",
                        "dlc",
                        "data",
                        "flags",
                        "raw",
                    ]
                )
                trig_iso = dt.datetime.fromtimestamp(state["trigger_ts"]).isoformat(
                    timespec="milliseconds"
                )
                for r in rows:
                    seg = "pre" if r["host_ts"] < state["trigger_ts"] else "post"
                    w.writerow(
                        [
                            trig_iso,
                            state["reason"],
                            seg,
                            dt.datetime.fromtimestamp(r["host_ts"]).isoformat(
                                timespec="milliseconds"
                            ),
                            r["device_ms"],
                            r["id"],
                            r["dlc"],
                            " ".join(f"{b:02X}" for b in r["data"]),
                            r["flags"],
                            r["line"],
                        ]
                    )
            log_event(
                f"[SAVED] {path.name} reason={state['reason']} frames={len(rows)} (pre={len(state['pre'])}, post={len(state['post'])})"
            )

        last_render = 0.0
        try:
            while True:
                now = time.time()

                if args.tui:
                    try:
                        import msvcrt

                        while msvcrt.kbhit():
                            ch = msvcrt.getwch()
                            if ch in ("\r", "\n", " "):
                                reasons_q.put("manual Enter")
                            elif ch.lower() == "q":
                                raise KeyboardInterrupt
                    except ImportError:
                        pass

                # active OBD DTC polling (mode 03 / 07 alternating) if requested
                if args.poll_dtc > 0 and now >= next_poll:
                    service = "03" if poll_index % 2 == 0 else "07"
                    send_line(ser, f"tx 18DB33F1 01 {service} 00 00 00 00 00 00")
                    poll_index += 1
                    next_poll = now + args.poll_dtc

                # active PCM UDS DTC poll on 0x18DA10F1 (P0087 known PCM address)
                if args.poll_pcm > 0 and now >= next_pcm_poll:
                    ser.write(b"tx 18DA10F1 03 19 02 FF 00 00 00 00\n")
                    ser.flush()
                    next_pcm_poll = now + args.poll_pcm
                    pcm_payload = []
                    pcm_total = None

                # active PCM OBD live poll: PID 0x23 rail pressure, PID 0x0C RPM
                if args.poll_live > 0 and now >= next_live_poll:
                    pid = "23" if live_poll_index % 2 == 0 else "0C"
                    ser.write(f"tx 18DA10F1 02 01 {pid} 00 00 00 00 00\n".encode())
                    ser.flush()
                    live_poll_index += 1
                    next_live_poll = now + args.poll_live

                # active PCM fuel DID poll via UDS 0x22 (one DID per tick)
                if args.poll_fuel > 0 and now >= next_fuel_poll:
                    did = FUEL_DIDS[fuel_poll_index % len(FUEL_DIDS)]
                    ser.write(
                        f"tx 18DA10F1 03 22 {did[:2]} {did[2:]} 00 00 00 00\n".encode()
                    )
                    ser.flush()
                    fuel_poll_index += 1
                    next_fuel_poll = now + args.poll_fuel

                # raw-line matches (regex) and direct code text
                for line in drain(lines_q):
                    low = line.lower()
                    for code in DTC_PATTERNS:
                        if code.lower() in low:
                            reasons_q.put(f"text {code}")
                    for rx in matches:
                        if rx.search(line):
                            reasons_q.put(f"match {rx.pattern}")

                # frame processing
                for f in drain(frames_q):
                    hist.append(f)
                    previous_state = tele.get("cascade")
                    update_telemetry(f, tele)
                    if previous_state == (0, 3) and tele.get("cascade") == (3, 0):
                        reasons_q.put("071C0AA0 state transition (candidate cascade)")
                    if active is not None and f["host_ts"] >= active["trigger_ts"]:
                        active["post"].append(f)
                    # new CAN ID detector
                    if f["id"] not in known_ids:
                        known_ids.add(f["id"])
                        if not args.no_new_id and (now - start_ts) >= args.learn:
                            reasons_q.put(f"new CAN ID 0x{f['id']}")
                    # passive DTC response detector
                    if not args.no_dtc:
                        code = dtc_hit(f)
                        if code:
                            reasons_q.put(f"DTC {code} frame 0x{f['id']}")
                    # active PCM OBD live response single frame (0x41 service)
                    if args.poll_live > 0 and f["id"] == "18DAF110" and f["data"]:
                        d = f["data"]
                        if (d[0] & 0xF0) == 0x00 and len(d) >= 5 and d[1] == 0x41:
                            if d[2] == 0x23:
                                tele["rail_kpa"] = ((d[3] << 8) | d[4]) * 10
                            elif d[2] == 0x0C:
                                tele["obd_rpm"] = ((d[3] << 8) | d[4]) / 4.0
                    # active PCM UDS 0x22 fuel DID responses (single frame, 0x62 ...)
                    if args.poll_fuel > 0 and f["id"] == "18DAF110" and f["data"]:
                        d = f["data"]
                        if (d[0] & 0xF0) == 0x00 and len(d) >= 4 and d[1] == 0x62:
                            did = f"{d[2]:02X}{d[3]:02X}"
                            n = d[0] & 0x0F
                            body = d[4 : 1 + n]
                            if did == "1297" and len(body) >= 2:
                                tele["pcv16_pct"] = (
                                    ((body[0] << 8) | body[1]) * 100.0 / 65535.0
                                )
                            elif did == "1298" and len(body) >= 2:
                                tele["vcv16_pct"] = (
                                    ((body[0] << 8) | body[1]) * 100.0 / 65535.0
                                )
                            elif did == "168E" and body:
                                tele["fuel_temp_c"] = body[0] * 1.111111 - 144.0
                            elif did == "4926" and body:
                                tele["temp_like"] = body[0]
                    # active PCM UDS multi-frame DTC response (0x18DAF110)
                    if args.poll_pcm > 0 and f["id"] == "18DAF110" and f["data"]:
                        d = f["data"]
                        pci = d[0] & 0xF0
                        if pci == 0x00:
                            n = d[0] & 0x0F
                            pcm_payload = d[1 : 1 + n]
                            pcm_total = len(pcm_payload)
                        elif pci == 0x10:
                            pcm_total = ((d[0] & 0x0F) << 8) | d[1]
                            pcm_payload = d[2:8]
                            ser.write(b"tx 18DA10F1 30 00 00 00 00 00 00 00\n")
                            ser.flush()
                        elif pci == 0x20 and pcm_total is not None:
                            pcm_payload.extend(d[1:])
                        if pcm_total is not None and len(pcm_payload) >= pcm_total:
                            payload = pcm_payload[:pcm_total]
                            for code, ftb, status in parse_uds_dtc_payload(payload):
                                if code in ("P0087", "P2290") and (status & 0x01):
                                    reasons_q.put(
                                        f"PCM DTC {code} ACTIVE status 0x{status:02X}"
                                    )
                            pcm_total = None
                            pcm_payload = []

                cutoff = now - args.seconds
                while hist and hist[0]["host_ts"] < cutoff:
                    hist.popleft()

                # start exactly one capture segment if idle and cooldown allows
                reasons = drain(reasons_q)
                if reasons and active is None and now - last_trigger >= args.cooldown:
                    reason = reasons[0]
                    last_trigger = now
                    active = {
                        "trigger_ts": now,
                        "reason": reason,
                        "pre": list(hist),
                        "post": [],
                        "post_until": now + args.post,
                    }
                    log_event(f"[CAPTURE] {reason} pre={len(active['pre'])}")

                if active is not None and now >= active["post_until"]:
                    save_active(active)
                    active = None

                if args.tui and now - last_render >= 0.15:
                    live.update(render_dashboard(active))
                    last_render = now

                time.sleep(0.02)
        except KeyboardInterrupt:
            stop_evt.set()
            if not args.tui:
                print("\nStopped.")
        finally:
            reader.running = False
            if live is not None:
                live.stop()


if __name__ == "__main__":
    main()
