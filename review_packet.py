"""Build or independently replay an unsigned ordinary review packet from exact Git commits."""
import argparse,hashlib,io,json
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from draft_scope import draft
from changed_scope import checked
from content_preview import blob,render
from batch_snapshot import snapshot,TooLarge
NAME=('manifest.json','review.html','receipt.json')
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def members_with_pairs(repo,base,head):
 try:m,pairs=snapshot(repo,base,head)
 except TooLarge:
  m=draft(repo,base,head)['proposed_manifest']
  if checked(repo,m)['status']!='exact_changed_scope_match':raise ValueError('native scope mismatch')
  pairs={r['path']:(blob(repo,base,r['path']),blob(repo,head,r['path'])) for r in m['changes']}
 page,withheld=render(m,pairs)
 manifest=canonical(m);html=page.encode()
 receipt=canonical({'schema':'guard-unsigned-review-packet-v1','base':base,'candidate':head,'changed_paths':len(m['changes']),'text_withheld':withheld,'manifest_sha256':sha(manifest),'review_html_sha256':sha(html),'approval_transferred':False})
 return dict(zip(NAME,(manifest,html,receipt))),pairs
def members(repo,base,head):return members_with_pairs(repo,base,head)[0]
def pack(items):
 if set(items)!=set(NAME):raise ValueError('packet members')
 output=io.BytesIO()
 with ZipFile(output,'w') as z:
  for name in NAME:
   i=ZipInfo(name,(2026,1,1,0,0,0));i.compress_type=ZIP_DEFLATED;i.external_attr=0o100644<<16
   z.writestr(i,items[name])
 return output.getvalue()
def verify_bytes(raw,expected):
 if len(raw)>50_000_000:raise ValueError('packet too big')
 with ZipFile(io.BytesIO(raw)) as z:
  infos=z.infolist()
  if len(infos)!=len(NAME) or set(i.filename for i in infos)!=set(NAME):raise ValueError('packet members')
  for i in infos:
   e=expected[i.filename]
   if i.file_size!=len(e) or z.read(i)!=e:raise ValueError('packet does not match independent local commit replay')
 return {'status':'independent_unsigned_packet_match','manifest_sha256':sha(expected['manifest.json']),'approval_transferred':False}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['create','review'])
 for k in ('repo','base','candidate','packet'):p.add_argument('--'+k,required=True)
 p.add_argument('--manifest-out',help='optional new exact manifest file after independent review, still unsigned')
 a=p.parse_args();items=members(Path(a.repo).resolve(strict=True),a.base,a.candidate);packet=Path(a.packet)
 if a.action=='create':
  if a.manifest_out:raise ValueError('manifest-out only on independent replay')
  with packet.open('xb') as f:f.write(pack(items))
  print(json.dumps({'status':'unsigned_packet_created','approval_transferred':False}))
 else:
  if packet.stat().st_size>50_000_000:raise ValueError('packet too big')
  result=verify_bytes(packet.read_bytes(),items)
  if a.manifest_out:
   with Path(a.manifest_out).open('xb') as f:f.write(items['manifest.json'])
  print(json.dumps(result))
if __name__=='__main__':main()
