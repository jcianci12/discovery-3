#!/usr/bin/env python3
"""Strict VBF parser / validator (clean-room, standalone).

Reads a Volvo/JLR VBF (ASCII header followed by NUL and binary blocks) and:
  - decodes the ASCII header fields we care about
  - parses big-endian blocks: 4-byte address, 4-byte length, data, CRC-16/CCITT-FALSE
  - verifies every block CRC and rejects truncation/overlap/trailing data
  - emits a JSON manifest and optional sparse Intel HEX (never fills address gaps
    and never silently flattens blocks)

Usage:
  python vbf_parse.py NNV505100.vbf --manifest out.json --hex out.hex
"""

import argparse
import hashlib
import json
import struct
from pathlib import Path


def crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = (
                ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
            )
    return crc


def parse_header(text: str) -> dict:
    import re

    fields = {}
    for key in (
        "sw_part_number",
        "sw_part_type",
        "network",
        "ecu_address",
        "file_checksum",
    ):
        m = re.search(rf"\b{key}\s*=\s*\"?([^\";\r\n]+)\"?", text)
        if m:
            fields[key] = m.group(1).strip()
    # erase ranges: header may contain `erase` blocks; keep raw lines for inspection
    fields["erase_ranges_raw"] = re.findall(r"erase\s*=\s*\{([^}]*)\}", text, re.S)
    return fields


def parse_vbf(path: Path):
    raw = path.read_bytes()
    nul = raw.index(b"\0")
    header_raw = raw[:nul]
    header_text = header_raw.decode("ascii", errors="replace")
    header = parse_header(header_text)
    # The first NUL byte is the high byte of the first block address, not a
    # separator; the ASCII header ends with '}' just before it.
    pos = nul
    blocks = []
    spans = []
    while pos < len(raw):
        if pos + 8 > len(raw):
            raise ValueError(
                f"truncated block header at 0x{pos:X} ({len(raw) - pos} bytes left)"
            )
        addr, length = struct.unpack_from(">II", raw, pos)
        data_start = pos + 8
        data_end = data_start + length
        if data_end + 2 > len(raw):
            raise ValueError(
                f"block at file offset 0x{pos:X} addr 0x{addr:08X} length 0x{length:X} runs past EOF"
            )
        data = raw[data_start:data_end]
        stored_crc = struct.unpack_from(">H", raw, data_end)[0]
        calc_crc = crc16_ccitt_false(data)
        if stored_crc != calc_crc:
            raise ValueError(
                f"block CRC mismatch at addr 0x{addr:08X}: stored 0x{stored_crc:04X} computed 0x{calc_crc:04X}"
            )
        for a, n, _ in spans:
            if not (addr + length <= a or addr >= a + n):
                raise ValueError(
                    f"overlapping blocks: 0x{addr:08X}+0x{length:X} vs 0x{a:08X}+0x{n:X}"
                )
        spans.append((addr, length, stored_crc))
        blocks.append(
            {
                "index": len(blocks) + 1,
                "address": f"0x{addr:08X}",
                "length": length,
                "crc16_stored": f"0x{stored_crc:04X}",
                "crc16_ok": True,
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
        pos = data_end + 2
    if pos != len(raw):
        raise ValueError(f"trailing bytes after last block: {len(raw) - pos}")
    total = sum(b[1] for b in spans)
    return {
        "source": str(path),
        "source_bytes": len(raw),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "header_text_sha256": hashlib.sha256(header_raw).hexdigest(),
        "header": header,
        "block_count": len(blocks),
        "payload_bytes": total,
        "block_crc": "CRC-16/CCITT-FALSE (init 0xFFFF, poly 0x1021)",
        "blocks": blocks,
        "gaps": [],
        "_blocks_raw": [(int(b["address"], 16), b["length"]) for b in blocks],
    }


def write_ihex(blocks, path: Path):
    """Sparse Intel HEX: records only for block bytes (no gap filling)."""
    lines = []

    def rec(addr: int, rectype: int, data: bytes):
        count = len(data)
        hi = (addr >> 8) & 0xFF
        lo = addr & 0xFF
        body = bytes([count, hi, lo, rectype]) + data
        ck = (-sum(body)) & 0xFF
        lines.append(":" + (body + bytes([ck])).hex().upper())

    upper = None
    for addr, data in blocks:
        pos = 0
        while pos < len(data):
            abs_addr = addr + pos
            upper_now = abs_addr >> 16
            if upper_now != upper:
                upper = upper_now
                rec(0, 4, struct.pack(">H", upper))
            offset = abs_addr & 0xFFFF
            chunk = min(16, len(data) - pos, 0x10000 - offset)
            rec(offset, 0, data[pos : pos + chunk])
            pos += chunk
    rec(0, 1, b"")
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vbf", type=Path)
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--hex", type=Path, dest="hex_path")
    args = ap.parse_args()
    result = parse_vbf(args.vbf)
    # compute gaps between blocks (sorted by address)
    sorted_blocks = sorted(result["_blocks_raw"])
    gaps = []
    end = None
    for addr, n in sorted_blocks:
        if end is not None and addr > end:
            gaps.append((end, addr))
        end = max(end, addr + n) if end is not None else addr + n
    result["gaps"] = [{"start": f"0x{a:08X}", "end": f"0x{b:08X}"} for a, b in gaps]
    raw_blocks = None
    if args.hex_path:
        # reparse raw blocks for data emission (validator already passed)
        raw = args.vbf.read_bytes()
        nul = raw.index(b"\0")
        pos = nul
        out_blocks = []
        while pos < len(raw):
            addr, n = struct.unpack_from(">II", raw, pos)
            out_blocks.append((addr, raw[pos + 8 : pos + 8 + n]))
            pos += 8 + n + 2
        write_ihex(out_blocks, args.hex_path)
    clean = {k: v for k, v in result.items() if not k.startswith("_")}
    text = json.dumps(clean, indent=2)
    if args.manifest:
        args.manifest.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
