#!/usr/bin/env python3
"""Locate ReadDataByIdentifier callers in extracted SDD DLLs.

The scanner follows MSVC import stubs (`jmp [IAT]`) and direct calls to those
stubs. Printed immediate pushes are context only; Ghidra decompilation is the
source of truth for arguments and behavior.
"""

from pathlib import Path

import pefile
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM, Cs


ROOT = Path(__file__).resolve().parent / "extracted"
API_FRAGMENT = b"ReadDataByIdentifier"


def executable_sections(pe):
    for section in pe.sections:
        if section.Characteristics & 0x20000000:  # IMAGE_SCN_MEM_EXECUTE
            name = section.Name.rstrip(b"\0").decode("ascii", errors="replace")
            base = pe.OPTIONAL_HEADER.ImageBase + section.VirtualAddress
            yield name, base, section.get_data()


def scan(path, md):
    pe = pefile.PE(str(path), fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    api_iat = set()
    for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        for imp in entry.imports:
            if imp.name and API_FRAGMENT in imp.name:
                api_iat.add(imp.address)
    if not api_iat:
        return []

    sections = list(executable_sections(pe))
    stubs = set()
    for _, base, code in sections:
        for insn in md.disasm(code, base):
            if insn.mnemonic == "jmp" and insn.operands and insn.operands[0].type == CS_OP_MEM:
                mem = insn.operands[0].mem
                if mem.base == 0 and mem.index == 0 and mem.disp in api_iat:
                    stubs.add(insn.address)

    results = []
    for section, base, code in sections:
        pending_pushes = []
        for insn in md.disasm(code, base):
            if insn.mnemonic == "push" and insn.operands and insn.operands[0].type == CS_OP_IMM:
                pending_pushes.append(insn.operands[0].imm)
                pending_pushes = pending_pushes[-8:]
                continue
            if insn.mnemonic == "call" and insn.operands:
                op = insn.operands[0]
                is_api_call = (
                    op.type == CS_OP_IMM and op.imm in stubs
                ) or (
                    op.type == CS_OP_MEM
                    and op.mem.base == 0
                    and op.mem.index == 0
                    and op.mem.disp in api_iat
                )
                if is_api_call:
                    results.append((insn.address, section, list(pending_pushes)))
                pending_pushes.clear()
    return results


def main():
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = True
    md.skipdata = True
    found = 0
    for path in sorted(ROOT.glob("*.dll")):
        calls = scan(path, md)
        if not calls:
            continue
        found += len(calls)
        print(f"{path.name}: {len(calls)} caller(s)")
        for address, section, pushed in calls:
            vals = ", ".join(f"0x{value & 0xFFFFFFFF:04X}" for value in pushed)
            print(f"  {address:#010x} [{section}] immediate pushes=[{vals}]")
    print(f"Total ReadDataByIdentifier call sites: {found}")


if __name__ == "__main__":
    main()
