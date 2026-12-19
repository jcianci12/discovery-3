#!/usr/bin/env python3
"""Probe candidate PCM fuel-system UDS 0x22 DIDs on 0x18DA10F1 -> 0x18DAF110.

DID candidates were found in the SDD XML snapshot DID formatting definitions
(SDD\\data\\en\\gradex\\Snapshot\\Unqualified DID Formatting.xml):

  0x03C2  Fuel volume control valve duty cycle         1 byte   % = raw*100/255
  0x03C3  Fuel pressure relief control valve duty cycle 1 byte  % = raw*100/255
  0x03DC  Fuel rail pressure - Desired                 2 bytes  scale TBC on car
  0xF423  Fuel rail pressure                           2 bytes  scale TBC on car
  0x1297  Pressure control valve                       2 bytes  % = raw*100/65535
  0x1298  Volume control valve                         2 bytes  % = raw*100/65535
  0x0376  Fuel rail pressure - Low range sensor        2 bytes  voltage 0.0048876 V/bit
  0x0377  Fuel rail pressure sensor - High range sensor 2 bytes voltage 0.0048876 V/bit
  0x1670  Fuel rail pressure sensor                    2 bytes  7.8125 Pa/bit
  0x12D4  Fuel rail pressure sensor voltage            2 bytes  0.0048828125 V/bit
  0x0324  Fuel rail pressure sensor                    2 bytes  (CV_VOLTAGE_3)
  0x041F  Fuel pump control b (low pressure) - Desired 1 byte   raw*3 Pa?

Usage:
  python probe_pcm_fuel_dids.py COM27
  python probe_pcm_fuel_dids.py COM27 --extended   # enter session 0x03 first
"""

import argparse
import re
import sys
import time

import serial

FRAME_RE = re.compile(
    r"ID=0x(?P<id>[0-9A-Fa-f]+)\s+DLC=(?P<dlc>\d+)\s+DATA=(?P<data>[0-9A-Fa-f ]+)"
)

REQ = 0x18DA10F1
RESP = "18DAF110"

