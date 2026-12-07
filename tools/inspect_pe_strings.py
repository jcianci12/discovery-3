"""Print PE imports and selected ASCII/UTF-16 strings without executing the file."""
from __future__ import annotations

import re
import sys

import pefile


path = sys.argv[1]
pe = pefile.PE(path, fast_load=False)
print(f"FILE: {path}")
print(f"MACHINE: 0x{pe.FILE_HEADER.Machine:04X}")
print(f"ENTRY: 0x{pe.OPTIONAL_HEADER.AddressOfEntryPoint + pe.OPTIONAL_HEADER.ImageBase:08X}")
print("IMPORTS:")
for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
    dll = entry.dll.decode("ascii", errors="replace")
    names = [
        (imp.name.decode("ascii", errors="replace") if imp.name else f"ordinal_{imp.ordinal}")
        for imp in entry.imports
    ]
    print(f"  {dll}: {', '.join(names)}")

raw = open(path, "rb").read()
patterns = re.compile(
    r"xml|exml|crypt|decrypt|encrypt|cipher|aes|rsa|key|schema|config|usage|help|usage|error|license|version|usage",
    re.IGNORECASE,
)

print("MATCHING STRINGS:")
seen: set[tuple[int, str]] = set()
for encoding, regex in (
    ("ascii", re.compile(rb"[\x20-\x7e]{5,}")),
    ("utf16le", re.compile(rb"(?:[\x20-\x7e]\x00){5,}")),
):
    for match in regex.finditer(raw):
        try:
            value = match.group().decode("ascii" if encoding == "ascii" else "utf-16le")
        except UnicodeDecodeError:
            continue
        if patterns.search(value):
            item = (match.start(), value)
            if item not in seen:
                seen.add(item)
                print(f"  {encoding} 0x{match.start():08X}: {value}")

