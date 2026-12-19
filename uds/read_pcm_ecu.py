#!/usr/bin/env python3
"""Safe read-only PCM check for the Discovery 3 (L319) via the LilyGO serial CAN adapter.

Does NOT send security seed requests, any key, any write, any routine control,
erase, download or transfer service. Services used: 0x22 DID reads, 0x21 LID
reads, 0x01 OBD PID reads, 0x19 02 FF DTC read, optional 0x10 03 session
(with return to 0x10 01).

Auto-detects the CH9102 adapter and waits for the PCM to answer (ignition on).

Usage:
  python read_pcm_ecu.py
  python read_pcm_ecu.py --wait 900 --retries 120
"""

import argparse
import datetime as dt
import json
import time
from pathlib import Path

import probe_pcm_config as base


def decode_live(did, body):
    if did == "1297" and len(body) >= 2:
        return f"{((body[0] << 8) | body[1]) * 100 / 65535:.1f}% PCV"
    if did == "1298" and len(body) >= 2:
        return f"{((body[0] << 8) | body[1]) * 100 / 65535:.1f}% VCV"
    if did == "168E" and body:
        return f"{body[0] * 1.111111 - 144:.1f} C fuel rail"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None)
    ap.add_argument(
        "--wait", type=float, default=900.0, help="seconds to wait for adapter"
    )
    ap.add_argument(
        "--retries", type=int, default=120, help="PCM answer retries (2 s each)"
    )
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()

    port = args.port or base.find_port() or base.wait_for_port(args.wait)
    if not port:
        raise SystemExit("CH9102 adapter not found. Plug it in and rerun.")
    print(f"Adapter port: {port}", flush=True)

    probe = base.Probe(port)
    results = {
        "timestamp": dt.datetime.now().isoformat(timespec="seconds"),
        "port": port,
        "dids": {},
        "lids": {},
        "pids": {},
        "dtc_1902ff": None,
        "session_1003": None,
        "dids_extended": {},
        "session_1001": None,
        "note": "read-only; no seed/key, no write, no routine, no download",
    }

    try:
        ready = False
        for attempt in range(1, args.retries + 1):
            r = probe.did("F188")
            if r and r[0] == 0x62:
                ready = True
                print(f"PCM responding (attempt {attempt})", flush=True)
                break
            if attempt == 1:
                print(
                    "Waiting for PCM to answer 22 F188 (switch ignition on)...",
                    flush=True,
                )
            time.sleep(2.0)
        if not ready:
            raise SystemExit("PCM did not answer. Check ignition/connection.")

        dids = [
            ("F188", "Software data"),
            ("F18C", "ECU serial number"),
            ("F113", "Hardware part number"),
            ("F187", "Hardware/software ID candidate"),
            ("F190", "VIN candidate"),
            ("F191", "VIN candidate"),
            ("D119", "Calibration/status DID"),
            ("2B40", "PCM variant/config data"),
            ("1297", "PCV duty %"),
            ("1298", "VCV duty %"),
            ("168E", "Fuel rail temperature"),
        ]
        print("\n=== PCM DIDs ===", flush=True)
        for did, label in dids:
            hi, lo = int(did[:2], 16), int(did[2:], 16)
            resp = probe.did(did, timeout=2.0 if did == "2B40" else 1.5)
            info = base.describe_did(resp, hi, lo)
            results["dids"][did] = {"label": label, **info}
            if info.get("status") == "ok":
                extra = (
                    decode_live(did, bytes.fromhex(info["hex"]))
                    if did in ("1297", "1298", "168E")
                    else None
                )
                print(
                    f"{did} {label}: {info['hex']}"
                    + (f"  [DECODED: {extra}]" if extra else ""),
                    flush=True,
                )
            else:
                print(f"{did} {label}: {info}", flush=True)
            time.sleep(0.15)

        print("\n=== KWP LID reads (21, read-only) ===", flush=True)
        for lid in ("87", "FE", "C0", "C8", "CC"):
            r = probe.kwp_lid(lid)
            results["lids"][lid] = base.fmt(r) if r else "NO_RESPONSE"
            if r and r[0] == 0x61 and len(r) >= 2 and r[1] == int(lid, 16):
                data = r[2:]
                msg = (
                    f"21 {lid}: OK len={len(data)} {' '.join(f'{b:02X}' for b in data)}"
                )
                if lid == "87" and len(data) >= 28:
                    msg += (
                        f" | meas={data[22] * 7.84:.0f} bar desired={data[26] * 7.84:.0f} bar"
                        f" temp={data[21] - 40} C pcv={data[23] * 0.39:.1f}%"
                    )
                print(msg, flush=True)
            else:
                print(f"21 {lid}: {base.fmt(r) if r else 'NO_RESPONSE'}", flush=True)
            time.sleep(0.1)

        print("\n=== Mode 01 PIDs ===", flush=True)
        for pid, label in ((0x23, "rail pressure"), (0x0C, "RPM")):
            probe.drain()
            probe.send_raw_payload([0x01, pid])
            r = probe.recv_response(1.5)
            results["pids"][f"{pid:02X}"] = base.fmt(r) if r else "NO_RESPONSE"
            if r and len(r) >= 4 and r[0] == 0x41 and r[1] == pid:
                if pid == 0x23:
                    raw = (r[2] << 8) | r[3]
                    print(f"01 23: {raw} -> {raw * 0.1:.1f} bar", flush=True)
                elif pid == 0x0C:
                    raw = (r[2] << 8) | r[3]
                    print(f"01 0C: {raw} -> {raw / 4:.1f} rpm", flush=True)
            else:
                print(
                    f"01 {pid:02X}: {base.fmt(r) if r else 'NO_RESPONSE'}", flush=True
                )
            time.sleep(0.15)

        print("\n=== DTC read (19 02 FF) ===", flush=True)
        probe.drain()
        probe.send_raw_payload([0x19, 0x02, 0xFF])
        r = probe.recv_response(2.0)
        results["dtc_1902ff"] = base.fmt(r) if r else "NO_RESPONSE"
        print(base.fmt(r) if r else "NO_RESPONSE", flush=True)

        r = probe.session(0x03)
        results["session_1003"] = base.fmt(r) if r else "NO_RESPONSE"
        print(f"\n10 03 -> {base.fmt(r) if r else 'NO_RESPONSE'}", flush=True)
        if r and r[0] == 0x50:
            r2 = probe.did("2B40", timeout=2.0)
            hi, lo = 0x2B, 0x40
            info = base.describe_did(r2, hi, lo)
            results["dids_extended"]["2B40"] = info
            print(f"2B40 extended: {info}", flush=True)
            r = probe.session(0x01)
            results["session_1001"] = base.fmt(r) if r else "NO_RESPONSE"
            print(f"10 01 -> {base.fmt(r) if r else 'NO_RESPONSE'}", flush=True)
    finally:
        probe.close()

    out_dir = (
        Path(args.out_dir)
        if args.out_dir
        else Path(__file__).resolve().parents[1] / "captures" / "config"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"pcm_read_{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved {out}", flush=True)


if __name__ == "__main__":
    main()
