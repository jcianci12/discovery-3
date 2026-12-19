#!/usr/bin/env python3
"""Read PCM DIDs/DTCs over the 29-bit UDS pair found on 2026-12-19:
request 0x18DA10F1, response 0x18DAF110 (verified 2026-12-19, F188 NNV505100).
"""

import re
import sys
import time

import serial

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM27"
REQ = 0x18DA10F1
RESP = 0x18DAF110
FRAME_RE = re.compile(
    r"ID=0x(?P<id>[0-9A-Fa-f]+)\s+DLC=(?P<dlc>\d+)\s+DATA=(?P<data>[0-9A-Fa-f ]+)"
)


def main():
    s = serial.Serial(PORT, 115200, timeout=0.2)
    # Reset into a known state: default pins 5/4 listen-only, so config commands
    # are not competing with a CAN frame flood on pins 27/26.
    s.setDTR(False)
    s.setRTS(True)
    time.sleep(0.15)
    s.setRTS(False)
    time.sleep(2.2)
    while s.in_waiting:
        s.readline()
    for cmd in ("mode normal", "speed 500"):
        s.write((cmd + "\n").encode())
        s.flush()
        time.sleep(0.35)
    s.write(b"pins 27 26\n")
    s.flush()
    time.sleep(0.4)
    while s.in_waiting:
        s.readline()

    def send_req(data_bytes):
        # data_bytes excludes PCI; add single-frame PCI length
        payload = [len(data_bytes)] + data_bytes
        payload += [0] * (8 - len(payload))
        cmd = "tx %X %s" % (REQ, " ".join(f"{b:02X}" for b in payload))
        s.write((cmd + "\n").encode())
        s.flush()
        print("TX:", " ".join(f"{b:02X}" for b in payload))

    def read_iso_tp(timeout=2.5):
        payload = []
        total = None
        seq = 1
        t0 = time.time()
        while time.time() - t0 < timeout:
            raw = s.readline()
            if not raw:
                continue
            line = raw.decode("utf-8", errors="replace").strip()
            m = FRAME_RE.search(line)
            if not m:
                continue
            if int(m.group("id"), 16) != RESP:
                continue
            data = [int(x, 16) for x in m.group("data").split()]
            if not data:
                continue
            pci = data[0]
            if (pci & 0xF0) == 0x00:  # single frame
                n = pci & 0x0F
                payload = data[1 : 1 + n]
                print("RX SF:", " ".join(f"{b:02X}" for b in payload))
                return payload
            if (pci & 0xF0) == 0x10:  # first frame
                total = ((pci & 0x0F) << 8) | data[1]
                payload = data[2 : 2 + (8 - 2)]
                print(
                    "RX FF: len=%d bytes=%s"
                    % (total, " ".join(f"{b:02X}" for b in payload))
                )
                # immediate flow control (CTS, BS=0, ST=0)
                cmd = "tx %X 30 00 00 00 00 00 00 00" % REQ
                s.write((cmd + "\n").encode())
                s.flush()
                continue
            if (pci & 0xF0) == 0x20:  # consecutive frame
                cnt = pci & 0x0F
                payload.extend(data[1:])
                print("RX CF %d: %s" % (cnt, " ".join(f"{b:02X}" for b in data[1:])))
                if total is not None and len(payload) >= total:
                    payload = payload[:total]
                    print("RX ALL:", " ".join(f"{b:02X}" for b in payload))
                    return payload
        print("TIMEOUT payload so far:", " ".join(f"{b:02X}" for b in payload))
        return payload

    print("\n=== F188 software data ===")
    send_req([0x22, 0xF1, 0x88])
    p = read_iso_tp()
    if p and len(p) >= 3 and p[0] == 0x62:
        print("F188 ASCII:", bytes(p[3:]).decode("ascii", "replace"))

    print("\n=== DTC reportDTCByStatusMask (19 02 FF) ===")
    send_req([0x19, 0x02, 0xFF])
    p = read_iso_tp()
    if p:
        print("DTC payload:", " ".join(f"{b:02X}" for b in p))
        if p[0] == 0x59:
            # 59 subfunc availabilityMask, then DTC 3-byte records + status byte (if present)
            body = p[2:]
            for i in range(0, len(body) - 3, 4):
                rec = body[i : i + 4]
                print("  DTC rec:", " ".join(f"{b:02X}" for b in rec))

    print("\n=== supported DTCs (19 0A) ===")
    send_req([0x19, 0x0A])
    p = read_iso_tp()
    if p:
        print("payload:", " ".join(f"{b:02X}" for b in p))

    s.close()


if __name__ == "__main__":
    main()
