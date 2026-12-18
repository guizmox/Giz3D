"""One to five tiers. Input lists are near first. ARM reads far first."""
import struct
def table(limits,band,payload,squared=False):
 n=len(limits)
 assert 1<=n<=5 and len(payload)==n
 bands=[band]*n if isinstance(band,int) else band
 assert len(bands)==n
 rows=[]
 for i,(limit,gap,(offset,count)) in enumerate(zip(limits,bands,payload)):
  assert 0<limit<=limit+gap<32000 and (i+1==n or limit+gap<limits[i+1])
  encode=lambda x:x*x if squared else x
  rows.append(struct.pack('<4I',encode(limit),encode(limit+gap),offset,count))
 return b''.join(reversed(rows))+bytes(8)
def selector(label,cursor,metric,previous,level='r3',tmp='r12'):
 # Incoming state 0 hidden, 1 farthest. Stop at first failed boundary
 # or the zero sentinel. Unsigned compare also handles large squared distances.
 return f''' mov {level},#0
{label}Scan:
 cmp {previous},{level}
 ldrgt {tmp},[{cursor},#4]
 ldrle {tmp},[{cursor}]
 cmp {tmp},{metric}
 addhi {cursor},{cursor},#16
 addhi {level},{level},#1
 bhi {label}Scan
 cmp {level},#0'''
