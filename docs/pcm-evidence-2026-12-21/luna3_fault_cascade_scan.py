import struct

path = r"C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin"
blob = open(path, "rb").read()
base, r13 = 0x80000, 0x7FFFF0
ops = {
    0x20: "lwz",
    0x21: "lwzu",
    0x22: "lbz",
    0x23: "lbzu",
    0x24: "stw",
    0x25: "stwu",
    0x26: "stb",
    0x27: "stbu",
    0x28: "lhz",
    0x29: "lhzu",
    0x2A: "lha",
    0x2B: "lhau",
    0x2C: "sth",
    0x2D: "sthu",
}
targets = [
    0x7FBD9B,
    0x7FBD5C,
    0x7FBF74,
    0x7FA774,
    0x7FA928,
    0x7FA95C,
    0x7FA920,
    0x7FA506,
    0x7FA4AA,
    0x7FA452,
    0x7FA454,
]
for addr in targets:
    disp = (addr - r13) & 0xFFFF
    out = []
    for off in range(0, len(blob) - 3, 4):
        w = struct.unpack_from(">I", blob, off)[0]
        op = w >> 26
        if ((w >> 16) & 31) == 13 and (w & 0xFFFF) == disp and op in ops:
            out.append(f"{base + off:08X}/{ops[op]}")
    print(f"{addr:08X}: " + ", ".join(out))
