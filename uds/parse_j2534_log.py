#!/usr/bin/env python3
"""Summarise J2534 proxy logs into likely UDS writes.

Input is the C:\\j2534_proxy_log.txt produced by j2534_proxy/monpj432.c.
The script preserves raw message bytes and also decodes the common J2534
ISO15765 convention where the first four bytes are the CAN ID.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path


WRITE_RE = re.compile(r"PassThruWriteMsgs\(ChannelID=(\d+) NumMsgs=(\d+) Timeout=(\d+)\)")
MSG_RE = re.compile(
    r"msg\[(\d+)\] ProtocolID=0x([0-9A-Fa-f]+).*?TxFlags=0x([0-9A-Fa-f]+).*?DataSize=(\d+)"
)
HEX_RE = re.compile(r"\b[0-9A-Fa-f]{2}\b")


def service_name(sid: int) -> str:
    names = {
        0x10: "DiagnosticSessionControl",
        0x11: "ECUReset",
        0x22: "ReadDataByIdentifier",
        0x27: "SecurityAccess",
        0x2E: "WriteDataByIdentifier",
        0x2F: "IOControlByIdentifier",
        0x31: "RoutineControl",
        0x3E: "TesterPresent",
        0x85: "ControlDTCSetting",
    }
    return names.get(sid, "")


def parse_log(path: Path) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    collecting_hex = False
    hex_bytes: list[int] = []

    def finish_current() -> None:
        nonlocal current, collecting_hex, hex_bytes
        if current is not None and hex_bytes:
            current["data"] = bytes(hex_bytes)
            entries.append(current)
        current = None
        collecting_hex = False
        hex_bytes = []

    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if WRITE_RE.search(line):
            finish_current()
            continue

        msg = MSG_RE.search(line)
        if msg:
            finish_current()
            current = {
                "index": int(msg.group(1)),
                "protocol": int(msg.group(2), 16),
                "tx_flags": int(msg.group(3), 16),
                "size": int(msg.group(4)),
            }
            continue

        if current is not None and "Data[" in line:
            collecting_hex = True
            hex_bytes.extend(int(x, 16) for x in HEX_RE.findall(line.split(":", 1)[-1]))
            continue

        if collecting_hex:
            found = HEX_RE.findall(line)
            if found:
                hex_bytes.extend(int(x, 16) for x in found)
            else:
                finish_current()

    finish_current()
    return entries


def format_entry(entry: dict[str, object]) -> str:
    data = entry["data"]
    assert isinstance(data, bytes)
    protocol = int(entry["protocol"])
    flags = int(entry["tx_flags"])

    can_id = None
    payload = data
    if len(data) >= 5:
        candidate = int.from_bytes(data[:4], "big")
        if candidate <= 0x1FFFFFFF:
            can_id = candidate
            payload = data[4:]

    sid = payload[0] if payload else None
    svc = service_name(sid) if sid is not None else ""
    raw = " ".join(f"{b:02X}" for b in data)
    payload_hex = " ".join(f"{b:02X}" for b in payload)
    can_text = f"CAN=0x{can_id:X} " if can_id is not None else ""
    svc_text = f" {svc}" if svc else ""
    return (
        f"protocol=0x{protocol:X} flags=0x{flags:X} {can_text}"
        f"payload={payload_hex}{svc_text} raw={raw}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()

    entries = parse_log(args.log)
    print(f"writes: {len(entries)}")
    for idx, entry in enumerate(entries, 1):
        print(f"{idx:04d} {format_entry(entry)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
