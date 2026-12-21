import struct
p=r'C:\Users\jcian\AppData\Local\Temp\opencode\pcm_nnv505100\NNV505100.bin'; b=open(p,'rb').read(); base=0x80000; r13=0x7ffff0
ops={0x20:'lwz',0x21:'lwzu',0x22:'lbz',0x23:'lbzu',0x24:'stw',0x25:'stwu',0x26:'stb',0x27:'stbu',0x28:'lhz',0x29:'lhzu',0x2a:'lha',0x2c:'sth',0x2d:'sthu'}
addrs=[0x7FB198,0x7FB19A,0x7F99B8,0x7F9DF2,0x7F9DF4,0x7F9DF6,0x7FAE04,0x7FAE06,0x7F9DA2,0x7F9DA4,0x7F9DA6,0x7FA95C]
for addr in addrs:
 d=(addr-r13)&0xffff; out=[]
 for o in range(0,len(b)-3,4):
  w=struct.unpack_from('>I',b,o)[0]; op=w>>26
  if ((w>>16)&31)==13 and (w&0xffff)==d and op in ops: out.append(f'{base+o:08X}:{ops[op]} r{(w>>21)&31}')
 print(f'{addr:08X} '+('; '.join(out) if out else '(none)'))
