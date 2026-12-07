#!/usr/bin/env python3
"""Disassemble SA_AirCalibration_01.dll to extract UDS routine IDs, DIDs, and
CAN addressing parameters passed to VISO14229.dll imports.
"""

from __future__ import annotations

import struct
from collections import defaultdict
from pathlib import Path

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_MEM

DLL_PATH = Path(
    "."
    "sdd reverse engineering/extracted/SA_Arccalibration_01.dll"
)

# VISO14229.dll imported function name fragments (C++ mangled)
UDS_TARGETS = [
    ("DiagnosticSessionControl", "SessionControl (0x10)"),
    ("SecurityAccessRequestSeed", "SecurityAccessReqSeed (0x27)"),
    ("SecurityAccessSubmitKey", "SecurityAccessSubmitKey (0x27)"),
    ("ReadDataByIdentifier", "ReadDataById (0x22)"),
    ("IOControlById", "IOControlById (0x2F)"),
    ("StartTesterPresent", "StartTesterPresent (0x3E)"),
    ("StopTesterPresent", "StopTesterPresent (0x3E)"),
    ("Connect_11_NORM_PHYS", "Connect 11-bit Normal"),
    ("Connect", "Connect"),
    ("Disconnect", "Disconnect"),
    ("SetBaudRate", "SetBaudRate"),
]

OTHER_TARGETS = [
    ("SECALG_GetSecurityKey", "SECALG_GetSecurityKey"),
]


def rva_to_offset(pe, rva):
    try:
        return pe.get_offset_from_rva(rva)
    except pefile.PEFormatError:
        return None


def get_function_code(pe, rva, size=0x8000):
    try:
        return pe.get_data(rva, size)
    except Exception:
        return b""


def find_all_thunks(pe):
    """Return dict: import_name -> set of IAT RVAs."""
    thunks = defaultdict(set)
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        dll = entry.dll.decode("utf-8", errors="replace")
        for imp in entry.imports:
            name = (
                imp.name.decode("utf-8", errors="replace")
                if imp.name
                else f"ord_{imp.ordinal}"
            )
            thunks[name].add(imp.address)
    return thunks


def match_targets(thunks, targets):
    """For each target (name_fragment, label), find all matching thunk addrs."""
    matched = defaultdict(set)
    for fragment, label in targets:
        frag_lower = fragment.lower()
        for full_name, addrs in thunks.items():
            if frag_lower in full_name.lower():
                matched[label].update(addrs)
    return matched


def extract_push_values(md, code, thunk_set, label, base_address):
    """Disassemble .text and find push-immediate values before calls to thunks."""
    results = []
    push_stack = []  # (value, size, addr)

    for insn in md.disasm(code, base_address):
        mn = insn.mnemonic.lower()

        if mn == "push":
            if insn.operands and len(insn.operands) > 0:
                op = insn.operands[0]
                if op.type == 2:  # Capstone X86_OP_IMM
                    push_stack.append((op.imm, insn.size, insn.address))

        elif mn == "call":
            if insn.operands and len(insn.operands) > 0:
                op = insn.operands[0]
                if op.type == CS_OP_MEM:
                    mem = op.mem
                    if mem.base == 0 and mem.index == 0:
                        target_addr = mem.disp
                        if target_addr in thunk_set:
                            vals = [(v, s, a) for v, s, a in reversed(push_stack[-8:])]
                            results.append(
                                {
                                    "call_addr": insn.address,
                                    "target": label,
                                    "values": [v for v, _, _ in vals],
                                    "values_fmt": ", ".join(
                                        f"0x{v:04X}" for v, _, _ in vals
                                    ),
                                }
                            )
                elif op.type == 2 and op.imm in thunk_set:
                    vals = [(v, s, a) for v, s, a in reversed(push_stack[-8:])]
                    results.append(
                        {
                            "call_addr": insn.address,
                            "target": label,
                            "values": [v for v, _, _ in vals],
                            "values_fmt": ", ".join(f"0x{v:04X}" for v, _, _ in vals),
                        }
                    )
            # Treat calls as consuming the current argument pushes. This keeps
            # unrelated prologue or earlier-call pushes out of later results.
            push_stack.clear()

    return results


