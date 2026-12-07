"""Reproduce the EXML CryptoAPI decrypt path from exml.exe, without running it."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, modes
from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES


# PLAINTEXTKEYBLOB at VA 0x00500000: CALG_3DES, 24-byte key.
KEY = b"YmZwZlQrQ3V4dVltNTArWE9s"


def decrypt(data: bytes) -> bytes:
    if len(data) % 8:
        raise ValueError(f"ciphertext length {len(data)} is not a multiple of the 3DES block size")
    dec = Cipher(TripleDES(KEY), modes.ECB()).decryptor()
    padded = dec.update(data) + dec.finalize()
    pad = padded[-1]
    if not 1 <= pad <= 8 or padded[-pad:] != bytes([pad]) * pad:
        raise ValueError("final block has invalid PKCS#5 padding")
    return padded[:-pad]


parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("output", nargs="?", type=Path)
parser.add_argument("--against", type=Path, help="compare against a known plaintext instead of writing")
args = parser.parse_args()

plaintext = decrypt(args.source.read_bytes())
print(f"source={args.source} input_bytes={args.source.stat().st_size} plain_bytes={len(plaintext)}")
print(f"sha256={hashlib.sha256(plaintext).hexdigest()}")
if args.against:
    expected = args.against.read_bytes()
    print(f"against={args.against} exact_match={plaintext == expected}")
    if plaintext != expected:
        raise SystemExit(1)
elif args.output:
    args.output.write_bytes(plaintext)
    print(f"wrote={args.output}")
else:
    print(plaintext[:120].decode("utf-8", errors="replace"))

