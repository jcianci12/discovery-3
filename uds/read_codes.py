#!/usr/bin/env python3
"""Probe Discovery 3 for OBD/UDS DTC read paths via LilyGO serial."""

import re
import sys
import time

import serial

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM27"
BAUD = 115200
FRAME_RE = re.compile(
    r"ID=0x(?P<id>[0-9A-Fa-f]+)\s+DLC=(?P<dlc>\d+)\s+DATA=(?P<data>[0-9A-Fa-f ]+)"
)
DTC_NAMES = {"P0087": (0x00, 0x87), "P2290": (0x22, 0x90)}


def send(s, cmd, wait=0.25):
    print(f"> {cmd}")
    s.write((cmd + "\n").encode("ascii"))
    s.flush()
    time.sleep(wait)


def drain(s, seconds=1.2):
    out = []
    t = time.time()
    while time.time() - t < seconds:
        raw = s.readline()
        if raw:
            line = raw.decode("utf-8", errors="replace").strip()
            if line:
                out.append(line)
    return out


def decode(frames):
    found = []
    for line in frames:
        m = FRAME_RE.search(line)
        if not m:
            continue
        idv = int(m.group("id"), 16)
        data = [int(x, 16) for x in m.group("data").split()]
        obd = (0x7E8 <= idv <= 0x7EF) or ((idv & 0x1FFFFF00) == 0x18DAF100)
        if not obd:
            continue
        # Locate OBD/UDS response service near start
        svc_idx = next(
            (
                i
                for i in range(min(3, len(data)))
                if data[i] in (0x43, 0x47, 0x4A, 0x59)
            ),
            None,
        )
        if svc_idx is None:
            continue
        payload = data[svc_idx + 1 :]
        dtcs = []
        if data[svc_idx] in (0x43, 0x47, 0x4A):
            for i in range(0, len(payload) - 1, 2):
                code = (payload[i] << 8) | payload[i + 1]
                if code == 0:
                    continue
                # OBD 2-byte DTC decode: P/C/B/U + 4 digits
                sysb = (payload[i] >> 6) & 3
                sysc = "PCBU"[sysb]
                d1 = (payload[i] >> 4) & 3
                d2 = payload[i] & 0xF
                d3 = (payload[i + 1] >> 4) & 0xF
                d4 = payload[i + 1] & 0xF
                dtcs.append(f"{sysc}{d1}{d2:X}{d3:X}{d4:X}")
        else:
            # UDS 0x59 DTC record: 3 bytes each after subfunction/mask; approximate scan for known pairs
            for code, pair in DTC_NAMES.items():
                for i in range(len(payload) - 1):
                    if payload[i] == pair[0] and payload[i + 1] == pair[1]:
                        dtcs.append(code)
        found.append((m.group("id"), m.group("data"), data[svc_idx], dtcs))
    return found


def main():
    s = serial.Serial(PORT, BAUD, timeout=0.2)
    time.sleep(0.5)
    send(s, "pins 27 26", 0.5)
    send(s, "speed 500", 0.4)
    send(s, "mode normal", 0.4)
    send(s, "start", 0.5)
    drain(s, 0.8)

    probes = [
        ("OBD 11-bit mode01 PID0C", "obd 0C"),
        ("OBD 29-bit mode01 PID0C", "obd29 0C"),
        ("OBD 11-bit mode03 stored DTC", "tx 7DF 01 03 00 00 00 00 00 00"),
        ("OBD 29-bit mode03 stored DTC", "tx 18DB33F1 01 03 00 00 00 00 00 00"),
        ("OBD 11-bit mode07 pending DTC", "tx 7DF 01 07 00 00 00 00 00 00"),
        ("OBD 29-bit mode07 pending DTC", "tx 18DB33F1 01 07 00 00 00 00 00 00"),
        ("UDS 11-bit functional 19 02 FF", "tx 7DF 03 19 02 FF 00 00 00 00"),
        ("UDS 29-bit functional 19 02 FF", "tx 18DB33F1 03 19 02 FF 00 00 00 00"),
    ]
    for label, cmd in probes:
        print("\n===", label, "===")
        send(s, cmd, 0.2)
        frames = drain(s, 1.5)
        for line in frames:
            print(line)
        for fid, fdata, svc, dtcs in decode(frames):
            print(f"RESPONSE id=0x{fid} data=[{fdata}] service=0x{svc:02X} dtcs={dtcs}")
    s.close()


if __name__ == "__main__":
    main()