# did, name, expected data bytes, decode hint
CANDIDATES = [
    ("03C2", "VCV duty cycle (1B)", 1, lambda b: f"{b[0] * 100 / 255:.1f}%"),
    ("03C3", "PCV duty cycle (1B)", 1, lambda b: f"{b[0] * 100 / 255:.1f}%"),
    (
        "03DC",
        "Rail pressure desired (2B)",
        2,
        lambda b: f"raw=0x{(b[0] << 8) | b[1]:04X} ({(b[0] << 8) | b[1]})",
    ),
    (
        "F423",
        "Rail pressure measured (2B)",
        2,
        lambda b: f"raw=0x{(b[0] << 8) | b[1]:04X} ({(b[0] << 8) | b[1]})",
    ),
    ("1297", "PCV (2B)", 2, lambda b: f"{((b[0] << 8) | b[1]) * 100 / 65535:.1f}%"),
    ("1298", "VCV (2B)", 2, lambda b: f"{((b[0] << 8) | b[1]) * 100 / 65535:.1f}%"),
    (
        "0376",
        "Rail pressure low-range sensor",
        2,
        lambda b: f"{((b[0] << 8) | b[1]) * 0.004887585532746823:.3f} V",
    ),
    (
        "0377",
        "Rail pressure high-range sensor",
        2,
        lambda b: f"{((b[0] << 8) | b[1]) * 0.004887585532746823:.3f} V",
    ),
    (
        "1670",
        "Rail pressure sensor (2B)",
        2,
        lambda b: f"{((b[0] << 8) | b[1]) * 7.8125 / 100000:.1f} bar",
    ),
    (
        "12D4",
        "Rail pressure sensor voltage",
        2,
        lambda b: f"{((b[0] << 8) | b[1]) * 0.0048828125:.3f} V",
    ),
    (
        "0324",
        "Rail pressure sensor (0324)",
        2,
        lambda b: f"{((b[0] << 8) | b[1])} counts",
    ),
    ("041F", "Low pressure pump desired", 1, lambda b: f"raw={b[0]}"),
    (
        "F40A",
        "Rail pressure gauge (J1979 FF PID 0A)",
        1,
        lambda b: f"{b[0] * 3 / 100:.1f} kPa?? raw={b[0]}",
    ),
    (
        "168E",
        "Fuel rail temp before FMEM (L319 MY05 V6DIESEL)",
        1,
        lambda b: f"{b[0] * 1.111111 - 144:.1f} C",
    ),
    (
        "12D5",
        "Fuel rail temperature (not MY05 diesel qualified)",
        2,
        lambda b: f"raw=0x{(b[0] << 8) | b[1]:04X}",
    ),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port", nargs="?", default="COM27")
    ap.add_argument(
        "--extended", action="store_true", help="send 10 03 extended session first"
    )
    ap.add_argument("--timeout", type=float, default=1.2)
    args = ap.parse_args()

    s = serial.Serial(args.port, 115200, timeout=0.1)
    time.sleep(0.4)
    # quiet the interface and set up the known wiring
    for cmd in ("mode normal", "speed 500", "filter diag"):
        s.write((cmd + "\n").encode())
        s.flush()
        time.sleep(0.2)
    s.write(b"pins 27 26\n")
    s.flush()
    time.sleep(0.3)
    while s.in_waiting:
        s.readline()

    def read_response(timeout):
        frames = []
        t0 = time.time()
        while time.time() - t0 < timeout:
            raw = s.readline()
            if not raw:
                continue
            line = raw.decode("utf-8", errors="replace").strip()
            m = FRAME_RE.search(line)
            if not m:
                continue
            if m.group("id").upper() != RESP:
                continue
            data = [int(x, 16) for x in m.group("data").split()]
            frames.append(data)
            # single frame positive/negative response
            if data and (data[0] & 0xF0) == 0x00:
                n = data[0] & 0x0F
                return data[1 : 1 + n]
            if data and (data[0] & 0xF0) == 0x10:
                return data  # multi-frame: caller handles
        return None

    def send(payload):
        pci = len(payload)
        frame = [pci] + payload
        frame += [0] * (8 - len(frame))
        cmd = f"tx {REQ:X} " + " ".join(f"{b:02X}" for b in frame[:8])
        s.write((cmd + "\n").encode())
        s.flush()

    if args.extended:
        send([0x10, 0x03])
        resp = read_response(1.5)
        print(
            "session 10 03 ->",
            " ".join(f"{b:02X}" for b in resp) if resp else "no response",
        )
        time.sleep(0.2)

    for did, name, nbytes, decode in CANDIDATES:
        hi, lo = int(did[:2], 16), int(did[2:], 16)
        send([0x22, hi, lo])
        resp = read_response(args.timeout)
        if not resp:
            print(f"22 {did} {name:38s} -> NO RESPONSE")
            continue
        if len(resp) >= 3 and resp[0] == 0x7F:
            nrc = resp[2]
            meaning = {
                0x31: "requestOutOfRange",
                0x11: "serviceNotSupported",
                0x12: "subFunctionNotSupported",
                0x13: "incorrectMessageLength",
                0x22: "conditionsNotCorrect",
                0x33: "securityAccessDenied",
            }.get(nrc, "?")
            print(f"22 {did} {name:38s} -> NEGATIVE 7F 22 {nrc:02X} ({meaning})")
            continue
        if resp[0] == 0x62 and resp[1] == hi and resp[2] == lo:
            body = resp[3:]
            try:
                dec = decode(body)
            except Exception as ex:
                dec = f"decode error {ex}"
            print(
                f"22 {did} {name:38s} -> OK bytes={len(body)} {' '.join(f'{b:02X}' for b in body)}  {dec}"
            )
        else:
            print(
                f"22 {did} {name:38s} -> UNEXPECTED {' '.join(f'{b:02X}' for b in resp)}"
            )
        time.sleep(0.15)

    if args.extended:
        send([0x10, 0x01])
        read_response(1.0)
        print("returned to default session")

    s.close()


if __name__ == "__main__":
    main()
