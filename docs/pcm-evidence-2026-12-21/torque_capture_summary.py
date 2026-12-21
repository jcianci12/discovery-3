import gzip,csv,collections,statistics,glob,os,math
root=r'C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\captures'
ids={0x108CF1F0,0x0979BAB0,0x17BDFFE0,0x17A9FFE0,0x17B1FFF0,0x17D5FFF0,0x17E80420,0x17D80420,0x17B452B0}
for p in [root+r'\drive-to-bunnings.csv.gz',root+r'\drivehomefrombunnings.csv.gz',root+r'\parked-up-with-a-lift.csv.gz']:
 rows=collections.defaultdict(list); prev={}
 with gzip.open(p,'rt',newline='') as f:
  r=csv.DictReader(f)
  for x in r:
   i=int(x['ID'],16)
   if i not in ids: continue
   dlc=int(x['LEN']); d=bytes(int(x[f'D{j}'] or '0',16) for j in range(1,dlc+1)); t=int(x['Time Stamp'])
   rows[i].append((t,d))
 print('\n###',os.path.basename(p))
 for i,v in sorted(rows.items()):
  if not v:continue
  n=min(map(len,[x[1] for x in v]));
  print(f'{i:08X} n={len(v)} dlcs={collections.Counter(len(d) for t,d in v)} sample={v[0][1].hex(" ")}')
  for b in range(n):
   col=[d[b] for t,d in v]
   if len(set(col))>1: print(f'  b{b}: min={min(col):02X} max={max(col):02X} uniq={len(set(col))} frequent={collections.Counter(col).most_common(8)}')
  if i==0x108CF1F0 and n>=7:
   # DBC load b4, RPM b5:b6; compare b4 against byte/word fields of candidates on nearest prior frame, within 30ms
   print('  RPM/64 summary',min(((d[5]<<8)|d[6])/64 for t,d in v),max(((d[5]<<8)|d[6])/64 for t,d in v),'b4 range',min(d[4] for t,d in v),max(d[4] for t,d in v))
