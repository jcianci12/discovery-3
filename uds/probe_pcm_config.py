#!/usr/bin/env python3
"""Read PCM configuration DIDs and security seed levels directly over UDS.

Read-only: sends service 0x22 reads, 0x10 session changes, and 0x27 seed
requests only. It never submits a key and never writes a DID.

Waits for the CH9102 USB-CAN adapter to appear, then waits for the PCM to
answer (ignition on).

Usage:
  python probe_pcm_config.py
  python probe_pcm_config.py --wait 600 --retries 60
"""

import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

import serial
import serial.tools.list_ports

REQ_ID = 0x18DA10F1
RESP_ID = "18DAF110"
FRAME_RE = re.compile(
    r"ID=0x(?P<id>[0-9A-Fa-f]+)\s+DLC=(?P<dlc>\d+)\s+DATA=(?P<data>[0-9A-Fa-f ]+)"
)

CONFIG_DIDS = [
    ("2B40", "PCM variant/config data (multi-frame)"),
    ("F188", "Software data"),
    ("F18C", "ECU serial number"),
    ("D119", "Calibration/status DID"),
    ("F187", "Hardware/software ID candidate"),
    ("F113", "Hardware part number"),
    ("F189", "Supplier/ECU ID candidate"),
    ("F190", "VIN candidate"),
    ("F191", "VIN candidate"),
    ("F180", "Diagnostic part number candidate"),
    ("F181", "Diagnostic part number candidate"),
]
SECURITY_LEVELS = ["05", "11", "13"]


def find_port():
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        text = f"{p.description} {p.interface} {p.name}".lower()
        if "ch9102" in text or "usb-enhanced" in text or "usb enhanced" in text:
            return p.device
    for p in ports:
        if (
            p.device
            and p.device.upper().startswith("COM")
            and "ch9102" in (p.description or "").lower()
        ):
            return p.device
    return None


def wait_for_port(wait_s, poll_s=2.0):
    deadline = time.time() + wait_s
    announced = False
    while time.time() <= deadline:
        port = find_port()
        if port:
            return port
        if not announced:
            print(
                f"Waiting for CH9102 USB-CAN adapter to appear (up to {wait_s:.0f} s)...",
                flush=True,
            )
            announced = True
        time.sleep(poll_s)
    return None


class Probe:
    def __init__(self, port, baud=115200, speed=500, pins=(27, 26)):
        self.ser = serial.Serial(port, baud, timeout=0.1)
        time.sleep(0.4)
        for cmd in ("mode normal", f"speed {speed}", "filter diag"):
            self.ser.write((cmd + "\n").encode())
            self.ser.flush()
            time.sleep(0.2)
        self.ser.write(f"pins {pins[0]} {pins[1]}\n".encode())
        self.ser.flush()
        time.sleep(0.3)
        self.drain()

    def drain(self):
        while self.ser.in_waiting:
            self.ser.readline()

    def send_raw_payload(self, payload):
        frame = [len(payload)] + payload + [0] * (7 - len(payload))
        line = f"tx {REQ_ID:X} " + " ".join(f"{b:02X}" for b in frame[:8]) + "\n"
        self.ser.write(line.encode())
        self.ser.flush()

    def send_flow_control(self):
        self.ser.write(f"tx {REQ_ID:X} 30 00 00 00 00 00 00 00\n".encode())
        self.ser.flush()

    def recv_response(self, timeout=1.5):
        t0 = time.time()
        buf = []
        total = None
        while time.time() - t0 < timeout:
            raw = self.ser.readline()
            if not raw:
                continue
            m = FRAME_RE.search(raw.decode("utf-8", errors="replace"))
            if not m or m.group("id").upper() != RESP_ID:
                continue
            try:
                d = [int(x, 16) for x in m.group("data").split()]
            except ValueError:
                continue
            if not d:
                continue
            pci = d[0] & 0xF0
            if pci == 0x00:
                return d[1 : 1 + (d[0] & 0x0F)]
            if pci == 0x10:
                total = ((d[0] & 0x0F) << 8) | d[1]
                buf = d[2:8]
                self.send_flow_control()
            elif pci == 0x20 and total is not None:
                buf.extend(d[1:])
                if len(buf) >= total:
                    return buf[:total]
        return buf if buf else None

    def did(self, did_hex, timeout=1.5):
        hi, lo = int(did_hex[:2], 16), int(did_hex[2:], 16)
        self.drain()
        self.send_raw_payload([0x22, hi, lo])
        return self.recv_response(timeout)

    def session(self, level, timeout=1.0):
        self.drain()
        self.send_raw_payload([0x10, level])
        return self.recv_response(timeout)

    def kwp_lid(self, lid_hex, timeout=1.5):
        self.drain()
        self.send_raw_payload([0x21, int(lid_hex, 16)])
        return self.recv_response(timeout)

    def seed(self, level_hex, timeout=1.2):
        self.drain()
        self.send_raw_payload([0x27, int(level_hex, 16)])
        return self.recv_response(timeout)

    def close(self):
        self.ser.close()


