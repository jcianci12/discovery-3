import struct

IMAGE = r"C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin"
data = open(IMAGE, "rb").read()
BASE, R13 = 0x80000, 0x7FFFF0
OPS = {
    0x20: "lwz",
    0x22: "lbz",
    0x24: "stw",
    0x26: "stb",
    0x28: "lhz",
    0x2A: "lha",
    0x2C: "sth",
}
targets = [
    0x7F8A42,
    0x7F8A44,
    0x7F8A46,
    0x7F8A48,
    0x7FBD26,
    0x7FBD27,
    0x7FBD28,
    0x7FBD29,
    0x7FBD2A,
    0x7FBB00,
    0x7FBB01,
    0x7FA452,
    0x7FA454,
]
for target in targets:
    disp = (target - R13) & 0xFFFF
    refs = []
    for off in range(0, len(data) - 3, 4):
        word = struct.unpack_from(">I", data, off)[0]
        op = word >> 26
        if ((word >> 16) & 31) == 13 and (word & 0xFFFF) == disp and op in OPS:
            refs.append(f"{BASE + off:08X}/{OPS[op]}")
    print(f"{target:08X}: " + ", ".join(refs))
