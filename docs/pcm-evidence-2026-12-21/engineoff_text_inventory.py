import gzip,glob,re,collections,os
root=r'C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\captures'; names=['drive-capture.txt.gz','static-long.txt.gz','gully-test.txt.gz','normal-height.txt','offroad-height.txt','access-height.txt','lowering-normal-to-access.txt','lowering-offroad-to-normal.txt','baseline-now.txt']
pat=re.compile(r'^(\d+) ID=0x([0-9A-Fa-f]+) DLC=(\d+) DATA=(.*?)\s*(?:EXT)?$')
for name in names:
 p=root+'\\'+name;op=gzip.open if p.endswith('.gz') else open; rec=collections.defaultdict(list)
 with op(p,'rt',errors='ignore') as f:
  for line in f:
   m=pat.match(line.strip())
   if not m:continue
   i=int(m.group(2),16);dl=int(m.group(3));
   if i not in (0x108CF1F0,0x17A9FFE0,0x17B1FFF0,0x17D5FFF0,0x17E80420,0x0979BAB0,0x17BDFFE0):continue
   try:d=bytes.fromhex(m.group(4))[:dl]
   except:continue
   if i==0x108CF1F0 and len(d)>=7:rec[i].append((int(m.group(1)),((d[5]<<8)|d[6]),d))
   else:rec[i].append((int(m.group(1)),0,d))
 print('\n',name)
 e=rec[0x108CF1F0];print('engine n',len(e),'raw values',collections.Counter(x[1] for x in e).most_common(8),'zero',sum(x[1]==0 for x in e),'min',min((x[1] for x in e),default=None),'max',max((x[1] for x in e),default=None))
 if e:
  low=[x for x in e if x[1]<6400]; print('low<100rpm n',len(low),'first,last',[(x[0],x[1],x[2].hex(' ')) for x in low[:3]],[(x[0],x[1],x[2].hex(' ')) for x in low[-3:]])
 for i in (0x17A9FFE0,0x17B1FFF0,0x17D5FFF0,0x17E80420,0x0979BAB0,0x17BDFFE0):
  v=rec[i];print(f'{i:08X} n={len(v)}')
