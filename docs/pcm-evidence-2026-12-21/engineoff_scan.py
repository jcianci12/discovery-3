import gzip,csv,glob,os,re,collections,bisect
root=r'C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\captures'
files=glob.glob(root+r'\*.csv.gz')+glob.glob(root+r'\*.txt*')
ids=[0x108CF1F0,0x17A9FFE0,0x17B1FFF0,0x17D5FFF0,0x17E80420,0x0979BAB0,0x17BDFFE0]
# load formats; selected frames with reconstructed time
for p in files:
 target=collections.defaultdict(list)
 try:
  op=gzip.open if p.endswith('.gz') else open
  with op(p,'rt',newline='',errors='ignore') as f:
   first=f.readline();f.seek(0)
   if first.startswith('Time Stamp,ID'):
    for r in csv.DictReader(f):
     i=int(r['ID'],16)
     if i not in ids:continue
     t=int(r['Time Stamp']);d=bytes(int(r[f'D{j}'] or '0',16) for j in range(1,int(r['LEN'])+1));target[i].append((t,d))
   else:
    pat=re.compile(r'^(\d+) ID=0x([0-9A-Fa-f]+) DLC=(\d+) DATA=([0-9A-Fa-f ]+?)(?: EXT)?$')
    for line in f:
     m=pat.match(line.strip())
     if not m:continue
     i=int(m.group(2),16)
     if i not in ids:continue
     target[i].append((int(m.group(1))*1000,bytes.fromhex(m.group(4))))
 except Exception as e:print('ERR',p,e);continue
 if not target:continue
 print('\nFILE',os.path.basename(p),'total target',sum(map(len,target.values())))
 for i in ids:
  v=target.get(i,[])
  if not v:continue
  print(f'{i:08X} n={len(v)} first={v[0][0]} last={v[-1][0]}')
  if i==0x108CF1F0:
   vals=[(((d[5]<<8)|d[6]),t,d) for t,d in v if len(d)>=7]
   near=[x for x in vals if x[0]<64]
   print('  rpm raw min/max',min(x[0] for x in vals),max(x[0] for x in vals),'nearzero',len(near))
   # summarize nearzero contiguous samples by time gap <= 100ms
   groups=[]
   for raw,t,d in near:
    if not groups or t-groups[-1][-1][1]>100000:groups.append([])
    groups[-1].append((raw,t,d))
   for g in groups:
    print('  NZ',len(g),'span_ms',(g[-1][1]-g[0][1])/1000,'times',g[0][1],g[-1][1],'raws',collections.Counter(x[0] for x in g).most_common(5),'payloads',list(dict.fromkeys(x[2].hex(' ') for x in g))[:6])
