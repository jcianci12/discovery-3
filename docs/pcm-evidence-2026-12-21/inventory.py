import gzip,csv,glob,collections,os
root=r'C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\captures'
for fn in glob.glob(root+r'\*.csv.gz'):
 c=collections.Counter(); dirs=collections.defaultdict(collections.Counter); samples=collections.defaultdict(list); ts=collections.defaultdict(list)
 with gzip.open(fn,'rt',newline='') as f:
  rd=csv.DictReader(f)
  for row in rd:
   idv=row.get('ID','').upper(); c[idv]+=1; dirs[idv][row.get('Dir','')]+=1
   if idv in ('108CF1F0','108DD070','17E80420','17D5FFF0','1544F9F0','17B452B0'):
    data=''.join(row.get(f'D{i}','') for i in range(1,9))[:int(row.get('LEN') or 0)*2]
    if len(samples[idv])<8:samples[idv].append(data)
    try:ts[idv].append(int(row['Time Stamp']))
    except:pass
 print('\nFILE',os.path.basename(fn),'ids',len(c),'total',sum(c.values()))
 print('top',c.most_common(35))
 for i in samples: print(i,c[i],dict(dirs[i]),samples[i], 'span', (min(ts[i]),max(ts[i])) if ts[i] else '')
