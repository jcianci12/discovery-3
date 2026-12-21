import struct, hashlib
p=r'C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin'
b=open(p,'rb').read(); base=0x80000
ids=[0x108CF1F0,0x17E80420,0x17D5FFF0,0x17B452B0,0x1544F9F0]
print('image',hashlib.sha256(b).hexdigest())
for x in ids:
 vals={x, x>>1, x>>3, x>>13, (x>>18)&0x7ff, x&0x1fffffff, x&0x7ff}
 print(f'ID {x:08X}')
 for v in sorted(vals):
  if v==0: continue
  for size,fmt in [(4,'>I'),(4,'<I'),(2,'>H'),(2,'<H')]:
   if v >= (1<<(size*8)): continue
   q=struct.pack(fmt,v); hits=[]; start=0
   while 1:
    i=b.find(q,start)
    if i<0: break
    hits.append(base+i); start=i+1
   if hits: print(f' {fmt} {v:08X}: '+','.join(f'{a:08X}' for a in hits[:20]))
# direct r13 load/store references to known torque/status variables
r13=0x7ffff0
for a in [0x7fa920,0x7fa93c,0x7f9da2,0x7fa954,0x7fbb00,0x7fbb01,0x7fbd5c,0x7fa9aa]:
 d=(a-r13)&0xffff; refs=[]
 for i in range(0,len(b)-3,4):
  w=struct.unpack_from('>I',b,i)[0]; op=w>>26; ra=(w>>16)&31
  if ra==13 and op in (0x20,0x21,0x22,0x23,0x24,0x25,0x26,0x27,0x28,0x29,0x2a,0x2b,0x2c,0x2d) and (w&0xffff)==d:
   refs.append((base+i,op,w))
 print(f'RAM {a:08X} refs {len(refs)}')
 for x,op,w in refs: print(f'  {x:08X} op={op:02X} word={w:08X}')