def main():
    pe = pefile.PE(str(DLL_PATH))

    print(f"=== DLL: {DLL_PATH.name} ===")
    print(f"ImageBase: 0x{pe.OPTIONAL_HEADER.ImageBase:08X}")

    # Gather all import thunks
    all_thunks = find_all_thunks(pe)
    print(f"\nTotal imports: {len(all_thunks)}")

    # Show all imports for debugging
    for name in sorted(all_thunks):
        addrs = sorted(all_thunks[name])
        addr_str = ", ".join(f"0x{a:08X}" for a in addrs)
        print(f"  {name[:70]:70s} -> {addr_str}")

    # Match against our targets
    matched = match_targets(all_thunks, UDS_TARGETS + OTHER_TARGETS)
    print(f"\n=== Matched targets ===")
    for label, addrs in sorted(matched.items()):
        print(
            f"  {label:40s} -> {len(addrs)} thunks: "
            f"{[f'0x{a:08X}' for a in sorted(addrs)]}"
        )

    # Get .text section
    text_code = b""
    for sec in pe.sections:
        name = sec.Name.decode("utf-8", errors="replace").rstrip("\x00")
        if name == ".text":
            text_code = sec.get_data()
            text_base = pe.OPTIONAL_HEADER.ImageBase + sec.VirtualAddress
            print(
                f"\n=== .text: RVA=0x{sec.VirtualAddress:08X} Size={len(text_code)} ==="
            )
            break

    # Disassemble with capstone
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = True
    md.skipdata = True

    # MSVC commonly emits local jump stubs for imported functions. Resolve
    # `jmp dword ptr [IAT]` stubs so direct calls to those stubs are attributed
    # to the imported API as well.
    code_targets = defaultdict(set)
    for label, iat_addrs in matched.items():
        for insn in md.disasm(text_code, text_base):
            if (insn.mnemonic == "jmp" and insn.operands
                    and insn.operands[0].type == CS_OP_MEM):
                mem = insn.operands[0].mem
                if mem.base == 0 and mem.index == 0 and mem.disp in iat_addrs:
                    code_targets[label].add(insn.address)

    all_results = []
    for label, thunk_set in sorted(matched.items()):
        targets = set(thunk_set) | code_targets[label]
        if not targets:
            continue
        results = extract_push_values(md, text_code, targets, label, text_base)
        all_results.extend(results)

    # Print results
    print(f"\n{'=' * 70}")
    print(f"=== UDS CALL ANALYSIS ({len(all_results)} call sites found) ===")
    print(f"{'=' * 70}")

    by_target = defaultdict(list)
    for r in all_results:
        by_target[r["target"]].append(r)

    for target in sorted(by_target):
        print(f"\n--- {target} ---")
        for r in by_target[target]:
            print(f"  @offset 0x{r['call_addr']:06X}: push=[{r['values_fmt']}]")

    # Also scan .rdata for DID/ID values near interesting strings
    rdata = b""
    for sec in pe.sections:
        name = sec.Name.decode("utf-8", errors="replace").rstrip("\x00")
        if name == ".rdata":
            rdata = sec.get_data()
            break

    if rdata:
        print(f"\n{'=' * 70}")
        print(f"=== DID / ROUTINE ID CANDIDATES IN .RDATA ===")
        print(f"{'=' * 70}")

        # Find @J_I string locations
        j_strings = []
        for i in range(len(rdata) - 3):
            if rdata[i : i + 4] == b"@J_I":
                end = rdata.index(0, i) if 0 in rdata[i:] else len(rdata)
                s = rdata[i:end].decode("ascii", errors="replace")
                j_strings.append((i, s))

        print(f"\n@J_I identifiers in .rdata ({len(j_strings)} found):")
        for offset, s in j_strings:
            # Look for nearby 16-bit words
            nearby_words = []
            start = max(0, offset - 32)
            end = min(len(rdata), offset + len(s) + 32)
            for j in range(start, end - 1, 2):
                val = struct.unpack_from("<H", rdata, j)[0]
                if 0x0200 <= val <= 0xFFFF:
                    nearby_words.append((j, val))

            word_str = ", ".join(
                f"0x{v:04X}@+{o - offset:+d}" for o, v in nearby_words[:6]
            )
            print(f"  @+{offset:05X}  {s:50s}  {word_str}")

    # Summary
    print(f"\n{'=' * 70}")
    print(
        f"SUMMARY: {len(all_results)} UDS call sites, {len(by_target)} unique targets"
    )
    for target, calls in sorted(by_target.items()):
        unique_vals = set()
        for c in calls:
            unique_vals.update(c["values"])
        print(f"  {target}: {len(calls)} calls, unique params: {sorted(unique_vals)}")


if __name__ == "__main__":
    main()
