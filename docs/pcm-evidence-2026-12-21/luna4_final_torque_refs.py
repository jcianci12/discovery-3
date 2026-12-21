import struct

blob = open(
    r"C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin", "rb"
).read()
base, r13 = 0x80000, 0x7FFFF0
ops = {
    0x20: "lwz",
    0x22: "lbz",
    0x24: "stw",
    0x26: "stb",
    0x28: "lhz",
    0x2A: "lha",
    0x2C: "sth",
}
for addr in (
    0x7FA774,
    0x7FA6CA,
    0x7FA928,
    0x7FA954,
    0x7FA956,
    0x7FA958,
    0x7FA95C,
    0x7FA920,
    0x7FA506,
    0x7FA4AA,
):
    disp = (addr - r13) & 0xFFFF
    refs = []
    for off in range(0, len(blob) - 3, 4):
        w = struct.unpack_from(">I", blob, off)[0]
        op = w >> 26
        if ((w >> 16) & 31) == 13 and (w & 0xFFFF) == disp and op in ops:
            refs.append(f"{base + off:08X}/{ops[op]}")
    print(f"{addr:08X}: " + ", ".join(refs))
