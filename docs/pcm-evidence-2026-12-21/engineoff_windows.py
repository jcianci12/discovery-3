import gzip,csv,collections,os
root=r'C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\captures'
for fn in ['drive-to-bunnings.csv.gz','drivehomefrombunnings.csv.gz','parked-up-with-a-lift.csv.gz']:
 p=root+'\\'+fn; rows=collections.defaultdict(list); off=0;last=None
 with gzip.open(p,'rt',newline='') as f:
  for r in csv.DictReader(f):
   i=int(r['ID'],16)
   if i not in (0x108CF1F0,0x17A9FFE0,0x17B1FFF0,0x17D5FFF0,0x17E80420,0x0979BAB0,0x17BDFFE0):continue
   t0=int(r['Time Stamp']);
   if last is not None and t0<last and last-t0>1_000_000_000:off+=2**32
   last=t0;t=off+t0;dl=int(r['LEN']);d=bytes(int(r[f'D{j}'] or '0',16) for j in range(1,dl+1));rows[i].append((t,d))
 eng=rows[0x108CF1F0]; nz=[(t,d) for t,d in eng if len(d)>6 and ((d[5]<<8)|d[6])<6400]
 print('\n',fn,'low rpm samples',len(nz))
 groups=[]
 for t,d in nz:
  if not groups or t-groups[-1][-1][0]>100000:groups.append([])
  groups[-1].append((t,d))
 for g in groups:
  print(' event',len(g),'span',round((g[-1][0]-g[0][0])/1e6,3),'raw range',min((d[5]<<8)|d[6] for t,d in g),max((d[5]<<8)|d[6] for t,d in g),'start/end',g[0][1].hex(' '),g[-1][1].hex(' '))
  a=g[0][0]-100000;b=g[-1][0]+100000
  for i in (0x108CF1F0,0x17A9FFE0,0x17B1FFF0,0x17D5FFF0,0x17E80420,0x0979BAB0,0x17BDFFE0):
   v=[(t,d) for t,d in rows[i] if a<=t<=b]
   if not v: print(f'  {i:08X}: MISSING');continue
   gaps=[v[k+1][0]-v[k][0] for k in range(len(v)-1)]
   print(f'  {i:08X}: n={len(v)} span={(v[-1][0]-v[0][0])/1e6:.3f}s maxgap={max(gaps)/1000 if gaps else 0:.1f}ms payloads={list(dict.fromkeys(d.hex(" ") for t,d in v))[:5]}')
