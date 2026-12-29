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
FUEL_DIDS = ["1297", "1298", "168E", "4926", "F405"]

# RLM (EAS) read DIDs polled via 29-bit UDS 0x22 on request 0x18DA2BF1 / resp 0x18DAF12B
EAS_DIDS = ["3B03", "3B04", "3B05", "3B06", "3B35", "3B36", "3B37", "3B38", "3B07", "D11C", "3B51"]
LIVE_PIDS = ["23", "0C", "05", "5C", "0B", "0F", "10", "11", "42", "0D"]
TCM_DIDS = ["1FE8", "1FE9", "1E1F", "1E12"]
TAB_NAMES = ["Monitor", "EAS", "Lift"]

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


def render_monitor_tab(tele, ui, args, hist_len, known_ids_n, events, active_state):
    """Tab 1 - grouped live engine / fuel / air / transmission / EAS / DTC view."""
    from rich.console import Group
    from rich.panel import Panel
    from rich.table import Table

    status = "CAPTURE" if active_state else "ARMED"
    header = Table.grid(expand=True)
    header.add_column(justify="left")
    header.add_column(justify="right")
    header.add_row(
        "[bold cyan]LilyGO rolling CAN[/bold cyan]",
        f"{args.port} @ {args.speed} kbps | {tele.get('mode', '')} | [bold yellow]{status}[/bold yellow]",
    )
    header.add_row(
        f"history={hist_len} frames ({args.seconds:.0f}s) | session frames={tele.get('rows', 0)} | known IDs={known_ids_n}",
        f"post={args.post:.0f}s | drop={args.seconds:.0f}s | keys 1-3 tabs, d=codes, c=clear",
    )

    def mk(title, rows):
        tb = Table(title=title, show_header=True, expand=True)
        tb.add_column("Signal", style="cyan", no_wrap=True)
        tb.add_column("Value", justify="right")
        tb.add_column("Trend")
        for r in rows:
            tb.add_row(*r)
        return tb

    def fv(v, fmt=".1f", suf=""):
        if isinstance(v, (int, float)):
            return format(v, fmt) + suf
        return "--"

    rpm = tele.get("rpm") if tele.get("rpm") is not None else tele.get("obd_rpm")

    engine_t = mk(
        "Engine",
        [
            ("RPM", f"{rpm:.0f}" if rpm is not None else "--", sparkline(tele.get("rpm_hist", []))),
            ("Coolant PID 05 / DID F405", fv(tele.get("coolant_c"), ".0f", " C"), ""),
            ("Oil temp PID 5C", fv(tele.get("oil_c"), ".0f", " C"), ""),
            ("Battery PID 42", fv(tele.get("volts"), ".2f", " V"), ""),
            ("Throttle PID 11", fv(tele.get("tps_pct"), ".1f", " %"), ""),
            ("Veh speed PID 0D", fv(tele.get("speed_kph"), ".0f", " km/h"), ""),
        ],
    )

    rail = tele.get("rail_kpa")
    calc_sp = calc_d564_setpoint_bar(rpm, tele.get("temp_like"))
    fuel_t = mk(
        "Fuel",
        [
            ("Rail pressure PID 23", f"{rail / 100:.1f} bar" if rail is not None else "--", ""),
            ("Calc rail SP D564 base", f"{calc_sp:.1f} bar" if calc_sp is not None else "--", ""),
            ("Fuel temp DID 168E", fv(tele.get("fuel_temp_c"), ".1f", " C"), ""),
            ("PCV duty DID 1297", fv(tele.get("pcv16_pct"), ".1f", " %"), ""),
            ("VCV duty DID 1298", fv(tele.get("vcv16_pct"), ".1f", " %"), ""),
            ("Temp-like DID 4926", str(tele.get("temp_like")) if tele.get("temp_like") is not None else "--", ""),
        ],
    )

    air_t = mk(
        "Air intake",
        [
            ("MAP PID 0B", fv(tele.get("map_kpa"), ".0f", " kPa"), ""),
            ("Intake air temp PID 0F", fv(tele.get("iat_c"), ".0f", " C"), ""),
            ("MAF PID 10", fv(tele.get("maf"), ".1f", " g/s"), ""),
        ],
    )

    tcm = tele.get("tcm", {}) or {}

    def tcm_byte(did):
        b = tcm.get(did)
        return b[0] if b else None

    gear_eng = tcm_byte("1E1F")
    gear_cmd = tcm_byte("1E12")
    toil = tcm_byte("1FE8")
    tcm_temp = tcm_byte("1FE9")
    trans_t = mk(
        "Transmission (TCM)",
        [
            ("Gear engaged 1E1F", f"0x{gear_eng:02X}" if gear_eng is not None else "--", ""),
            ("Gear commanded 1E12", f"0x{gear_cmd:02X}" if gear_cmd is not None else "--", ""),
            ("Trans oil temp 1FE8", f"{toil} (cand {toil - 40} C)" if toil is not None else "--", ""),
            ("TCM module temp 1FE9", f"{tcm_temp} (cand {tcm_temp - 40} C)" if tcm_temp is not None else "--", ""),
        ],
    )

    c979 = tele.get("cascade_0979")
    beh_t = mk(
        "Engine behaviour / cascade",
        [
            ("071C0AA0 status", str(tele.get("cascade")) if tele.get("cascade") else "--", ""),
            ("071C0AA0 bytes", tele.get("cascade_071c_raw", "--"), ""),
            ("0979BAB0 b0/b3/b7/gear", (f"{c979['b0']:02X}/{c979['b3']:02X}/{c979['b7']:02X}/{c979['gear_nibble']:X}" if c979 else "--"), ""),
            ("Coolant raw CAN b3", str(tele.get("cool_raw")) if tele.get("cool_raw") is not None else "--", sparkline(tele.get("cool_hist", []))),
            ("Compressor 17B80030", f"0x{tele['comp']:02X}" if tele.get("comp") is not None else "--", ""),
            ("EAS mode 17CCE6A0 b3", f"0x{tele['eas_mode']:02X}" if tele.get("eas_mode") is not None else "--", ""),
        ],
    )

    eas_tbl = Table(title="Suspension heights (CAN 12E9E6A0 raw)", show_header=True, expand=True)
    eas_tbl.add_column("Corner", style="cyan")
    eas_tbl.add_column("Raw", justify="right")
    eas_tbl.add_column("Trend")
    heights = tele.get("heights")
    for idx, lbl in enumerate(("FL", "FR", "RL", "RR")):
        val = str(heights[idx]) if heights else "--"
        trend = sparkline(tele.get("fl_hist", [])) if idx == 0 else (sparkline(tele.get("rl_hist", [])) if idx == 2 else "")
        eas_tbl.add_row(lbl, val, trend)

    pcm_codes = tele.get("dtc_pcm")
    tcm_codes = tele.get("dtc_tcm")
    dtc_lines = [
        "PCM: " + (", ".join(pcm_codes) if pcm_codes else "(not read - press d)"),
        "TCM: " + (", ".join(tcm_codes) if tcm_codes else "(not read - press d)"),
    ]
    dtc_panel = Panel(
        "\n".join(dtc_lines),
        title="Stored codes (d = read, c = clear: press twice)",
        border_style="red",
    )

    recent_tbl = Table(title="Recent frames", show_header=True, expand=True)
    recent_tbl.add_column("Time")
    recent_tbl.add_column("ID")
    recent_tbl.add_column("Data")
    for fr in list(tele.get("recent", []))[-5:]:
        recent_tbl.add_row(
            dt.datetime.fromtimestamp(fr["host_ts"]).strftime("%H:%M:%S.%f")[:-3],
            "0x" + fr["id"],
            " ".join(f"{b:02X}" for b in fr["data"]),
        )

    ev = Panel(
        "\n".join(events) if events else "(armed; no triggers yet)",
        title="Events / triggers",
        border_style="dim",
    )

    left = Group(engine_t, fuel_t, air_t)
    right = Group(trans_t, beh_t, eas_tbl)
    grid = Table.grid(expand=True)
    grid.add_column(ratio=1)
    grid.add_column(ratio=1)
    grid.add_row(left, right)
    return Group(
        tab_bar(ui),
        Panel(header, title="LilyGO rolling CAN capture", border_style="cyan"),
        grid,
        dtc_panel,
        recent_tbl,
        ev,
    )


