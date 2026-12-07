import csv
import os
from collections import defaultdict

import plotly.graph_objects as go
from plotly.subplots import make_subplots

CSV_FILE = os.path.join(os.path.dirname(__file__), "drive to bunnings.csv")
OUT_HTML = os.path.join(os.path.dirname(__file__), "shift_candidate_graphs.html")

TIMESTAMP_REF = 19252171

CHART_HEIGHT = 400
COLORS = ["#636EFA", "#EF553B", "#00CC96", "#AB63FA",
          "#FFA15A", "#19D3F3", "#FF6692", "#B6E880"]


def parse_timestamp(raw: int) -> float:
    return (raw - TIMESTAMP_REF) / 1_000_000.0


def hex_byte(val: str) -> int:
    return int(val.strip(), 16)


def parse_data_bytes(row: dict) -> list[int]:
    bytes_ = []
    for col in ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"]:
        val = row.get(col, "").strip()
        if val:
            bytes_.append(hex_byte(val))
    return bytes_


def motorola_word(hi: int, lo: int) -> int:
    return (hi << 8) | lo


def build_single_id_chart(can_id: str, entries: list, title_prefix: str = "") -> str:
    """Build a standalone chart for one CAN ID, return HTML string."""
    times = [t for t, _ in entries]
    data_bytes = [d for _, d in entries]
    n_bytes = max(len(d) for d in data_bytes)

    fig = go.Figure()

    any_plotted = False
    for bi in range(n_bytes):
        vals = [(d[bi] if bi < len(d) else None) for d in data_bytes]
        clean_t = [t for t, v in zip(times, vals) if v is not None]
        clean_v = [v for v in vals if v is not None]
        if not clean_t or len(set(clean_v)) <= 1:
            continue
        any_plotted = True
        fig.add_trace(go.Scattergl(
            x=clean_t, y=clean_v,
            mode="lines+markers",
            marker=dict(size=2),
            line=dict(color=COLORS[bi % len(COLORS)]),
            name=f"D{bi}",
        ))

    if not any_plotted:
        return ""

    fig.update_layout(
        title=f"{title_prefix}ID {can_id}  ({len(entries)} msgs)",
        xaxis_title="Time (s)",
        yaxis_title="Value (dec)",
        height=CHART_HEIGHT,
        hovermode="x unified",
        margin=dict(l=60, r=20, t=40, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig.to_html(full_html=False, include_plotlyjs=False)


def main():
    can_data = defaultdict(list)

    with open(CSV_FILE, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ts = parse_timestamp(int(row["Time Stamp"].strip()))
            can_id = row["ID"].strip()
            data = parse_data_bytes(row)
            can_data[can_id].append((ts, data))

    sorted_ids = sorted(can_data.keys(), key=lambda x: len(can_data[x]), reverse=True)
    total_time = max(t for t, _ in can_data[sorted_ids[0]])

    print(f"Total unique CAN IDs: {len(sorted_ids)}")
    print(f"Time range: 0.0s - {total_time:.1f}s")

    def all_ids_html():
        parts = []
        for can_id in sorted_ids:
            html = build_single_id_chart(can_id, can_data[can_id])
            if html:
                parts.append('<div class="chart-container">')
                parts.append(html)
                parts.append('</div>')
        return "\n".join(parts)

    # ── Shift Key IDs detailed (single column) ─────────────────────────
    key_ids = [
        ("04C1F6B0", "Engine RPM / Load (D1-D2 Motorola pair)"),
        ("17BDFFE0", "Gear Position Counter (D4 steps F6→F7→F8)"),
        ("17B1FFF0", "Throttle / Speed (D5-D6 vary)"),
        ("17A9FFE0", "Engine Param (D3-D4 move B9→BA)"),
        ("071C0AA0", "Temp Sensor (steps 13→14)"),
        ("0BD5FDF0", "Possible Vehicle Speed (D2-D3 = 0A,70)"),
        ("108CF1F0", "Transmission Param (D2 flickers 6B↔6C)"),
        ("17D5FFF0", "Load / Speed Combo"),
        ("17D80420", "Brake / Accel"),
        ("1544F9F0", "Wheel Speeds — 4x 16-bit (0x8000 = zero)"),
        ("12E9E6A0", "Engine Status (ID 0x0C5)"),
        ("17C404B0", "Gear Request / Position"),
    ]

    key_charts = []
    for cid, desc in key_ids:
        if cid not in can_data:
            continue
        times = [t for t, _ in can_data[cid]]
        data_bytes = [d for _, d in can_data[cid]]
        n_bytes = max(len(d) for d in data_bytes)

        fig = go.Figure()
        for bi in range(n_bytes):
            vals = [(d[bi] if bi < len(d) else None) for d in data_bytes]
            clean_t = [t for t, v in zip(times, vals) if v is not None]
            clean_v = [v for v in vals if v is not None]
            if not clean_t or len(set(clean_v)) <= 1:
                continue
            fig.add_trace(go.Scattergl(
                x=clean_t, y=clean_v,
                mode="lines+markers",
                marker=dict(size=2),
                line=dict(color=COLORS[bi % len(COLORS)]),
                name=f"D{bi}",
            ))

        fig.update_layout(
            title=f"{cid} — {desc}",
            xaxis_title="Time (s)",
            yaxis_title="Value (dec)",
            height=CHART_HEIGHT,
            hovermode="x unified",
            margin=dict(l=60, r=20, t=40, b=40),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        key_charts.append(fig.to_html(full_html=False, include_plotlyjs=False))

    # ── RPM estimate chart ─────────────────────────────────────────────
    eid = "04C1F6B0"
    rpm_html = ""
    if eid in can_data:
        entries = can_data[eid]
        times = [t for t, _ in entries]
        rpm_raw = [motorola_word(d[0], d[1]) if len(d) >= 2 else None for _, d in entries]
        clean_t = [t for t, v in zip(times, rpm_raw) if v is not None]
        clean_v = [(v * 8000 / 4095) for v in rpm_raw if v is not None]

        fig_rpm = go.Figure()
        fig_rpm.add_trace(go.Scattergl(
            x=clean_t, y=clean_v,
            mode="lines+markers",
            marker=dict(size=3, color="#EF553B"),
            name="Est. RPM",
        ))
        fig_rpm.update_layout(
            title="Estimated Engine RPM (04C1F6B0 D1-D2 Motorola × scale 8000/4095)",
            xaxis_title="Time (s)",
            yaxis_title="RPM",
            height=CHART_HEIGHT,
            hovermode="x unified",
            margin=dict(l=60, r=20, t=40, b=40),
        )
        rpm_html = fig_rpm.to_html(full_html=False, include_plotlyjs=False)

    # ── Gear position chart ────────────────────────────────────────────
    gid = "17BDFFE0"
    gear_html = ""
    if gid in can_data:
        entries = can_data[gid]
        times = [t for t, _ in entries]
        gear_vals = [d[3] if len(d) > 3 else None for _, d in entries]
        clean_t = [t for t, v in zip(times, gear_vals) if v is not None]
        clean_v = [v for v in gear_vals if v is not None]

        fig_gear = go.Figure()
        fig_gear.add_trace(go.Scattergl(
            x=clean_t, y=clean_v,
            mode="lines+markers",
            marker=dict(size=8, color="#00CC96", symbol="triangle-up"),
            line=dict(shape="hv"),
            name="Gear Raw D4",
        ))
        fig_gear.update_layout(
            title="Gear Position Steps (17BDFFE0 Byte D4: F6→F7→F8)",
            xaxis_title="Time (s)",
            yaxis_title="Raw D4",
            height=CHART_HEIGHT,
            hovermode="x unified",
            margin=dict(l=60, r=20, t=40, b=40),
        )
        gear_html = fig_gear.to_html(full_html=False, include_plotlyjs=False)

    # ── Wheel speed chart ──────────────────────────────────────────────
    wid = "1544F9F0"
    wheel_html = ""
    if wid in can_data:
        entries = can_data[wid]
        times = [t for t, _ in entries]
        speeds = []
        for _, d in entries:
            if len(d) >= 8:
                ws = [motorola_word(d[i], d[i+1]) for i in range(0, 8, 2)]
                ws_adj = [w - 0x8000 if w >= 0x8000 else w for w in ws]
                speeds.append(ws_adj)
            else:
                speeds.append(None)

        fig_wheel = go.Figure()
        labels = ["FL", "FR", "RL", "RR"]
        clean_t_all = [t for t, v in zip(times, speeds) if v is not None]
        for wi in range(4):
            vals = [s[wi] if s else None for s in speeds]
            clean_t = [t for t, v in zip(times, vals) if v is not None]
            clean_v = [v for v in vals if v is not None]
            if clean_t:
                fig_wheel.add_trace(go.Scattergl(
                    x=clean_t, y=clean_v,
                    mode="lines",
                    name=labels[wi],
                ))
        fig_wheel.update_layout(
            title="Wheel Speeds (1544F9F0) — 0x8000 zero-offset removed",
            xaxis_title="Time (s)",
            yaxis_title="Raw counts",
            height=CHART_HEIGHT,
            hovermode="x unified",
            margin=dict(l=60, r=20, t=40, b=40),
        )
        wheel_html = fig_wheel.to_html(full_html=False, include_plotlyjs=False)

    # ── RPM vs Gear overlay ────────────────────────────────────────────
    overlay_html = ""
    if eid in can_data and gid in can_data:
        g_times = [t for t, _ in can_data[gid]]
        g_vals = [d[3] if len(d) > 3 else None for _, d in can_data[gid]]

        rpm_entries = can_data[eid]
        rpm_times = [t for t, _ in rpm_entries]
        rpm_vals = [motorola_word(d[0], d[1]) * 8000 / 4095 if len(d) >= 2 else None for _, d in rpm_entries]

        fig_overlay = make_subplots(specs=[[{"secondary_y": True}]])
        fig_overlay.add_trace(
            go.Scattergl(x=rpm_times, y=rpm_vals, mode="lines", name="Est. RPM", line=dict(color="#EF553B")),
            secondary_y=False,
        )
        fig_overlay.add_trace(
            go.Scattergl(x=g_times, y=g_vals, mode="lines+markers", name="Gear D4",
                         marker=dict(size=8, symbol="triangle-up", color="#00CC96"),
                         line=dict(shape="hv", dash="dot")),
            secondary_y=True,
        )
        fig_overlay.update_layout(
            title="Shift Overlay: RPM vs Gear Position Steps",
            xaxis_title="Time (s)",
            height=CHART_HEIGHT,
            hovermode="x unified",
            margin=dict(l=60, r=60, t=40, b=40),
        )
        fig_overlay.update_yaxes(title_text="Est. RPM", secondary_y=False)
        fig_overlay.update_yaxes(title_text="Gear Raw D4", secondary_y=True)
        overlay_html = fig_overlay.to_html(full_html=False, include_plotlyjs=False)

    # ── Assemble HTML ──────────────────────────────────────────────────
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Discovery 3 — Shift Candidate Graphs (Drive to Bunnings)</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    margin: 0; padding: 20px;
    background: #0d1117; color: #c9d1d9;
  }}
  h1 {{ color: #58a6ff; border-bottom: 1px solid #30363d; padding-bottom: 10px; }}
  h2 {{ color: #8b949e; margin-top: 50px; }}
  .meta {{ color: #8b949e; font-size: 14px; margin-bottom: 30px; }}
  .note {{
    background: #161b22; border: 1px solid #30363d; border-radius: 6px;
    padding: 12px 16px; margin: 20px 0; font-size: 13px; line-height: 1.5;
  }}
  .note strong {{ color: #f0883e; }}
  .chart-container {{
    border: 1px solid #30363d; border-radius: 8px; margin: 16px 0; overflow: hidden;
  }}
</style>
</head>
<body>

<h1>Discovery 3 — Shift Candidate Graphs</h1>
<p class="meta">
  Drive to Bunnings &middot; {len(sorted_ids)} unique CAN IDs &middot; ~{total_time:.0f}s of driving
  &middot; Max speed ~80-90 km/h
</p>

<div class="note">
<strong>Interpretation:</strong><br>
<strong>04C1F6B0</strong> D1-D2 as Motorola 16-bit → estimated RPM.<br>
<strong>17BDFFE0</strong> Byte D4 steps 0xF6→F7→F8 = gear upshifts (1→2→3, or position changes).<br>
<strong>1544F9F0</strong> 4× wheel speed sensors, 0x8000-subtracted.<br>
<strong>17A9FFE0</strong> D3 changes 0xB9→0xBA (possible throttle/load change).<br>
<strong>071C0AA0</strong> All bytes step from 0x13→0x14 (temperature sensor range change).
</div>

<h2>1. Shift Candidate Key Signals</h2>
{"".join(f'<div class="chart-container">{c}</div>' for c in key_charts)}

<h2>2. Estimated Engine RPM</h2>
<div class="chart-container">{rpm_html}</div>

<h2>3. Gear Position Steps</h2>
<div class="chart-container">{gear_html}</div>

<h2>4. Wheel Speeds</h2>
<div class="chart-container">{wheel_html}</div>

<h2>5. RPM vs Gear Overlay</h2>
<div class="chart-container">{overlay_html}</div>

<h2>6. All CAN IDs</h2>
{all_ids_html()}

</body>
</html>"""

    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\nGraphs written to: {OUT_HTML}")


if __name__ == "__main__":
    main()
