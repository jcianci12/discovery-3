import struct, hashlib

p = r"C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin"
b = open(p, "rb").read()
base, r13 = 0x80000, 0x7FFFF0
print("sha256", hashlib.sha256(b).hexdigest(), "size", len(b))
targets = {
    0x7FA93C,
    0x7F9DA2,
    0x7F9DA4,
    0x7F9DA6,
    0x7FA920,
    0x7FA916,
    0x7FA938,
    0x7FA94C,
    0x7FA954,
    0x7FA956,
    0x7FA958,
    0x7FA95C,
    0x7FA744,
    0x7FA78C,
    0x7FA962,
    0x7FBF88,
    0x7FBF89,
}
print("DID descriptor hits ([prefix,DID,type,length,RAM]; candidate regions)")
regions = [(0xAE000, 0xB0000), (0xAD000, 0xAE000)]
for lo, hi in regions:
    for o in range(lo - base, hi - base - 11):
        a = base + o
        if o < 0 or o + 12 > len(b):
            continue
        r = b[o : o + 12]
        did = int.from_bytes(r[4:6], "big")
        typ = r[6]
        ln = r[7]
        ptr = int.from_bytes(r[8:12], "big")
        if typ == 0x80 and (ptr in targets or did in (0x041A, 0x041B, 0x041C, 0x1FE0)):
            print(
                f"{a:06X} DID={did:04X} typ={typ:02X} len={ln} ptr={ptr:08X} raw={r.hex()}"
            )
print("r13 displacement access hits")
ops = {
    32: "lwz",
    34: "lbz",
    36: "stw",
    38: "stb",
    40: "lhz",
    42: "lha",
    44: "sth",
    48: "lmw",
    56: "lfd",
    50: "lfs",
    52: "stfs",
    54: "stfd",
}
for addr in sorted(targets):
    disp = (addr - r13) & 0xFFFF
    hits = []
    for o in range(0, len(b) - 3, 4):
        w = struct.unpack_from(">I", b, o)[0]
        op = w >> 26
        if ((w >> 16) & 31) == 13 and (w & 0xFFFF) == disp and op in ops:
            hits.append(f"{base + o:06X}:{ops[op]}")
    print(f"{addr:08X} " + ", ".join(hits))
