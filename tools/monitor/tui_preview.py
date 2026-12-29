#!/usr/bin/env python3
"""Offline preview / screenshot renderer for the D3 monitor TUI tabs.

Uses mock telemetry (no serial port, no CAN) and renders a tab with the same
rich renderers used by rolling_capture.py, exporting SVG/HTML for screenshots.

Usage:
  python tui_preview.py --tab monitor --out ../../docs/img/tui-monitor-tab.svg --svg
  python tui_preview.py --tab eas --out tui_eas.svg --svg
  python tui_preview.py --tab lift --out tui_lift.svg --svg
"""

import argparse
import sys
import time
from collections import deque
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import rolling_capture as RC  # noqa: E402
from rich.console import Console  # noqa: E402


def mock_tele():
    def u16(v):
        return int(v).to_bytes(2, "big")

    now = time.time()
    eas = {
        "3B03": u16(204),  # FL height +4 mm
        "3B04": u16(190),  # FR -10 mm
        "3B05": u16(202),  # RL +2 mm
        "3B06": u16(202),  # RR +2 mm
        "3B35": u16(198),  # FL offset -2 mm
        "3B36": u16(199),  # FR offset -1 mm
        "3B37": u16(200),  # RL offset 0
        "3B38": u16(203),  # RR offset +3 mm
        "3B07": u16(620),  # pressure 620 kPa
        "D11C": bytes([92]),  # compressor temp 52 C
        "3B51": bytes([0x01]),  # ECU mode
    }
    tcm = {
        "1FE8": bytes([102]),  # trans oil temp raw 102 (candidate A-40 = 62 C)
        "1FE9": bytes([58]),  # TCM module temp raw 58 (cand 18 C)
        "1E1F": bytes([0x06]),  # gear engaged raw
        "1E12": bytes([0x06]),  # gear commanded raw
    }
    recent = deque(
        maxlen=7,
    )
    for i, (fid, data) in enumerate(
        (
            ("17BDFFE0", "41 0C 0B C0 00"),
            ("17E80420", "01 48 4A 4D 00"),
            ("12E9E6A0", "00 CB C6 CA CB 00 00 00"),
            ("17B80030", "0x20".replace("0x", "") + " 00 00"),
            ("17CCE6A0", "00 00 00 02 00 00"),
        )
    ):
        recent.append(
            {
                "host_ts": now - (5 - i) * 0.1,
                "id": fid,
                "data": [int(x, 16) for x in data.split()],
            }
        )

    return {
        "mode": "normal TX",
        "rows": 18432,
        "rpm": 752,
        "obd_rpm": 752.0,
        "rail_kpa": 25360,
        "vcv_pct": 30.7,
        "pcv_pct": 13.5,
        "rail_des_raw": None,
        "rail_meas_raw": None,
        "pcv16_pct": 13.6,
        "vcv16_pct": 30.7,
        "fuel_temp_c": 71.4,
        "temp_like": 66,
        "cool_raw": 0x4D,
        "comp": 0x20,
        "trans": 0x00,
        "eas_mode": 0x02,
        "heights": (204, 190, 202, 202),
        "eas": eas,
        "tcm": tcm,
        "coolant_c": 86.0,
        "oil_c": 92.0,
        "volts": 13.84,
        "tps_pct": 0.0,
        "speed_kph": 0.0,
        "map_kpa": 101.0,
        "iat_c": 24.0,
        "maf": 4.7,
        "cascade": (0, 3),
        "cascade_071c_raw": "03 00 00 00 30 00",
        "cascade_071c_fault_candidate": False,
        "cascade_0979": {"b0": 0x01, "b3": 0x23, "b7": 0x4F, "gear_nibble": 0x0},
        "dtc_pcm": ["P0087-00 st28"],
        "dtc_tcm": ["(none)"],
        "rpm_hist": deque([740, 748, 751, 752, 754, 750, 752, 753, 748, 750]),
        "cool_hist": deque([77, 78, 79, 79, 80, 80, 81, 81]),
        "fl_hist": deque([200, 202, 204, 204]),
        "rl_hist": deque([200, 201, 202, 202]),
        "recent": recent,
    }


def build(tab: str, ui):
    tele = mock_tele()
    if tab == "monitor":
        args = SimpleNamespace(port="COM27", speed=500, seconds=60.0, post=15.0)
        events = deque(
            [
                "10:42:01 071C0AA0 state transition (candidate cascade)",
                "10:42:15  manual Enter",
            ]
        )
        return RC.render_monitor_tab(
            tele,
            ui,
            args,
            hist_len=18432,
            known_ids_n=22,
            events=events,
            active_state=None,
        )
    if tab == "eas":
        return RC.render_eas_tab(tele, ui)
    if tab == "lift":
        return RC.render_lift_tab(tele, ui)
    raise SystemExit(f"unknown tab {tab}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tab", default="eas", choices=["monitor", "eas", "lift"])
    ap.add_argument("--out", default=None)
    ap.add_argument("--width", type=int, default=140)
    ap.add_argument("--lift", type=int, default=25)
    ap.add_argument("--svg", action="store_true", help="also write SVG export")
    args = ap.parse_args()

    ui = {"tab": {"monitor": 0, "eas": 1, "lift": 2}[args.tab], "lift_mm": args.lift}
    console = Console(
        record=True, width=args.width, force_terminal=True, color_system="truecolor"
    )
    console.print(build(args.tab, ui))

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        if args.svg or out.suffix.lower() == ".svg":
            svg = console.export_svg(title=f"D3 monitor TUI - {args.tab}")
            out.with_suffix(".svg").write_text(svg, encoding="utf-8")
        else:
            html = console.export_html(inline_styles=True, title=f"D3 TUI {args.tab}")
            out.write_text(html, encoding="utf-8")
        print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