def tab_bar(ui):
    from rich.panel import Panel
    cells = []
    for i, n in enumerate(TAB_NAMES):
        label = f" {i + 1} {n} "
        cells.append(f"[reverse]{label}[/reverse]" if i == ui.get("tab", 0) else label)
    return Panel("".join(cells), border_style="dim", padding=(0, 1))


def _eas_u16(tele, did):
    b = tele.get("eas", {}).get(did)
    if not b or len(b) < 2:
        return None
    return int.from_bytes(bytes(b[:2]), "big")


def _eas_u8(tele, did):
    b = tele.get("eas", {}).get(did)
    return b[0] if b else None


def render_eas_tab(tele, ui):
    from rich.console import Group
    from rich.panel import Panel
    from rich.table import Table

    heights = tele.get("heights") or (None, None, None, None)
    t = Table(
        title="EAS corner heights / calibration offsets (RLM UDS 0x22, read-only)",
        show_header=True,
        expand=True,
    )
    t.add_column("Corner", style="cyan")
    t.add_column("Height mm", justify="right")
    t.add_column("DID raw", justify="right")
    t.add_column("CAN raw", justify="right")
    t.add_column("Offset mm", justify="right")
    t.add_column("Offset raw", justify="right")
    rows = (
        ("FL", "3B03", "3B35"),
        ("FR", "3B04", "3B36"),
        ("RL", "3B05", "3B37"),
        ("RR", "3B06", "3B38"),
    )
    for i, (lbl, hd, od) in enumerate(rows):
        hr = _eas_u16(tele, hd)
        orr = _eas_u16(tele, od)
        can = heights[i] if i < len(heights) else None
        t.add_row(
            lbl,
            f"{hr - 200}" if hr is not None else "--",
            f"0x{hr:04X}" if hr is not None else "--",
            str(can) if can is not None else "--",
            f"{orr - 200:+d}" if orr is not None else "--",
            f"0x{orr:04X}" if orr is not None else "--",
        )
    pr = _eas_u16(tele, "3B07")
    tc = _eas_u8(tele, "D11C")
    md = _eas_u8(tele, "3B51")
    g = Table.grid(expand=True)
    g.add_column()
    g.add_column(justify="right")
    g.add_row("Pressure DID 3B07", f"{pr} kPa" if pr is not None else "--")
    g.add_row("Compressor temp DID D11C", f"{tc - 40} C" if tc is not None else "--")
    g.add_row("ECU operational mode DID 3B51", f"0x{md:02X}" if md is not None else "--")
    g.add_row(
        "EAS mode CAN 17CCE6A0 b3",
        f"0x{tele['eas_mode']:02X}" if tele.get("eas_mode") is not None else "--",
    )
    g.add_row("EAS security", "level 1 not attempted (see EAS plan doc)")
    return Group(tab_bar(ui), t, Panel(g, border_style="cyan"))


