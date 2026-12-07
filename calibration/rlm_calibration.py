#!/usr/bin/env python3
"""
Discovery 3 / L319 RLM calibration harness.

This is intentionally conservative:
  - MY2007 defaults to the SDD/VERONA 29-bit RLM address.
  - J2534 log replay is dry-run unless --execute is supplied.
  - Write-like UDS services are skipped unless --allow-writes is supplied.

Workflow:
  1. Install the J2534 proxy in the SDD VM.
  2. Run the SDD air suspension calibration once.
  3. Copy C:\\j2534_proxy_log.txt out of the VM.
  4. Parse/dry-run/replay the captured UDS sequence with this script.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from uds_rlm import ISOTP, LilyGOCAN, UDSClient


READ_ONLY_SERVICES = {0x10, 0x22, 0x27, 0x3E, 0x85}
WRITE_LIKE_SERVICES = {0x11, 0x14, 0x2E, 0x2F, 0x31}

SERVICE_NAMES = {
    0x10: "DiagnosticSessionControl",
    0x11: "ECUReset",
    0x14: "ClearDiagnosticInformation",
    0x22: "ReadDataByIdentifier",
    0x27: "SecurityAccess",
    0x2E: "WriteDataByIdentifier",
    0x2F: "InputOutputControlByIdentifier",
    0x31: "RoutineControl",
    0x3E: "TesterPresent",
    0x85: "ControlDTCSetting",
}


@dataclass(frozen=True)
class RLMProfile:
    name: str
    tx_id: int
    rx_id: int
    extended: bool
    can_speed: int
    description: str


PROFILES = {
    "my2007": RLMProfile(
        name="my2007",
        tx_id=0x18DA2B33,
        rx_id=0x18DA332B,
        extended=True,
        can_speed=500,
        description="L319 MY05-MY09 RLM_SYSTEM_A_1, VERONA 29-bit fixed",
    ),
    "my2010": RLMProfile(
        name="my2010",
        tx_id=0x7D3,
        rx_id=0x7DB,
        extended=False,
        can_speed=500,
        description="L319 MY10+ RLM_SYSTEM_A_2, 11-bit normal",
    ),
    "my2010-reversed": RLMProfile(
        name="my2010-reversed",
        tx_id=0x7DB,
        rx_id=0x7D3,
        extended=False,
        can_speed=500,
        description="L319 MY10+ RLM_SYSTEM_A_2, 11-bit reversed candidate",
    ),
    "ms125-742": RLMProfile(
        name="ms125-742",
        tx_id=0x742,
        rx_id=0x74A,
        extended=False,
        can_speed=125,
        description="11-bit RLM candidate on MS-CAN 125kbps",
    ),
    "hs500-740": RLMProfile(
        name="hs500-740",
        tx_id=0x740,
        rx_id=0x748,
        extended=False,
        can_speed=500,
        description="Common Ford/JLR 11-bit physical request candidate",
    ),
    "hs500-720": RLMProfile(
        name="hs500-720",
        tx_id=0x720,
        rx_id=0x728,
        extended=False,
        can_speed=500,
        description="11-bit diagnostic candidate",
    ),
    "hs500-760": RLMProfile(
        name="hs500-760",
        tx_id=0x760,
        rx_id=0x768,
        extended=False,
        can_speed=500,
        description="11-bit diagnostic candidate",
    ),
}


CALIBRATION_DIDS = {
    0xF190: "VIN",
    0xF188: "Software part number",
    0xF113: "Application data",
    0xF18C: "ECU serial / manufacturing data",
    0xD100: "ECU operating data",
    0x3B03: "RLM calibration value",
    0x3B04: "RLM calibration value",
    0x3B05: "RLM calibration value",
    0x3B06: "RLM calibration value",
    0x3B07: "RLM calibration value",
    0x3B42: "RLM calibration value",
    0x3B51: "RLM status/configuration",
    0x3B56: "Target height",
    0x3B6E: "RLM calibration value",
    0x3B6F: "RLM calibration value",
    0x3B70: "RLM calibration value",
    0x3B71: "RLM calibration value",
    0x3B72: "RLM calibration value",
    0x3B73: "RLM calibration value",
}


WRITE_RE = re.compile(r"PassThruWriteMsgs\(ChannelID=(\d+) NumMsgs=(\d+) Timeout=(\d+)\)")
MSG_RE = re.compile(
    r"msg\[(\d+)\] ProtocolID=0x([0-9A-Fa-f]+).*?TxFlags=0x([0-9A-Fa-f]+).*?DataSize=(\d+)"
)
HEX_RE = re.compile(r"\b[0-9A-Fa-f]{2}\b")


@dataclass
class CapturedWrite:
    index: int
    protocol: int
    tx_flags: int
    size: int
    raw: bytes
    can_id: int | None
    payload: bytes

    @property
    def service(self) -> int | None:
        return self.payload[0] if self.payload else None

    @property
    def service_name(self) -> str:
        if self.service is None:
            return ""
        return SERVICE_NAMES.get(self.service, f"0x{self.service:02X}")

    @property
    def is_write_like(self) -> bool:
        return self.service in WRITE_LIKE_SERVICES


def hex_bytes(data: bytes) -> str:
    return " ".join(f"{b:02X}" for b in data)


def strip_can_id_and_isotp(data: bytes) -> tuple[int | None, bytes]:
    """Return (CAN ID, UDS payload), accepting common J2534/ISO-TP layouts."""
    can_id = None
    payload = data

    if len(payload) >= 5:
        candidate = int.from_bytes(payload[:4], "big")
        if candidate <= 0x1FFFFFFF:
            can_id = candidate
            payload = payload[4:]

    if payload:
        first = payload[0]
        pci_type = first & 0xF0
        if pci_type == 0x00 and (first & 0x0F) <= 7 and len(payload) >= 1 + (first & 0x0F):
            payload = payload[1 : 1 + (first & 0x0F)]
        elif pci_type == 0x10 and len(payload) >= 2:
            total = ((first & 0x0F) << 8) | payload[1]
            payload = payload[2 : 2 + min(total, len(payload) - 2)]

    return can_id, payload


def parse_j2534_log(path: Path) -> list[CapturedWrite]:
    entries: list[CapturedWrite] = []
    current: dict[str, int] | None = None
    hex_buf: list[int] = []
    msg_counter = 0

    def finish() -> None:
        nonlocal current, hex_buf, msg_counter
        if current is not None and hex_buf:
            raw = bytes(hex_buf[: current["size"]])
            can_id, payload = strip_can_id_and_isotp(raw)
            msg_counter += 1
            entries.append(
                CapturedWrite(
                    index=msg_counter,
                    protocol=current["protocol"],
                    tx_flags=current["tx_flags"],
                    size=current["size"],
                    raw=raw,
                    can_id=can_id,
                    payload=payload,
                )
            )
        current = None
        hex_buf = []

    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if WRITE_RE.search(line):
            finish()
            continue

        msg = MSG_RE.search(line)
        if msg:
            finish()
            current = {
                "protocol": int(msg.group(2), 16),
                "tx_flags": int(msg.group(3), 16),
                "size": int(msg.group(4)),
            }
            continue

        if current is not None and ("Data[" in line or hex_buf):
            found = HEX_RE.findall(line.split(":", 1)[-1] if ":" in line else line)
            if found:
                hex_buf.extend(int(x, 16) for x in found)
            elif hex_buf:
                finish()

    finish()
    return entries


def summarize_entries(entries: list[CapturedWrite]) -> None:
    print(f"writes: {len(entries)}")
    for entry in entries:
        can = f" CAN=0x{entry.can_id:X}" if entry.can_id is not None else ""
        marker = "WRITE" if entry.is_write_like else "READ "
        print(
            f"{entry.index:04d} {marker} proto=0x{entry.protocol:X} flags=0x{entry.tx_flags:X}"
            f"{can} svc={entry.service_name:<32} payload={hex_bytes(entry.payload)} raw={hex_bytes(entry.raw)}"
        )


def connect(profile: RLMProfile, args: argparse.Namespace) -> tuple[LilyGOCAN, UDSClient]:
    can = LilyGOCAN(
        port=args.port,
        baud=args.baud,
        tx_pin=args.tx_pin,
        rx_pin=args.rx_pin,
        speed=profile.can_speed,
    )
    if not can.connect():
        raise RuntimeError(f"Could not open {args.port}")
    isotp = ISOTP(can, profile.tx_id, profile.rx_id, extended=profile.extended)
    return can, UDSClient(isotp, verbose=True)


def send_payload(uds: UDSClient, payload: bytes):
    if not payload:
        return None
    return uds._send_request(payload[0], payload[1:])


def probe(profile: RLMProfile, args: argparse.Namespace) -> int:
    print(f"Profile: {profile.name} - {profile.description}")
    print(f"TX=0x{profile.tx_id:X} RX=0x{profile.rx_id:X} extended={profile.extended}")
    can, uds = connect(profile, args)
    try:
        print("\n== TesterPresent ==")
        uds.tester_present(timeout=1.5)

        print("\n== Extended session ==")
        uds.diagnostic_session_control(0x03)

        print("\n== Read known IDs ==")
        for did in [0xF190, 0xF188, 0xF113, 0xF18C, 0xD100, 0x3B51, 0x3B08]:
            uds.read_data_by_identifier(did)
            time.sleep(0.05)

        print("\n== Security seed probes ==")
        for level in [1, 3, 5]:
            uds.security_access_request_seed(level)
            time.sleep(0.05)
    finally:
        can.disconnect()
    return 0


def parse_did_list(dids: str | None) -> list[int]:
    if not dids:
        return list(CALIBRATION_DIDS)
    result = []
    for item in re.split(r"[\s,]+", dids.strip()):
        if not item:
            continue
        result.append(int(item, 16))
    return result


def read_calibrations(profile: RLMProfile, args: argparse.Namespace) -> int:
    dids = parse_did_list(args.dids)
    print(f"Profile: {profile.name} - {profile.description}")
    print(f"TX=0x{profile.tx_id:X} RX=0x{profile.rx_id:X} extended={profile.extended}")
    print("Mode: read-only DID read (UDS 0x22). No IOControl, routines, writes, or replay.")

    can, uds = connect(profile, args)
    found: list[tuple[int, bytes]] = []
    try:
        print("\n== TesterPresent ==")
        uds.tester_present(timeout=1.5)

        if not args.default_session_only:
            print("\n== Extended session ==")
            uds.diagnostic_session_control(0x03)

        print("\n== Read calibration/status DIDs ==")
        for did in dids:
            label = CALIBRATION_DIDS.get(did, "User-specified DID")
            print(f"\nDID 0x{did:04X} - {label}")
            data = uds.read_data_by_identifier(did)
            if data is not None:
                found.append((did, data))
            time.sleep(args.delay)
    finally:
        can.disconnect()

    print("\n== Summary ==")
    if not found:
        print("No readable DIDs returned data.")
        return 1
    for did, data in found:
        ascii_hint = "".join(chr(b) if 32 <= b <= 126 else "." for b in data)
        print(f"0x{did:04X} {len(data):>3} bytes  {hex_bytes(data):<48}  {ascii_hint}")
    return 0


def replay_log(profile: RLMProfile, args: argparse.Namespace) -> int:
    entries = parse_j2534_log(Path(args.replay_log))
    summarize_entries(entries)

    if not args.execute:
        print("\nDry run only. Add --execute to send read-only entries.")
        print("Add both --execute and --allow-writes to send write-like entries.")
        return 0

    can, uds = connect(profile, args)
    try:
        for entry in entries:
            if args.only_service and entry.service != int(args.only_service, 16):
                continue
            if entry.is_write_like and not args.allow_writes:
                print(f"SKIP {entry.index:04d}: write-like {entry.service_name} requires --allow-writes")
                continue
            print(f"SEND {entry.index:04d}: {entry.service_name} {hex_bytes(entry.payload)}")
            send_payload(uds, entry.payload)
            time.sleep(args.delay)
    finally:
        can.disconnect()
    return 0


def replay_payload(profile: RLMProfile, args: argparse.Namespace) -> int:
    payload = bytes.fromhex(args.payload.replace(" ", ""))
    service = payload[0] if payload else None
    if service in WRITE_LIKE_SERVICES and not args.allow_writes:
        print(f"Refusing write-like payload {hex_bytes(payload)} without --allow-writes")
        return 2
    if not args.execute:
        print(f"Dry run: would send {hex_bytes(payload)} via {profile.name}")
        return 0

    can, uds = connect(profile, args)
    try:
        send_payload(uds, payload)
    finally:
        can.disconnect()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="RLM calibration capture/replay harness")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="my2007")
    parser.add_argument("--port", default="COM23")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--tx-pin", type=int, default=27)
    parser.add_argument("--rx-pin", type=int, default=26)
    parser.add_argument("--probe", action="store_true", help="Safe read/seed probe")
    parser.add_argument("--read-calibrations", action="store_true", help="Read known RLM calibration/status DIDs only")
    parser.add_argument("--dids", help="Optional comma/space separated DID list, e.g. '3B03,3B04 F190'")
    parser.add_argument("--default-session-only", action="store_true", help="Do not request extended diagnostic session before DID reads")
    parser.add_argument("--parse-log", help="Parse a J2534 proxy log and exit")
    parser.add_argument("--replay-log", help="Replay UDS writes from a J2534 proxy log")
    parser.add_argument("--payload", help="Send one raw UDS payload, e.g. '10 03'")
    parser.add_argument("--only-service", help="Replay only one service, e.g. 22")
    parser.add_argument("--delay", type=float, default=0.1)
    parser.add_argument("--execute", action="store_true", help="Actually send frames")
    parser.add_argument("--allow-writes", action="store_true", help="Permit 11/14/2E/2F/31")
    args = parser.parse_args()

    profile = PROFILES[args.profile]

    if args.parse_log:
        summarize_entries(parse_j2534_log(Path(args.parse_log)))
        return 0
    if args.probe:
        return probe(profile, args)
    if args.read_calibrations:
        return read_calibrations(profile, args)
    if args.replay_log:
        return replay_log(profile, args)
    if args.payload:
        return replay_payload(profile, args)

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