def fmt(resp):
    if resp is None:
        return None
    return " ".join(f"{b:02X}" for b in resp)


def describe_did(resp, hi, lo):
    if resp is None:
        return {"status": "no_response"}
    if resp[0] == 0x7F:
        return {
            "status": "negative",
            "nrc": resp[2] if len(resp) > 2 else None,
            "raw": fmt(resp),
            "meaning": {
                0x31: "requestOutOfRange",
                0x11: "serviceNotSupported",
                0x12: "subFunctionNotSupported",
                0x13: "incorrectMessageLength",
                0x22: "conditionsNotCorrect",
                0x33: "securityAccessDenied",
                0x7F: "serviceNotSupportedInActiveSession",
            }.get(resp[2] if len(resp) > 2 else 0, "?"),
        }
    if len(resp) >= 3 and resp[0] == 0x62 and resp[1] == hi and resp[2] == lo:
        body = resp[3:]
        return {
            "status": "ok",
            "length": len(body),
            "hex": fmt(body),
            "ascii": bytes(body).decode("ascii", "replace")
            if all(32 <= b < 127 for b in body)
            else None,
        }
    return {"status": "unexpected", "raw": fmt(resp)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None)
    ap.add_argument(
        "--wait", type=float, default=300.0, help="seconds to wait for adapter"
    )
    ap.add_argument(
        "--retries",
        type=int,
        default=60,
        help="PCM answer retries (2 s each) before giving up",
    )
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()

    port = args.port or find_port()
    if not port:
        port = wait_for_port(args.wait)
    if not port:
        print("Adapter not found. Plug in the CH9102 dongle and run again.", flush=True)
        sys.exit(2)
    print(f"Adapter port: {port}", flush=True)

    probe = Probe(port)
    results = {
        "timestamp": dt.datetime.now().isoformat(timespec="seconds"),
        "port": port,
        "dids_default_session": {},
        "session_10_03": None,
        "dids_extended_session": {},
        "security_seeds_default": {},
        "security_seeds_extended": {},
    }

    # Wait for PCM to answer (ignition on)
    ready = False
    for attempt in range(1, args.retries + 1):
        r = probe.did("F188")
        if r and r[0] == 0x62:
            ready = True
            print(f"PCM responding (attempt {attempt})", flush=True)
            break
        if attempt == 1:
            print(
                "Waiting for PCM to answer 22 F188 (switch ignition on)...", flush=True
            )
        time.sleep(2.0)
    if not ready:
        print("PCM did not answer. Check ignition/vehicle connection.", flush=True)
        probe.close()
        sys.exit(3)

    # Default-session reads
    print("\n=== Default session DIDs ===", flush=True)
    for did, label in CONFIG_DIDS:
        hi, lo = int(did[:2], 16), int(did[2:], 16)
        resp = probe.did(did, timeout=2.0 if did == "2B40" else 1.5)
        info = describe_did(resp, hi, lo)
        results["dids_default_session"][did] = {"label": label, **info}
        if info["status"] == "ok":
            print(
                f"{did} {label}: OK len={info['length']} hex={info['hex'][:200]}{'...' if len(info['hex']) > 200 else ''}",
                flush=True,
            )
        else:
            print(f"{did} {label}: {info}", flush=True)
        time.sleep(0.2)

    # KWP-style 0x21 local identifier reads (PSA SID201 lead: LID 0x87)
    print("\n=== KWP-style LID reads (0x21, read-only) ===", flush=True)
    results["lid_reads"] = {}
    for lid in ["87", "FE", "80", "82", "A0", "B0", "C0", "C3", "C4", "C5", "C6", "C7", "C8", "CA", "CC", "CF", "D1"]:
        r = probe.kwp_lid(lid)
        results["lid_reads"][lid] = fmt(r) if r else "NO_RESPONSE"
        if r is None:
            print(f"21 {lid} -> NO_RESPONSE", flush=True)
        elif r[0] == 0x61 and len(r) >= 2 and r[1] == int(lid, 16):
            data = r[2:]
            line = f"21 {lid} -> OK len={len(data)} data={' '.join(f'{b:02X}' for b in data)}"
            if lid == "87" and len(data) >= 28:
                line += (f" | byte23_meas={data[22] * 7.84:.0f} bar"
                         f" byte27_desired={data[26] * 7.84:.0f} bar"
                         f" byte22_temp={data[21] - 40} C"
                         f" byte24_pcv={data[23] * 0.39:.1f}%")
            print(line, flush=True)
        else:
            meaning = {0x11: "serviceNotSupported", 0x12: "subFunctionNotSupported",
                       0x22: "conditionsNotCorrect", 0x31: "requestOutOfRange",
                       0x7F: "serviceNotSupportedInActiveSession"}.get(r[2] if len(r) > 2 else 0, "?")
            print(f"21 {lid} -> {' '.join(f'{b:02X}' for b in r)} ({meaning})", flush=True)
        time.sleep(0.15)

    # Security seeds in default session
    print("\n=== Security seed requests (default session) ===", flush=True)
    for lvl in SECURITY_LEVELS:
        resp = probe.seed(lvl)
        results["security_seeds_default"][lvl] = fmt(resp) if resp else "NO_RESPONSE"
        print(f"27 {lvl} -> {fmt(resp) if resp else 'NO_RESPONSE'}", flush=True)
        time.sleep(0.5)

    # Try extended session and repeat the key reads
    resp = probe.session(0x03)
    results["session_10_03"] = fmt(resp) if resp else "NO_RESPONSE"
    print(f"\n10 03 -> {fmt(resp) if resp else 'NO_RESPONSE'}", flush=True)
    time.sleep(0.4)
    if resp and resp[0] == 0x50:
        print("\n=== Extended session DIDs ===", flush=True)
        for did, label in CONFIG_DIDS[:4]:
            hi, lo = int(did[:2], 16), int(did[2:], 16)
            r2 = probe.did(did, timeout=2.0 if did == "2B40" else 1.5)
            info = describe_did(r2, hi, lo)
            results["dids_extended_session"][did] = {"label": label, **info}
            if info["status"] == "ok":
                print(
                    f"{did} {label}: OK len={info['length']} hex={info['hex'][:200]}",
                    flush=True,
                )
            else:
                print(f"{did} {label}: {info}", flush=True)
            time.sleep(0.2)
        print("\n=== Security seed requests (extended session) ===", flush=True)
        for lvl in SECURITY_LEVELS:
            r2 = probe.seed(lvl)
            results["security_seeds_extended"][lvl] = fmt(r2) if r2 else "NO_RESPONSE"
            print(f"27 {lvl} -> {fmt(r2) if r2 else 'NO_RESPONSE'}", flush=True)
            time.sleep(0.5)
        r3 = probe.session(0x01)
        print(f"\n10 01 -> {fmt(r3) if r3 else 'NO_RESPONSE'}", flush=True)

    probe.close()

    out_dir = (
        Path(args.out_dir)
        if args.out_dir
        else Path(__file__).resolve().parents[1] / "captures" / "config"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = out_dir / f"pcm_config_{stamp}.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved {out}", flush=True)


if __name__ == "__main__":
    main()
