#!/usr/bin/env python3
"""Local browser-based CAN signal viewer for Discovery 3 captures."""

from __future__ import annotations

import argparse
import json
import mimetypes
import socket
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from d3can import parse_log


ROOT = Path(__file__).resolve().parent


INDEX_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Discovery 3 CAN Signal Viewer</title>
<style>
:root {
  color-scheme: light;
  --bg: #f6f7f9;
  --panel: #ffffff;
  --ink: #1a1f2b;
  --muted: #5f6b7a;
  --line: #d9dee7;
  --accent: #0f766e;
  --accent2: #9d174d;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: Segoe UI, system-ui, -apple-system, sans-serif;
  background: var(--bg);
  color: var(--ink);
}
header {
  padding: 14px 18px;
  border-bottom: 1px solid var(--line);
  background: var(--panel);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
h1 {
  font-size: 18px;
  margin: 0;
  font-weight: 650;
}
main {
  display: grid;
  grid-template-columns: 360px 1fr;
  min-height: calc(100vh - 56px);
}
aside {
  background: var(--panel);
  border-right: 1px solid var(--line);
  padding: 14px;
  overflow: auto;
}
section {
  min-width: 0;
  padding: 14px;
}
label {
  display: block;
  font-size: 12px;
  color: var(--muted);
  margin: 10px 0 5px;
}
select, input, button {
  width: 100%;
  font: inherit;
  border: 1px solid var(--line);
  background: #fff;
  color: var(--ink);
  border-radius: 6px;
  min-height: 34px;
  padding: 6px 8px;
}
button {
  cursor: pointer;
  background: var(--accent);
  color: #fff;
  border: 0;
  font-weight: 600;
}
button.secondary {
  background: #eef2f7;
  color: var(--ink);
  border: 1px solid var(--line);
}
.row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.toolbar {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}
.toolbar button { width: auto; flex: 1; }
.meta {
  color: var(--muted);
  font-size: 12px;
}
.chart-wrap {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 10px;
  min-height: 560px;
}
canvas {
  width: 100%;
  height: 520px;
  display: block;
}
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  font-size: 12px;
  margin: 8px 0 0;
}
.legend span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.swatch {
  width: 18px;
  height: 3px;
  display: inline-block;
}
.signals {
  border: 1px solid var(--line);
  border-radius: 6px;
  min-height: 220px;
  max-height: 360px;
  overflow: auto;
  padding: 4px;
}
.signal-item {
  display: grid;
  grid-template-columns: 18px 1fr;
  gap: 6px;
  padding: 4px 2px;
  align-items: start;
  font-size: 13px;
}
.signal-item input { min-height: 0; width: auto; margin: 2px 0 0; }
.hint {
  font-size: 12px;
  color: var(--muted);
  line-height: 1.4;
}
@media (max-width: 900px) {
  main { grid-template-columns: 1fr; }
  aside { border-right: 0; border-bottom: 1px solid var(--line); }
}
</style>
</head>
<body>
<header>
  <h1>Discovery 3 CAN Signal Viewer</h1>
  <div class="meta" id="meta">loading...</div>
</header>
<main>
  <aside>
    <label for="file">Capture</label>
    <select id="file"></select>

    <div class="row">
      <div>
        <label for="start">Start s</label>
        <input id="start" type="number" step="0.1" value="0" />
      </div>
      <div>
        <label for="end">End s</label>
        <input id="end" type="number" step="0.1" value="60" />
      </div>
    </div>

    <label for="idFilter">CAN ID Filter</label>
    <input id="idFilter" placeholder="e.g. 12E9 or 04C1" />

    <label>Signals</label>
    <div class="signals" id="signals"></div>
    <p class="hint">Signals include u8 bytes and u16 big/little-endian pairs. Select multiple to overlay. Known useful start: <code>0x12E9E6A0 u16be_b0,b2,b4,b6</code>.</p>

    <div class="toolbar">
      <button id="plot">Plot</button>
      <button class="secondary" id="height">Heights</button>
      <button class="secondary" id="clear">Clear</button>
    </div>
  </aside>
  <section>
    <div class="chart-wrap">
      <canvas id="chart"></canvas>
      <div class="legend" id="legend"></div>
    </div>
  </section>
</main>
<script>
const colors = ['#0f766e', '#9d174d', '#1d4ed8', '#b45309', '#6d28d9', '#047857', '#be123c', '#0369a1', '#a16207', '#4338ca'];
const fileSelect = document.getElementById('file');
const signalBox = document.getElementById('signals');
const idFilter = document.getElementById('idFilter');
const meta = document.getElementById('meta');
const canvas = document.getElementById('chart');
const ctx = canvas.getContext('2d');
let currentSignals = [];
let manifest = null;
let plotTimer = null;
let linkMode = false;

