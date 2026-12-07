import pefile
import struct
import re
from collections import defaultdict

DLL_PATH = Path(r"extracted\SA_AirCalibration_01.dll")  # set to your local copy

pe = pefile.PE(DLL_PATH)

# ─── 1. Section info ───
print("=" * 70)
print("SECTION HEADERS")
print("=" * 70)
for section in pe.sections:
    name = section.Name.decode("utf-8", errors="replace").strip("\x00")
    print(
        f"  {name:10s}  VA=0x{section.VirtualAddress:08X}  "
        f"Size=0x{section.SizeOfRawData:06X}  "
        f"RVA=0x{section.VirtualAddress:08X}  "
        f"PtrRaw=0x{section.PointerToRawData:06X}  "
        f"Flags=0x{section.Characteristics:08X}"
    )

# ─── 2. Imports from VISO14229.dll ───
print("\n" + "=" * 70)
print("IMPORTS FROM VISO14229.dll (and similar)")
print("=" * 70)
viso_imports = []
if hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        dll = entry.dll.decode("utf-8", errors="replace").lower()
        if "iso14229" in dll or "iso" in dll or "14229" in dll or "viso" in dll:
            print(f"\n  >>> {entry.dll.decode('utf-8', errors='replace')}")
            for imp in entry.imports:
                name = (
                    imp.name.decode("utf-8", errors="replace")
                    if imp.name
                    else f"(ordinal {imp.ordinal})"
                )
                print(f"      {name}")
                viso_imports.append((dll, name))
else:
    print("  (no imports found)")

# ─── 3. Extract all ASCII/UTF-8 strings from raw binary ───
print("\n" + "=" * 70)
print("EXTRACTED STRINGS (ASCII >= 4 chars)")
print("=" * 70)
raw_data = pe.get_memory_mapped_image()
all_strings = []

# Scan raw binary for printable ASCII sequences
i = 0
while i < len(raw_data):
    if raw_data[i] >= 0x20 and raw_data[i] <= 0x7E:
        start = i
        while i < len(raw_data) and raw_data[i] >= 0x20 and raw_data[i] <= 0x7E:
            i += 1
        s = raw_data[start:i].decode("ascii", errors="replace")
        if len(s) >= 4:
            all_strings.append((start, s))
    else:
        i += 1

print(f"  Total strings found: {len(all_strings)}")
for offset, s in all_strings:
    print(f"  0x{offset:08X}  {s}")

# ─── 4. Scan .rdata and .text for interesting 16-bit values ───
print("\n" + "=" * 70)
print("SCANNING .RDATA AND .TEXT FOR UDS-RELATED VALUES")
print("=" * 70)


def get_section_data(section_name):
    for sec in pe.sections:
        n = sec.Name.decode("utf-8", errors="replace").strip("\x00").lower()
        if n == section_name.lower():
            return sec.get_data(), sec.VirtualAddress
    return None, None


rdata_data, rdata_va = get_section_data(".rdata")
text_data, text_va = get_section_data(".text")


# Scan for 16-bit values in known UDS ranges
def scan_16bit_values(data, base_va, label):
    results = []
    visited = set()
    for offset in range(0, len(data) - 1, 2):
        val = struct.unpack_from("<H", data, offset)[0]
        rva = base_va + offset
        if val not in visited:
            # UDS Routine IDs: 0x0200-0xFFFF (common)
            if 0x0200 <= val <= 0xFFFF and val in results:
                continue
            # DIDs - Ford/JLR patterns
            if (
                0xF100 <= val <= 0xF1FF
                or 0xDE00 <= val <= 0xDFFF
                or 0xD900 <= val <= 0xD9FF
                or 0xE000 <= val <= 0xE5FF
            ):
                results.append((val, rva, "DID"))
                visited.add(val)
            # CAN IDs - diagnostic range 0x700-0x7FF
            elif 0x700 <= val <= 0x7FF:
                results.append((val, rva, "CAN_DIAG"))
                visited.add(val)
            # UDS Routine IDs
            elif 0x0200 <= val <= 0x0FFF:
                results.append((val, rva, "ROUTINE_ID"))
                visited.add(val)
            # Extended routine range
            elif 0x1000 <= val <= 0xFFFF:
                results.append((val, rva, "POSSIBLE_ROUTINE"))
                visited.add(val)
    return results