def render_lift_tab(tele, ui):
    from rich.console import Group
    from rich.panel import Panel
    from rich.table import Table

    presets = (
        ("Sky Rocket", 75),
        ("Off Road", 55),
        ("One Inch Lift", 25),
        ("Aesthetic Lift", 15),
        ("Disengaged", 0),
        ("Highway Drop", -15),
        ("One Inch Drop", -25),
        ("Super Drop", -35),
    )
    lift = ui.get("lift_mm", 0)
    pt = Table(title="xLifter-style lift presets (preview only)", show_header=True, expand=True)
    pt.add_column("Preset")
    pt.add_column("Delta mm", justify="right")
    pt.add_column("")
    for name, mm in presets:
        pt.add_row(
            name,
            f"{mm:+d}",
            "[reverse] selected [/reverse]" if mm == lift else "",
        )
    g = Table.grid(expand=True)
    g.add_column()
    g.add_column(justify="right")
    g.add_row("Preview lift", f"{lift:+d} mm")
    for lbl, od in (("FL", "3B35"), ("FR", "3B36"), ("RL", "3B37"), ("RR", "3B38")):
        orr = _eas_u16(tele, od)
        if orr is not None:
            base = orr - 200
            g.add_row(f"{lbl} offset base -> target", f"{base:+d} -> {base + lift:+d} mm")
        else:
            g.add_row(f"{lbl} offset base -> target", "--")
    g.add_row("Write path", "DISABLED (read-only build)")
    return Group(tab_bar(ui), pt, Panel(g, title="Lift target preview", border_style="cyan"))


