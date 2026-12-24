#!/usr/bin/env python3
"""Read-only UDS identity / DTC / DID reader for Discovery 3 (L319) modules.

29-bit physical addressing follows the JLR VERONA convention proven for the
PCM on this vehicle: PCM.exml declares srcId=0x18, targetId=0x10, and the live
pair is request 0x18DA10F1 / response 0x18DAF110. Request and response IDs put
the target address in the 0x18DAttF1 / 0x18DAF1tt slots.

Presets:
  pcm  0x18DA10F1 / 0x18DAF110  (verified live on this vehicle)
  tcm  0x18DA18F1 / 0x18DAF118  (JLR/Ford 29-bit convention, NOT yet confirmed here)
  abs  0x18DA28F1 / 0x18DAF128  (JLR/Ford 29-bit convention, NOT yet confirmed here)

Confirm each new module with an identity read first. A positive response proves
the address. A negative response (0x7F) also proves a module answered at that
target address. Silence proves nothing until the adapter and ignition are confirmed.

READ-ONLY: this script sends only 0x22 (ReadDataByIdentifier) and read-only 0x19
DTC services (0x02 mask, 0x03 snapshot IDs, 0x04 snapshot, 0x06 extended record).
It never sends session
change (0x10), security access (0x27), writes (0x2E/0x2F/0x3D), clear DTC
(0x14), reset (0x11), routine control (0x31), tester present (0x3E), or
transfer services (0x34-0x37).

Usage:
  python uds_module.py --self-test
  python uds_module.py --port COM27 --module tcm --ident --dtc
  python uds_module.py --port COM27 --module abs --did F188,F190
  python uds_module.py --port COM27 --tx-id 18DA18F1 --rx-id 18DAF118 --ident
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time

try:
    import serial
except ImportError:
    sys.exit("pyserial required: pip install pyserial")

FRAME_RE = re.compile(
    r"ID=0x(?P<id>[0-9A-Fa-f]+)\s+DLC=(?P<dlc>\d+)\s+DATA="
    r"(?P<data>[0-9A-Fa-f ]+?)(?:\s+EXT)?\s*$"
)

# SDD L319_200400 EXMLs (VERONA, 29-bit physical): request 0x18DA<target>F1,
# response 0x18DAF1<target>. PCM 0x10 verified live; others are SDD-defined
# candidates until the vehicle identity reply confirms them. 125K modules are
# MS-CAN: pass --speed 125. Names follow SDD moduletype; ATCM = All Terrain
# Control Module (0x1C), TCCM = Transfer Case Control Module (0x19).
_MODULE_SPECS = [
    ("pcm", 0x10, 500, "PCM, verified live"),
    ("tcm", 0x18, 500, "TCM (transmission), MY05 EXML"),
    ("tccm", 0x19, 500, "TCCM transfer case, separate from ATCM"),
    ("rdcm", 0x1A, 500, "RDCM rear differential control module"),
    (
        "atcm",
        0x1C,
        500,
        "ATCM All Terrain Control Module; earlier NNV502670 responder here",
    ),
    ("vdm", 0x20, 500, "VDM vehicle dynamics module (ABS/DSC side per SDD)"),
    ("pbm", 0x2A, 500, "PBM park brake module"),
    ("rlm", 0x2B, 500, "RLM ride level / air suspension module"),
    ("sasm", 0x32, 500, "SASM steering angle sensor module"),
    ("rcm", 0x58, 500, "RCM restraints control module"),
    ("ipc", 0x60, 500, "IPC instrument panel cluster"),
    ("flm", 0x70, 500, "FLM front lighting module"),
    ("ccm", 0x15, 500, "CCM cruise control module"),
    ("bcm", 0x52, 125, "BCM body control module (MS-CAN)"),
    ("acm", 0x80, 125, "ACM audio/control module (MS-CAN)"),
    ("aam", 0x86, 125, "AAM audio amplifier module (MS-CAN)"),
    ("ahcm", 0x0F, 125, "AHCM (MS-CAN)"),
    ("dacmc", 0x8D, 125, "DACMC (MS-CAN)"),
    ("hvac", 0x98, 125, "HVAC module (MS-CAN)"),
    ("pam", 0xB2, 125, "PAM parking aid module (MS-CAN)"),
    ("rem", 0x8B, 125, "REM (MS-CAN)"),
    ("srm", 0x81, 125, "SRM (MS-CAN)"),
    ("tel", 0x90, 125, "TEL telephone module (MS-CAN)"),
    ("tmc", 0x67, 125, "TMC (MS-CAN)"),
    ("tpm", 0xDA, 125, "TPM tyre pressure module (MS-CAN)"),
    ("tvm", 0x87, 125, "TVM (MS-CAN)"),
]
MODULES = {
    name: (
        0x18DA0000 | (target << 8) | 0xF1,
        0x18DAF100 | target,
        f"{label}; SDD target 0x{target:02X}, {kbps}K; verify live",
    )
    for name, target, kbps, label in _MODULE_SPECS
}

# Identity DIDs that worked or were probed on the PCM. Other modules may reject some.
IDENT_DIDS = [
    "F180",
    "F181",
    "F187",
    "F188",
    "F189",
    "F18A",
    "F18B",
    "F18C",
    "F190",
    "F191",
    "F192",
    "F193",
    "F194",
    "F195",
    "F197",
]

NRC_NAMES = {
    0x11: "serviceNotSupported",
    0x12: "subFunctionNotSupported",
    0x13: "incorrectMessageLengthOrInvalidFormat",
    0x14: "responseTooLong",
    0x22: "conditionsNotCorrect",
    0x31: "requestOutOfRange",
    0x33: "securityAccessDenied",
    0x35: "invalidKey",
    0x36: "exceededNumberOfAttempts",
    0x37: "requiredTimeDelayNotExpired",
    0x7E: "subFunctionNotSupportedInActiveSession",
    0x7F: "serviceNotSupportedInActiveSession",
    0x78: "requestCorrectlyReceivedResponsePending",
}


def fmt(resp) -> str | None:
    if resp is None:
        return None
    return " ".join(f"{b:02X}" for b in resp)


def ascii_text(data: bytes) -> str:
    return "".join(chr(b) if 32 <= b < 127 else "." for b in data)


def decode_dtc(b0: int, b1: int, b2: int) -> dict:
    """Decode a 3-byte UDS DTC (2-byte SAE DTC + failure type byte)."""
    cats = "PCBU"
    cat = cats[(b0 >> 6) & 0x03]
    code = f"{cat}{(b0 >> 4) & 0x03}{b0 & 0x0F:X}{(b1 >> 4) & 0x0F:X}{b1 & 0x0F:X}"
    return {
        "code": code,
        "failure_type": f"0x{b2:02X}",
        "raw": f"{b0:02X} {b1:02X} {b2:02X}",
    }


def parse_dtc_response(resp: list[int] | None) -> dict:
    """Parse UDS 0x59 0x02 response into DTC records with status bytes."""
    if resp is None:
        return {"status": "no_response", "dtcs": []}
    if resp[0] == 0x7F:
        return {
            "status": "negative",
            "nrc": f"0x{resp[2]:02X}" if len(resp) > 2 else None,
            "meaning": NRC_NAMES.get(resp[2] if len(resp) > 2 else 0, "?"),
            "raw": fmt(resp),
            "dtcs": [],
        }
    if len(resp) < 3 or resp[:2] != [0x59, 0x02] or (len(resp) - 3) % 4:
        return {"status": "unexpected", "raw": fmt(resp), "dtcs": []}
    mask = resp[2]
    dtcs = []
    off = 3
    while off + 4 <= len(resp):
        b0, b1, b2, st = resp[off : off + 4]
        item = decode_dtc(b0, b1, b2)
        item["status_byte"] = f"0x{st:02X}"
        dtcs.append(item)
        off += 4
    return {
        "status": "ok",
        "availability_mask": f"0x{mask:02X}",
        "raw": fmt(resp),
        "dtcs": dtcs,
    }


def parse_record_response(resp: list[int] | None, subfunction: int) -> dict:
    """Best-effort parse for UDS 19 03/04/06; always retain complete raw bytes."""
    result = {
        "status": "no_response" if resp is None else "unexpected",
        "subfunction": f"0x{subfunction:02X}",
        "raw": fmt(resp),
        "records": [],
    }
    if resp is None:
        return result
    if resp[:1] == [0x7F]:
        nrc = resp[2] if len(resp) > 2 else None
        result.update(
            status="negative",
            nrc=f"0x{nrc:02X}" if nrc is not None else None,
            meaning=NRC_NAMES.get(nrc, "?"),
        )
        return result
    if len(resp) < 2 or resp[:2] != [0x59, subfunction]:
        return result
    result["status"] = "ok"
    body = resp[2:]
    if subfunction == 0x03:
        if len(body) % 4:
            result["status"] = "unparsed"
            return result
        for off in range(0, len(body), 4):
            result["records"].append(
                {
                    "dtc": decode_dtc(*body[off : off + 3]),
                    "record": body[off + 3],
                }
            )
    elif len(body) >= 4:
        # 19 04/06 shape varies by ECU; treat DTC/status/record as header,
        # and preserve trailing bytes without asserting their DID layout.
        result["records"].append(
            {
                "dtc": decode_dtc(*body[:3]),
                "status_byte": f"0x{body[3]:02X}",
                "record": body[4] if len(body) > 4 else None,
                "data_hex": fmt(body[5:]) if len(body) > 5 else "",
            }
        )
    else:
        result["status"] = "unparsed"
    return result


def describe_did(resp: list[int] | None, hi: int, lo: int) -> dict:
    if resp is None:
        return {"status": "no_response"}
    if resp[0] == 0x7F:
        nrc = resp[2] if len(resp) > 2 else None
        return {
            "status": "negative",
            "nrc": f"0x{nrc:02X}" if nrc is not None else None,
            "meaning": NRC_NAMES.get(nrc, "?"),
            "raw": fmt(resp),
        }
    if len(resp) >= 3 and resp[0] == 0x62 and resp[1] == hi and resp[2] == lo:
        body = resp[3:]
        return {
            "status": "ok",
            "data_hex": fmt(body) if body else "",
            "data_ascii": ascii_text(bytes(body)),
            "raw": fmt(resp),
        }
    return {"status": "unexpected", "raw": fmt(resp)}


class ModuleProbe:
    """Single-request UDS probe with ISO-TP multi-frame response support."""

    def __init__(self, port, tx_id, rx_id, baud=115200, speed=500, pins=(27, 26)):
        self.tx_id = tx_id
        self.rx_id = rx_id
        self.rx_id_text = f"{rx_id:X}"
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
        line = f"tx {self.tx_id:X} " + " ".join(f"{b:02X}" for b in frame[:8]) + "\n"
        self.ser.write(line.encode())
        self.ser.flush()

    def send_flow_control(self):
        self.ser.write(f"tx {self.tx_id:X} 30 00 00 00 00 00 00 00\n".encode())
        self.ser.flush()

    def recv_response(self, timeout=1.5):
        t0 = time.monotonic()
        buf = []
        total = None
        seq = 1
        while time.monotonic() - t0 < timeout:
            raw = self.ser.readline()
            if not raw:
                continue
            m = FRAME_RE.search(raw.decode("utf-8", errors="replace"))
            if not m or m.group("id").upper() != self.rx_id_text:
                continue
            try:
                d = [int(x, 16) for x in m.group("data").split()]
            except ValueError:
                continue
            if not d or len(d) != int(m.group("dlc")) or len(d) > 8:
                raise ValueError("Invalid DLC on diagnostic reply")
            pci = d[0] & 0xF0
            if pci == 0x00:
                if total is not None or not 0 < d[0] < len(d):
                    raise ValueError("Unexpected or truncated single frame")
                return d[1 : 1 + (d[0] & 0x0F)]
            if pci == 0x10:
                if total is not None or len(d) != 8:
                    raise ValueError("Unexpected or truncated first frame")
                total = ((d[0] & 0x0F) << 8) | d[1]
                if total < 8:
                    raise ValueError("Invalid ISO-TP length")
                buf = d[2:8]
                self.send_flow_control()
            elif pci == 0x20 and total is not None:
                if d[0] != 0x20 + seq or len(d) - 1 < min(7, total - len(buf)):
                    raise ValueError("Missing or truncated consecutive frame")
                seq = (seq + 1) % 16
                buf.extend(d[1:])
                if len(buf) >= total:
                    return buf[:total]
        if total is not None:
            raise TimeoutError(f"Incomplete ISO-TP response: {len(buf)}/{total} bytes")
        return None

    def did(self, did_hex: str, timeout=1.5):
        hi, lo = int(did_hex[:2], 16), int(did_hex[2:], 16)
        self.drain()
        self.send_raw_payload([0x22, hi, lo])
        return self.recv_response(timeout)

    def dtc(self, timeout=1.5):
        self.drain()
        self.send_raw_payload([0x19, 0x02, 0xFF])
        return self.recv_response(timeout)

    def report(self, payload, timeout=1.5):
        self.drain()
        self.send_raw_payload(payload)
        return self.recv_response(timeout)

    def close(self):
        try:
            self.ser.write(b"mode listen\nfilter all\n")
            self.ser.flush()
        finally:
            self.ser.close()


def self_test() -> int:
    # DTC decode: P0087 = 00 87 + failure type byte; P2290 = 22 90.
    item = decode_dtc(0x00, 0x87, 0x16)
    assert item["code"] == "P0087", item
    item = decode_dtc(0x22, 0x90, 0x00)
    assert item["code"] == "P2290", item
    # A 59 02 response with one DTC and a status byte.
    resp = parse_dtc_response([0x59, 0x02, 0xFF, 0x00, 0x87, 0x16, 0x2F])
    assert resp["status"] == "ok", resp
    assert resp["dtcs"][0]["code"] == "P0087", resp
    assert resp["dtcs"][0]["status_byte"] == "0x2F", resp
    snapids = parse_record_response([0x59, 0x03, 0x00, 0x87, 0x16, 0x02], 0x03)
    assert snapids["status"] == "ok" and snapids["records"][0]["record"] == 2, snapids
    snap = parse_record_response([0x59, 0x04, 0x00, 0x87, 0x16, 0x2F, 0x02, 0xAA], 0x04)
    assert snap["status"] == "ok" and snap["raw"] == "59 04 00 87 16 2F 02 AA", snap
    ext = parse_record_response([0x59, 0x06, 0x22, 0x90, 0x00, 0x2F, 0x01], 0x06)
    assert ext["status"] == "ok" and ext["records"][0]["dtc"]["code"] == "P2290", ext
    odd = parse_record_response([0x59, 0x03, 0x01], 0x03)
    assert odd["status"] == "unparsed" and odd["raw"] == "59 03 01", odd
    # Negative response.
    neg = parse_dtc_response([0x7F, 0x19, 0x11])
    assert neg["status"] == "negative" and neg["meaning"] == "serviceNotSupported", neg
    # DID positive response.
    d = describe_did([0x62, 0xF1, 0x88, 0x4E, 0x4E], 0xF1, 0x88)
    assert d["status"] == "ok" and d["data_ascii"] == "NN", d
    print("self-test OK")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Read-only UDS identity/DTC/DID reader for L319 modules"
    )
    ap.add_argument("--port", default=None, help="serial port, e.g. COM27")
    ap.add_argument("--module", choices=sorted(MODULES), help="module preset")
    ap.add_argument("--tx-id", help="override TX CAN ID (hex)")
    ap.add_argument("--rx-id", help="override RX CAN ID (hex)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--speed", type=int, default=500)
    ap.add_argument("--pins", default="27,26", help="TX,RX GPIO pins")
    ap.add_argument("--ident", action="store_true", help="read identity DID list")
    ap.add_argument("--did", help="comma-separated DID list (hex), e.g. F188,F190")
    ap.add_argument("--dtc", action="store_true", help="read DTCs (19 02 FF)")
    ap.add_argument("--snapids", action="store_true", help="DTC snapshot IDs (19 03)")
    ap.add_argument(
        "--snapshot",
        action="append",
        default=[],
        metavar="DTC:REC",
        help="snapshot record by DTC (19 04), DTC 6 hex",
    )
    ap.add_argument(
        "--extrecord",
        action="append",
        default=[],
        metavar="DTC:REC",
        help="extended DTC record (19 06), DTC 6 hex",
    )
    ap.add_argument("--timeout", type=float, default=1.5)
    ap.add_argument("--json", action="store_true", help="emit JSON only")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    if args.module:
        tx_id, rx_id, note = MODULES[args.module]
    elif args.tx_id:
        tx_id = int(args.tx_id, 16)
        rx_id = int(args.rx_id, 16) if args.rx_id else tx_id + 8
        note = "manual override"
    else:
        tx_id, rx_id, note = MODULES["pcm"]

    dids = []
    if args.ident:
        dids += IDENT_DIDS
    if args.did:
        dids += [d.strip().upper() for d in args.did.split(",") if d.strip()]
    dids = list(dict.fromkeys(dids))

    if not dids and not (args.dtc or args.snapids or args.snapshot or args.extrecord):
        ap.error("choose --ident, --did, --dtc, --snapids, --snapshot, or --extrecord")

    if not args.port:
        ap.error("--port is required on the vehicle")

    pins = tuple(int(p) for p in args.pins.split(","))
    probe = ModuleProbe(args.port, tx_id, rx_id, args.baud, args.speed, pins)
    result = {
        "module": args.module or "manual",
        "tx_id": f"0x{tx_id:X}",
        "rx_id": f"0x{rx_id:X}",
        "note": note,
        "dids": {},
        "dtc": None,
    }
    try:
        if not args.json:
            print(f"module={result['module']} TX=0x{tx_id:X} RX=0x{rx_id:X} ({note})")
        for did in dids:
            if len(did) != 4:
                continue
            hi, lo = int(did[:2], 16), int(did[2:], 16)
            resp = probe.did(did, args.timeout)
            result["dids"][did] = describe_did(resp, hi, lo)
            if not args.json:
                d = result["dids"][did]
                line = f"22 {did}: {d['status']}"
                if d["status"] == "ok":
                    line += f" hex={d['data_hex']} ascii={d['data_ascii']}"
                elif d["status"] == "negative":
                    line += f" nrc={d['nrc']} ({d['meaning']})"
                elif "raw" in d:
                    line += f" raw={d['raw']}"
                print(line)
        if args.dtc:
            resp = probe.dtc(args.timeout)
            result["dtc"] = parse_dtc_response(resp)
            if not args.json:
                d = result["dtc"]
                print(f"19 02 FF: {d['status']} raw={d.get('raw')}")
                for item in d.get("dtcs", []):
                    print(
                        f"  {item['code']} status={item['status_byte']} ftb={item['failure_type']}"
                    )
        if args.snapids:
            resp = probe.report([0x19, 0x03], args.timeout)
            result["snapids"] = parse_record_response(resp, 0x03)
            if not args.json:
                print(
                    f"19 03: {result['snapids']['status']} raw={result['snapids']['raw']}"
                )
        for label, svc, items in (
            ("snapshot", 0x04, args.snapshot),
            ("extrecord", 0x06, args.extrecord),
        ):
            for item in items:
                try:
                    dtc, rec = item.split(":", 1)
                    db = bytes.fromhex(dtc)
                    if len(db) != 3:
                        raise ValueError
                    rc = int(rec, 16)
                except ValueError:
                    ap.error(f"bad {label} value {item}; use DTC(6 hex):REC(hex)")
                resp = probe.report([0x19, svc] + list(db) + [rc], args.timeout)
                key = f"{label}:{dtc}:{rec}"
                result.setdefault(label, {})[key] = parse_record_response(resp, svc)
                if not args.json:
                    parsed = result[label][key]
                    print(
                        f"19 {svc:02X} {dtc} {rec}: {parsed['status']} raw={parsed['raw']}"
                    )
        if args.json:
            print(json.dumps(result, indent=2))
    finally:
        probe.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