# Also look for byte sequences that form patterns
def find_hex_patterns(data, base_va):
    """Find references to UDS service bytes (0x31, 0x22, 0x2E, 0x2F, etc) adjacent to bytes that look like IDs."""
    results = []
    uds_services = {
        0x10,
        0x11,
        0x14,
        0x19,
        0x22,
        0x23,
        0x27,
        0x28,
        0x2E,
        0x2F,
        0x31,
        0x34,
        0x35,
        0x36,
        0x37,
        0x3E,
        0x85,
    }
    for offset in range(len(data) - 4):
        b = data[offset]
        if b in uds_services:
            # Check if next byte(s) could be sub-function or ID
            n1 = data[offset + 1]
            n2 = data[offset + 2]
            combo = (n1 << 8) | n2
            if 0x0200 <= combo <= 0xFFFF:
                results.append(
                    (
                        base_va + offset,
                        f"UDS_SERVICE=0x{b:02X} next_word=0x{combo:04X} ({combo})",
                    )
                )
    return results


for name, data, base_va in [
    (".rdata", rdata_data, rdata_va),
    (".text", text_data, text_va),
]:
    if data is None:
        continue
    print(f"\n  --- {name} section (base VA=0x{base_va:08X}, size={len(data)}) ---")

    # Scan 16-bit values
    hits = scan_16bit_values(data, base_va, name)
    if hits:
        by_type = defaultdict(list)
        for val, rva, typ in hits:
            by_type[typ].append((val, rva))
        for typ in ["DID", "CAN_DIAG", "ROUTINE_ID", "POSSIBLE_ROUTINE"]:
            items = by_type.get(typ, [])
            if items:
                print(f"\n    [{typ}] ({len(items)} found):")
                for val, rva in sorted(items, key=lambda x: x[0]):
                    print(f"      0x{val:04X} ({val:5d})  at RVA=0x{rva:08X}")

    # Look for UDS service byte + adjacent 16-bit values
    uds_hits = find_hex_patterns(data, base_va)
    if uds_hits:
        print(f"\n    [UDS_SERVICE_BYTE + 16bit_ID] ({len(uds_hits)} found):")
        for rva, desc in uds_hits:
            print(f"      RVA=0x{rva:08X}  {desc}")

# ─── 5. Scan for tables/arrays of routine IDs ───
print("\n" + "=" * 70)
print("LOOKUP TABLE / ARRAY DETECTION")
print("=" * 70)


def detect_word_tables(data, base_va, min_count=3):
    """Find runs of 16-bit values that all fall in routine/DID ranges."""
    tables = []
    i = 0
    while i < len(data) - 2:
        vals = []
        start_i = i
        while i < len(data) - 1:
            val = struct.unpack_from("<H", data, i)[0]
            # Check if val is in reasonable UDS range
            if 0x0200 <= val <= 0xFFFF:
                vals.append(val)
                i += 2
            else:
                if len(vals) >= min_count:
                    tables.append((base_va + start_i, vals))
                vals = []
                i += 2
                start_i = i
                break
        else:
            if len(vals) >= min_count:
                tables.append((base_va + start_i, vals))
            break
    return tables


for name, data, base_va in [
    (".rdata", rdata_data, rdata_va),
    (".text", text_data, text_va),
]:
    if data is None:
        continue
    tables = detect_word_tables(data, base_va, min_count=3)
    if tables:
        print(f"\n  --- {name} section ---")
        for rva, vals in tables:
            hex_vals = ", ".join(f"0x{v:04X}" for v in vals)
            print(f"    RVA=0x{rva:08X}  [{len(vals)} entries]: {hex_vals}")

# ─── 6. Look for string references to UDS services in the strings ───
print("\n" + "=" * 70)
print("STRING-BASED UDS / CAN REFERENCES")
print("=" * 70)
uds_keywords = [
    "RoutineControl",
    "ReadDataByIdentifier",
    "WriteDataByIdentifier",
    "0x31",
    "0x22",
    "0x2E",
    "0x2F",
    "0x10",
    "0x11",
    "0x27",
    "ISO14229",
    "UDS",
    "DID",
    "RID",
    "Routine",
    "can",
    "CAN",
    "0x7DF",
    "0x7E0",
    "0x7E8",
    "0x700",
    "0x7FF",
]
for offset, s in all_strings:
    for kw in uds_keywords:
        if kw.lower() in s.lower():
            print(f"  0x{offset:08X}  '{s}'  (matched: '{kw}')")
            break

# ─── 7. Export table analysis ───
print("\n" + "=" * 70)
print("EXPORT TABLE (if any)")
print("=" * 70)
if hasattr(pe, "DIRECTORY_ENTRY_EXPORT"):
    for exp in pe.DIRECTORY_ENTRY_EXPORT.symbols:
        name = exp.name.decode("utf-8", errors="replace") if exp.name else f"(ord)"
        print(f"  {name}  @ RVA=0x{exp.address:08X}  ordinal={exp.ordinal}")
else:
    print("  (no exports)")

print("\n" + "=" * 70)
print("DONE")
print("=" * 70)
