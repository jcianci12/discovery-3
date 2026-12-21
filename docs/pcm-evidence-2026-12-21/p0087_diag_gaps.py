import gzip,csv,datetime,collections,statistics
p=r'C:\Users\jcian\OneDrive\Desktop\IT\discovery-3\captures\p0087-event-2026-12-19.csv.gz'
rows=[]
with gzip.open(p,'rt',newline='') as f:
 for r in csv.DictReader(f): rows.append((datetime.datetime.fromisoformat(r['host_time']),r['segment'],r['id'],r['data']))
rows.sort()
print('n',len(rows),'first,last',rows[0][0],rows[-1][0])
for seg in ['pre','post']:
 x=[r for r in rows if r[1]==seg];print(seg,len(x),x[0][0],x[-1][0])
 gaps=[(x[i][0]-x[i-1][0]).total_seconds()*1000 for i in range(1,len(x))]
 print('gaps ms median',statistics.median(gaps),'p95',sorted(gaps)[int(.95*(len(gaps)-1))],'max',max(gaps))
 print('over 1s',[(x[i][0].isoformat(),round((x[i][0]-x[i-1][0]).total_seconds(),3),x[i][3]) for i in range(1,len(x)) if (x[i][0]-x[i-1][0]).total_seconds()>1])
print('last entries around trigger')
for t,seg,i,d in rows:
 if abs((t-datetime.datetime.fromisoformat('2026-12-19T16:06:24.646')).total_seconds())<6:print(t.isoformat(),seg,d)