def render_service_tab(tele, ui):
    from rich.console import Group
    from rich.panel import Panel
    from rich.text import Text

    lines = [
        "SDD suspension calibration reference (static evidence: SA_SuspCalib_05/06, SA_AirCalibration_01/03):",
        "  3B03-3B06 corner heights: raw - 200 = mm (FL, FR, RL, RR)",
        "  3B35-3B38 corner offsets: raw - 200 = mm; write 2-byte BE = mm + 200 via 0x2E",
        "  SA_SuspCalib_05: corrected = offset + measured - ecu_height (3 mm tolerance), then 3B5A state",
        "  SA_SuspCalib_06: floats 0x383E-41 -> routine 0x301D (poll 31 03 30 1D, expect 0x20) -> read 0x3824/2E/30/2F",
        "  Air 01: valve IOControls 3B29 FL / 3B2A FR / 3B2B RL / 3B2C RR / 3B2D reservoir / 3B2E exhaust / 3B2F-3B30 crosslink (2F DID 03 pos)",
        "  Air 03: compressor cycle 0x3B42 03 01 ... start / 03 00 ... stop; D11C >= 150 C blocks",
        "  Arc: IOControl F40C 03 1F 40, write 3B5A=01, IOControl 3B56 03 01 normal / 03 02 high",
        "  RLM security: SDD Security.exml L319_RLM: DC0031 (77 87 A5 86 A3 prog), DC0032 (78 77 68 6B 53 diag)",
        "  RLM diagnostic address 0x18DA2BF1 / response 0x18DAF12B (500 kbps, 29-bit)",
        "",
        "This build is read-only for EAS; use --poll-eas to poll the read-only RLM DIDs.",
    ]
    return Group(tab_bar(ui), Panel(Text("\n".join(lines)), title="Service / calibration reference", border_style="cyan"))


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
        "--poll-eas",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help=(
            "actively poll RLM EAS read DIDs (3B03-3B06 heights, 3B35-3B38 offsets, "
            "3B07 pressure, D11C compressor temp, 3B51 mode) on 0x18DA2BF1 every SECONDS"
        ),
    )
    ap.add_argument(
        "--poll-tcm",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help=(
            "actively poll TCM read DIDs (1FE8 trans oil temp, 1FE9 TCM temp, "
            "1E1F gear engaged, 1E12 gear commanded) on 0x18DA18F1 every SECONDS"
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
            or args.poll_eas > 0
            or args.poll_tcm > 0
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
        "eas": {},
        "tcm": {},
        "coolant_c": None,
        "oil_c": None,
        "volts": None,
        "tps_pct": None,
        "speed_kph": None,
        "map_kpa": None,
        "iat_c": None,
        "maf": None,
        "dtc_pcm": None,
        "dtc_tcm": None,
        "rpm_hist": deque(maxlen=80),
        "cool_hist": deque(maxlen=80),
        "fl_hist": deque(maxlen=80),
        "rl_hist": deque(maxlen=80),
        "recent": deque(maxlen=7),
    }
    events = deque(maxlen=8)
    ui = {"tab": 0, "lift_mm": 0}

    def log_event(msg):
        line = f"{dt.datetime.now().strftime('%H:%M:%S')} {msg}"
        events.append(line)
        if not args.tui:
            print(msg)

    def render_dashboard(active_state):
        return render_monitor_tab(
            tele, ui, args, len(hist), len(known_ids), events, active_state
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
                or args.poll_eas > 0
                or args.poll_tcm > 0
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
        next_eas_poll = time.time()
        eas_poll_index = 0
        next_tcm_poll = time.time()
        tcm_poll_index = 0
        tcm_payload = []
        tcm_total = None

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
                            elif ch in "123":
                                ui["tab"] = int(ch) - 1
                            elif ch == "\t":
                                ui["tab"] = (ui["tab"] + 1) % len(TAB_NAMES)
                            elif ch == "\xe0":
                                ch2 = msvcrt.getwch()
                                if ui["tab"] == 2:
                                    if ch2 == "H":
                                        ui["lift_mm"] = min(75, ui["lift_mm"] + 5)
                                    elif ch2 == "P":
                                        ui["lift_mm"] = max(-40, ui["lift_mm"] - 5)
                            elif ch == "0" and ui["tab"] == 2:
                                ui["lift_mm"] = 0
                            elif ch.lower() == "d":
                                ui["want_dtc_read"] = True
                            elif ch.lower() == "c":
                                nowc = time.time()
                                if nowc <= ui.get("clear_arm_until", 0):
                                    ui["want_dtc_clear"] = True
                                    ui["clear_arm_until"] = 0
                                else:
                                    ui["clear_arm_until"] = nowc + 3.0
                                    log_event("CLEAR armed: press c again within 3 s")
                    except ImportError:
                        pass

                if args.tui and ui.pop("want_dtc_read", False):
                    ser.write(b"tx 18DA10F1 03 19 02 FF 00 00 00 00\n")
                    ser.flush()
                    pcm_payload = []
                    pcm_total = None
                    ser.write(b"tx 18DA18F1 03 19 02 FF 00 00 00 00\n")
                    ser.flush()
                    tcm_payload = []
                    tcm_total = None
                    ui["dtc_read_pending"] = True
                    ui["dtc_pending_until"] = time.time() + 2.0
                    log_event("DTC read sent (PCM 0x10 + TCM 0x18)")

                if args.tui and ui.pop("want_dtc_clear", False):
                    ser.write(b"tx 18DA10F1 03 14 FF FF 00 00 00 00\n")
                    ser.flush()
                    ser.write(b"tx 18DA18F1 03 14 FF FF 00 00 00 00\n")
                    ser.flush()
                    tele["dtc_pcm"] = None
                    tele["dtc_tcm"] = None
                    log_event("DTC clear sent (PCM + TCM)")

                if args.tui and ui.get("dtc_read_pending") and now > ui.get("dtc_pending_until", 0):
                    ui["dtc_read_pending"] = False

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
                    pid = LIVE_PIDS[live_poll_index % len(LIVE_PIDS)]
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

                # active RLM (EAS) read-only DID poll via UDS 0x22
                if args.poll_eas > 0 and now >= next_eas_poll:
                    did = EAS_DIDS[eas_poll_index % len(EAS_DIDS)]
                    ser.write(
                        f"tx 18DA2BF1 03 22 {did[:2]} {did[2:]} 00 00 00 00\n".encode()
                    )
                    ser.flush()
                    eas_poll_index += 1
                    next_eas_poll = now + args.poll_eas

                # active TCM read-only DID poll via UDS 0x22
                if args.poll_tcm > 0 and now >= next_tcm_poll:
                    did = TCM_DIDS[tcm_poll_index % len(TCM_DIDS)]
                    ser.write(
                        f"tx 18DA18F1 03 22 {did[:2]} {did[2:]} 00 00 00 00\n".encode()
                    )
                    ser.flush()
                    tcm_poll_index += 1
                    next_tcm_poll = now + args.poll_tcm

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
                        if (d[0] & 0xF0) == 0x00 and len(d) >= 4 and d[1] == 0x41:
                            pid = d[2]
                            plen = (d[0] & 0x0F) - 2
                            data = d[3 : 3 + plen]
                            if pid == 0x23 and len(data) >= 2:
                                tele["rail_kpa"] = ((data[0] << 8) | data[1]) * 10
                            elif pid == 0x0C and len(data) >= 2:
                                tele["obd_rpm"] = ((data[0] << 8) | data[1]) / 4.0
                            elif pid == 0x05 and len(data) >= 1:
                                tele["coolant_c"] = data[0] - 40
                            elif pid == 0x5C and len(data) >= 1:
                                tele["oil_c"] = data[0] - 40
                            elif pid == 0x0B and len(data) >= 1:
                                tele["map_kpa"] = data[0]
                            elif pid == 0x0F and len(data) >= 1:
                                tele["iat_c"] = data[0] - 40
                            elif pid == 0x10 and len(data) >= 2:
                                tele["maf"] = ((data[0] << 8) | data[1]) / 100.0
                            elif pid == 0x11 and len(data) >= 1:
                                tele["tps_pct"] = data[0] * 100.0 / 255.0
                            elif pid == 0x42 and len(data) >= 2:
                                tele["volts"] = ((data[0] << 8) | data[1]) / 1000.0
                            elif pid == 0x0D and len(data) >= 1:
                                tele["speed_kph"] = data[0]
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
                            elif did == "F405" and body:
                                tele["coolant_c"] = body[0] - 40
                    # active RLM UDS 0x22 EAS DID responses (single frame, 0x62 ...)
                    if args.poll_eas > 0 and f["id"] == "18DAF12B" and f["data"]:
                        d = f["data"]
                        if (d[0] & 0xF0) == 0x00 and len(d) >= 4 and d[1] == 0x62:
                            did = f"{d[2]:02X}{d[3]:02X}"
                            n = d[0] & 0x0F
                            body = d[4 : 1 + n]
                            if body:
                                tele["eas"][did] = bytes(body)
                    # active TCM UDS 0x22 responses (single frame, 0x62 ...)
                    if args.poll_tcm > 0 and f["id"] == "18DAF118" and f["data"]:
                        d = f["data"]
                        if (d[0] & 0xF0) == 0x00 and len(d) >= 4 and d[1] == 0x62:
                            did = f"{d[2]:02X}{d[3]:02X}"
                            n = d[0] & 0x0F
                            body = d[4 : 1 + n]
                            if body:
                                tele.setdefault("tcm", {})[did] = bytes(body)
                    # active PCM UDS multi-frame DTC response (0x18DAF110)
                    if (args.poll_pcm > 0 or ui.get("dtc_read_pending")) and f["id"] == "18DAF110" and f["data"]:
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
                            parsed = parse_uds_dtc_payload(payload)
                            for code, ftb, status in parsed:
                                if code in ("P0087", "P2290") and (status & 0x01):
                                    reasons_q.put(
                                        f"PCM DTC {code} ACTIVE status 0x{status:02X}"
                                    )
                            if ui.get("dtc_read_pending"):
                                tele["dtc_pcm"] = (
                                    [f"{c}-{f:02X} st{s:02X}" for c, f, s in parsed]
                                    if parsed
                                    else ["(none)"]
                                )
                            pcm_total = None
                            pcm_payload = []

                    # TCM UDS multi-frame DTC response (0x18DAF118)
                    if ui.get("dtc_read_pending") and f["id"] == "18DAF118" and f["data"]:
                        d = f["data"]
                        pci = d[0] & 0xF0
                        if pci == 0x00:
                            n = d[0] & 0x0F
                            tcm_payload = d[1 : 1 + n]
                            tcm_total = len(tcm_payload)
                        elif pci == 0x10:
                            tcm_total = ((d[0] & 0x0F) << 8) | d[1]
                            tcm_payload = d[2:8]
                            ser.write(b"tx 18DA18F1 30 00 00 00 00 00 00 00\n")
                            ser.flush()
                        elif pci == 0x20 and tcm_total is not None:
                            tcm_payload.extend(d[1:])
                        if tcm_total is not None and len(tcm_payload) >= tcm_total:
                            payload = tcm_payload[:tcm_total]
                            parsed = parse_uds_dtc_payload(payload)
                            tele["dtc_tcm"] = (
                                [f"{c}-{f:02X} st{s:02X}" for c, f, s in parsed]
                                if parsed
                                else ["(none)"]
                            )
                            tcm_total = None
                            tcm_payload = []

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
                    if ui["tab"] == 0:
                        frame = render_dashboard(active)
                    elif ui["tab"] == 1:
                        frame = render_eas_tab(tele, ui)
                    else:
                        frame = render_lift_tab(tele, ui)
                    live.update(frame)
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