function resizeCanvas() {
  const rect = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.max(600, Math.floor(rect.width * ratio));
  canvas.height = Math.max(360, Math.floor(rect.height * ratio));
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
}
window.addEventListener('resize', () => { resizeCanvas(); drawLast(); });

async function getJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(await res.text());
  return await res.json();
}

async function loadManifest() {
  manifest = await getJson('/api/files');
  fileSelect.innerHTML = '';
  for (const f of manifest.files) {
    const opt = document.createElement('option');
    opt.value = f.name;
    opt.textContent = `${f.name} (${f.frames} frames)`;
    fileSelect.appendChild(opt);
  }
  const drive = manifest.files.find(f => f.name === 'drive-capture.txt');
  if (drive) fileSelect.value = drive.name;
  await loadSignals();
}

async function loadSignals() {
  const f = encodeURIComponent(fileSelect.value);
  const data = await getJson(`/api/signals?file=${f}`);
  currentSignals = data.signals;
  const seconds = (data.duration_ms / 1000).toFixed(1);
  document.getElementById('start').value = 0;
  document.getElementById('end').value = seconds;
  meta.textContent = `${fileSelect.value}: ${data.frames} frames, ${data.unique_ids} IDs, ${seconds}s`;
  renderSignals();
}

function renderSignals() {
  const q = idFilter.value.trim().toLowerCase();
  signalBox.innerHTML = '';
  for (const sig of currentSignals) {
    if (q && !sig.id_hex.toLowerCase().includes(q)) continue;
    const id = `${sig.id_hex}:${sig.signal}`;
    const row = document.createElement('label');
    row.className = 'signal-item';
    row.innerHTML = `<input type="checkbox" value="${id}"><span><strong>${sig.id_hex}</strong> ${sig.signal}<br><small>count ${sig.count}, span ${sig.span}</small></span>`;
    row.querySelector('input').addEventListener('click', event => {
      if (linkMode && sig.signal.startsWith('u8_b')) {
        event.preventDefault();
        const byteIndex = Number(sig.signal.slice(4));
        if (byteIndex > 0) {
          addLinkedSignal(sig.id_hex, byteIndex - 1, byteIndex);
        }
      }
    });
    row.querySelector('input').addEventListener('change', schedulePlot);
    signalBox.appendChild(row);
  }
}

function selectedSignals() {
  return [...signalBox.querySelectorAll('input:checked')].map(x => x.value);
}

function checkedSet() {
  return new Set(selectedSignals());
}

function setCheckedFromSignals(signals) {
  const wanted = new Set(signals);
  for (const cb of signalBox.querySelectorAll('input')) {
    cb.checked = wanted.has(cb.value);
  }
}

let linkedSignals = [];
function addLinkedSignal(idHex, highByte, lowByte) {
  const label = `${idHex}:link_b${highByte}_b${lowByte}`;
  const source = `${idHex}:u16be_b${highByte}`;
  if (!linkedSignals.find(s => s.label === label)) {
    linkedSignals.push({ label, source, highByte, lowByte });
  }
  const current = checkedSet();
  current.add(source);
  setCheckedFromSignals([...current]);
  schedulePlot();
}

let lastSeries = [];
function drawLast() {
  drawSeries(lastSeries);
}

