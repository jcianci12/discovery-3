import gzip,csv,collections,bisect,statistics,glob,os,math
root=r'C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\captures'
ids=[0x108CF1F0,0x17A9FFE0,0x17B1FFF0,0x17D5FFF0,0x17E80420,0x17D80420,0x17BDFFE0,0x0979BAB0]
def corr(a,b):
 ma=sum(a)/len(a);mb=sum(b)/len(b); den=(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))**.5
 return sum((x-ma)*(y-mb) for x,y in zip(a,b))/den if den else 0
for p in [root+r'\drive-to-bunnings.csv.gz',root+r'\drivehomefrombunnings.csv.gz',root+r'\parked-up-with-a-lift.csv.gz']:
 series=collections.defaultdict(list);offset=0;last=None
 with gzip.open(p,'rt',newline='') as f:
  for r in csv.DictReader(f):
   i=int(r['ID'],16)
   if i not in ids:continue
   raw=int(r['Time Stamp']);
   # wrap repair in stream order
   if last is not None and raw<last and last-raw>1_000_000_000:offset+=2**32
   last=raw;t=offset+raw; dl=int(r['LEN']);d=bytes(int(r[f'D{j}'] or '0',16) for j in range(1,dl+1));series[i].append((t,d))
 if not series.get(0x108CF1F0):continue
 base=series[0x108CF1F0]; brpm=[(t,((d[5]<<8)|d[6])/64,d[4]) for t,d in base if len(d)>=7]
 print('\n',os.path.basename(p))
 for i in ids:
  if i==0x108CF1F0 or i not in series:continue
  other=series[i]; ts=[x[0] for x in other]; pairs=[]
  for t,rpm,load in brpm:
   j=bisect.bisect_left(ts,t)
   if j==len(ts):j-=1
   elif j and t-ts[j-1] <= ts[j]-t:j-=1
   if abs(ts[j]-t)>50_000:continue
   d=other[j][1]
   if d:pairs.append((rpm,load,d))
  if len(pairs)<50:continue
  best=[]
  for b in range(min(len(x[2]) for x in pairs)):
   vals=[x[2][b] for x in pairs]; best.append((abs(corr([x[0] for x in pairs],vals)),corr([x[0] for x in pairs],vals),b,'RPM'))
   best.append((abs(corr([x[1] for x in pairs],vals)),corr([x[1] for x in pairs],vals),b,'LOAD'))
  best.sort(reverse=True)
  print(f'{i:08X} paired={len(pairs)} best-byte-corr',[(round(x[1],3),f'b{x[2]}',x[3]) for x in best[:4]])
