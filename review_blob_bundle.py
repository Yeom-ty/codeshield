"""Independent reviewer evidence bundle for exact committed original bytes; unsigned."""
import argparse,hashlib,io,json
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from content_preview import blob
from review_packet import members_with_pairs,verify_bytes,canonical
def bundle(items,pairs):
 m=json.loads(items['manifest.json']);index=[]
 out=io.BytesIO();total=0
 with ZipFile(out,'w') as z:
  def add(name,data):
   nonlocal total
   total+=len(data)
   if total>48*1024*1024:raise ValueError('bundle bytes bound')
   i=ZipInfo(name,(2026,1,1,0,0,0));i.compress_type=ZIP_DEFLATED;i.external_attr=0o100644<<16
   z.writestr(i,data)
  for name in ('manifest.json','review.html','receipt.json'):add(name,items[name])
  for j,r in enumerate(m['changes']):
   old,new=pairs[r['path']]
   if (old is None)!=(r['status']=='A') or (new is None)!=(r['status']=='D'):raise ValueError('presence mismatch')
   if new is not None and (len(new)!=r['bytes'] or hashlib.sha256(new).hexdigest()!=r['sha256']):raise ValueError('candidate mismatch')
   row={'path':r['path'],'status':r['status'],'before':None,'after':None}
   for side,data in (('before',old),('after',new)):
    if data is None:continue
    name=f'blobs/{j+1:04d}.{side}.bin';add(name,data)
    row[side]={'entry':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
   index.append(row)
  add('blob-index.json',canonical({'schema':'guard-unsigned-blob-review-v1','approval_transferred':False,'base':m['base'],'candidate':m['candidate'],'entries':index}))
  add('READ-ME.txt',b'Unsigned, exact commit review evidence from independent local replay. Read review.html, manifest.json and blob-index.json. Files in blobs/ retain original bytes, but use neutral .bin names. Inspect with a suitable non-executing viewer. These are not installed or executed. A signature is a separate reviewer decision.\n')
 return out.getvalue()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('repo','base','candidate','packet','out'):p.add_argument('--'+k,required=True)
 a=p.parse_args();repo=Path(a.repo).resolve(strict=True);packet=Path(a.packet)
 if packet.stat().st_size>50_000_000:raise ValueError('packet too big')
 items,pairs=members_with_pairs(repo,a.base,a.candidate);verify_bytes(packet.read_bytes(),items)
 raw=bundle(items,pairs)
 with open(a.out,'xb') as f:f.write(raw)
 print(json.dumps({'status':'unsigned_independent_blob_export','sha256':hashlib.sha256(raw).hexdigest(),'approval_transferred':False}))
if __name__=='__main__':main()