function drawSeries(series) {
  resizeCanvas();
  lastSeries = series;
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  ctx.clearRect(0, 0, w, h);
  const pad = {left: 58, right: 16, top: 16, bottom: 36};
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, w, h);

  const all = series.flatMap(s => s.points.map(p => ({x: p[0], y: p[1]})));
  if (!all.length) {
    ctx.fillStyle = '#5f6b7a';
    ctx.fillText('Select signals and click Plot', 24, 34);
    document.getElementById('legend').innerHTML = '';
    return;
  }
  let minX = Math.min(...all.map(p => p.x));
  let maxX = Math.max(...all.map(p => p.x));
  let minY = Math.min(...all.map(p => p.y));
  let maxY = Math.max(...all.map(p => p.y));
  if (minY === maxY) { minY -= 1; maxY += 1; }
  const xScale = x => pad.left + ((x - minX) / (maxX - minX || 1)) * (w - pad.left - pad.right);
  const yScale = y => h - pad.bottom - ((y - minY) / (maxY - minY)) * (h - pad.top - pad.bottom);

  ctx.strokeStyle = '#d9dee7';
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(pad.left, pad.top);
  ctx.lineTo(pad.left, h - pad.bottom);
  ctx.lineTo(w - pad.right, h - pad.bottom);
  ctx.stroke();

  ctx.fillStyle = '#5f6b7a';
  ctx.font = '12px Segoe UI, sans-serif';
  for (let i = 0; i <= 5; i++) {
    const y = minY + (i / 5) * (maxY - minY);
    const py = yScale(y);
    ctx.strokeStyle = '#eef2f7';
    ctx.beginPath();
    ctx.moveTo(pad.left, py);
    ctx.lineTo(w - pad.right, py);
    ctx.stroke();
    ctx.fillText(y.toFixed(0), 8, py + 4);
  }
  for (let i = 0; i <= 5; i++) {
    const x = minX + (i / 5) * (maxX - minX);
    const px = xScale(x);
    ctx.fillText(x.toFixed(1) + 's', px - 12, h - 12);
  }

  series.forEach((s, idx) => {
    ctx.strokeStyle = colors[idx % colors.length];
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    s.points.forEach((p, i) => {
      const x = xScale(p[0]);
      const y = yScale(p[1]);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  });

  document.getElementById('legend').innerHTML = series.map((s, idx) =>
    `<span><i class="swatch" style="background:${colors[idx % colors.length]}"></i>${s.label}</span>`
  ).join('');
}

async function plotSignals(signals) {
  const linked = linkedSignals.filter(item => signals.includes(item.source));
  if (!signals.length) { drawSeries([]); return; }
  const params = new URLSearchParams();
  params.set('file', fileSelect.value);
  params.set('start', document.getElementById('start').value);
  params.set('end', document.getElementById('end').value);
  for (const s of signals) params.append('signal', s);
  const data = await getJson('/api/series?' + params.toString());
  const renamed = data.series.map(series => {
    const match = linked.find(item => item.source === series.label);
    return match ? {...series, label: `${match.label} (${series.label})`} : series;
  });
  drawSeries(renamed);
}

function schedulePlot() {
  clearTimeout(plotTimer);
  plotTimer = setTimeout(() => plotSignals(selectedSignals()).catch(err => {
    meta.textContent = err.message;
  }), 180);
}

document.getElementById('plot').addEventListener('click', () => plotSignals(selectedSignals()));
document.getElementById('clear').addEventListener('click', () => {
  for (const cb of signalBox.querySelectorAll('input')) cb.checked = false;
  linkedSignals = [];
  drawSeries([]);
});
document.getElementById('height').addEventListener('click', async () => {
  idFilter.value = '12E9E6A0';
  renderSignals();
  const heightSignals = [
    '0x12E9E6A0:u16be_b0',
    '0x12E9E6A0:u16be_b2',
    '0x12E9E6A0:u16be_b4',
    '0x12E9E6A0:u16be_b6',
  ];
  for (const cb of signalBox.querySelectorAll('input')) {
    cb.checked = heightSignals.includes(cb.value);
  }
  await plotSignals(selectedSignals());
});
fileSelect.addEventListener('change', loadSignals);
idFilter.addEventListener('input', renderSignals);
document.getElementById('start').addEventListener('input', schedulePlot);
document.getElementById('end').addEventListener('input', schedulePlot);
window.addEventListener('keydown', event => {
  if (event.key.toLowerCase() === 'l') {
    linkMode = true;
    meta.textContent = 'Link mode: click a low byte to add previous+current as u16be';
  }
});
window.addEventListener('keyup', event => {
  if (event.key.toLowerCase() === 'l') {
    linkMode = false;
    const selected = manifest?.files?.find(f => f.name === fileSelect.value);
    if (selected) {
      meta.textContent = `${selected.name}: ${selected.frames} frames, ${selected.unique_ids} IDs, ${(selected.duration_ms / 1000).toFixed(1)}s`;
    }
  }
});

resizeCanvas();
loadManifest().then(() => document.getElementById('height').click()).catch(err => {
  meta.textContent = err.message;
});
</script>
</body>
</html>
"""


def iter_signals_for_frame(frame):
    data = frame.data
    for i, value in enumerate(data):
        yield f"u8_b{i}", value
    for i in range(max(0, len(data) - 1)):
        yield f"u16be_b{i}", (data[i] << 8) | data[i + 1]
        yield f"u16le_b{i}", data[i] | (data[i + 1] << 8)


class DataStore:
    def __init__(self, root: Path):
        self.root = root
        self._cache: dict[str, tuple[float, list]] = {}

    def repaired_times(self, frames) -> list[int]:
        if not frames:
            return []
        repaired = [frames[0].t_ms]
        previous_fixed = frames[0].t_ms
        for frame in frames[1:]:
            raw = frame.t_ms
            fixed = raw
            if fixed < previous_fixed:
                # LilyGO serial lines occasionally lose leading timestamp digits:
                # e.g. 8911 followed by 922 should repair to 8922.
                digits = len(str(raw))
                block = 10**digits
                fixed = (previous_fixed // block) * block + raw
                if fixed < previous_fixed:
                    fixed += block
            repaired.append(fixed)
            previous_fixed = fixed
        return repaired

    def files(self) -> list[dict]:
        result = []
        for path in sorted(self.root.glob("*.txt")):
            if not any(token in path.name for token in ("height", "lowering", "raising", "drive", "capture")):
                continue
            frames = self.frames(path.name)
            if not frames:
                continue
            times = self.repaired_times(frames)
            result.append(
                {
                    "name": path.name,
                    "frames": len(frames),
                    "unique_ids": len({f.can_id for f in frames}),
                    "duration_ms": max(times) - min(times),
                }
            )
        return result

    def frames(self, name: str):
        path = (self.root / name).resolve()
        if self.root not in path.parents and path != self.root:
            raise ValueError("invalid path")
        mtime = path.stat().st_mtime
        cached = self._cache.get(path.name)
        if cached and cached[0] == mtime:
            return cached[1]
        frames = parse_log(path)
        self._cache[path.name] = (mtime, frames)
        return frames

    def signals(self, name: str) -> dict:
        frames = self.frames(name)
        counts = {}
        minmax = {}
        for frame in frames:
            id_hex = frame.id_hex
            for signal, value in iter_signals_for_frame(frame):
                key = (id_hex, signal)
                counts[key] = counts.get(key, 0) + 1
                if key not in minmax:
                    minmax[key] = [value, value]
                else:
                    minmax[key][0] = min(minmax[key][0], value)
                    minmax[key][1] = max(minmax[key][1], value)
        signals = []
        for (id_hex, signal), count in counts.items():
            lo, hi = minmax[(id_hex, signal)]
            signals.append(
                {
                    "id_hex": id_hex,
                    "signal": signal,
                    "count": count,
                    "min": lo,
                    "max": hi,
                    "span": hi - lo,
                }
            )
        signals.sort(key=lambda s: (s["id_hex"], s["signal"]))
        times = self.repaired_times(frames)
        duration = max(times) - min(times) if times else 0
        return {
            "frames": len(frames),
            "unique_ids": len({f.can_id for f in frames}),
            "duration_ms": duration,
            "signals": signals,
        }

    def series(self, name: str, selected: list[str], start_s: float, end_s: float) -> dict:
        frames = self.frames(name)
        if not frames:
            return {"series": []}
        times = self.repaired_times(frames)
        t0 = min(times)
        selected_set = set(selected)
        by_label = {label: [] for label in selected}
        for frame, fixed_time in zip(frames, times):
            t = (fixed_time - t0) / 1000.0
            if t < start_s or t > end_s:
                continue
            id_hex = frame.id_hex
            for signal, value in iter_signals_for_frame(frame):
                label = f"{id_hex}:{signal}"
                if label in selected_set:
                    by_label[label].append([round(t, 3), value])
        return {"series": [{"label": label, "points": points} for label, points in by_label.items()]}


class Handler(BaseHTTPRequestHandler):
    store: DataStore

    def send_json(self, obj, status: int = 200) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        try:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                body = INDEX_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/api/files":
                self.send_json({"files": self.store.files()})
                return
            if parsed.path == "/api/signals":
                qs = parse_qs(parsed.query)
                self.send_json(self.store.signals(qs["file"][0]))
                return
            if parsed.path == "/api/series":
                qs = parse_qs(parsed.query)
                self.send_json(
                    self.store.series(
                        qs["file"][0],
                        qs.get("signal", []),
                        float(qs.get("start", ["0"])[0] or 0),
                        float(qs.get("end", ["999999"])[0] or 999999),
                    )
                )
                return
            self.send_error(404)
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=500)

    def log_message(self, format, *args):  # noqa: A002
        return


def find_port(preferred: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if sock.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local CAN signal viewer")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()

    port = find_port(args.port)
    Handler.store = DataStore(ROOT)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"CAN signal viewer running at {url}")
    if not args.no_open:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
