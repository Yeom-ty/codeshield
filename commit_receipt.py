"""Read-only binding of a declared local file receipt to an exact Git commit.
No network, checkout, shell, script execution or worktree trust. Not a CI attestation.
"""
import hashlib,json,re,subprocess,sys
from pathlib import Path
from normal_paths import supported_path
PATHSEG=re.compile(r"[A-Za-z0-9_.-]+")
DIGEST=re.compile(r"[0-9a-f]{64}")
def git(repo,*args):
 return subprocess.run(["git","-C",str(repo),*args],capture_output=True,check=False,timeout=10)
def validate(receipt):
 if not isinstance(receipt,dict) or receipt.get('schema')!='codeshield-local-files-v1':raise ValueError('receipt format')
 rows=receipt.get('files')
 if not isinstance(rows,list) or not 1<=len(rows)<=128:raise ValueError('receipt count')
 seen=set();total=0
 for row in rows:
  if not isinstance(row,dict):raise ValueError('receipt row')
  p=row.get('path'); n=row.get('bytes'); digest=row.get('sha256')
  if not supported_path(p) or p in seen:raise ValueError('path')
  if type(n) is not int or not 0<=n<=5_000_000 or not isinstance(digest,str) or not DIGEST.fullmatch(digest):raise ValueError('bytes/digest')
  total+=n;seen.add(p)
 if total>15_000_000:raise ValueError('total')
 return rows
def inspect(repo,commit,receipt,absent=()):
 rows=validate(receipt)
 if not isinstance(commit,str) or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',commit):raise ValueError('exact commit required')
 if len(absent)>128 or any(not supported_path(p) for p in absent) or len(set(absent))!=len(absent) or set(absent)&{r['path'] for r in rows}:raise ValueError('absence paths')
 # No implicit reference, abbreviated SHA, tag peeling or working tree. Missing object is different from wrong evidence.
 typ=git(repo,'cat-file','-t',commit)
 if typ.returncode or typ.stdout!=b'commit\n':return {'commit':commit,'status':'unavailable_commit','files':[],'absent':[]}
 def entry(p):
  q=git(repo,'--literal-pathspecs','ls-tree','-z',commit,'--',p)
  if q.returncode:return 'unavailable_tree',None
  if not q.stdout:return 'missing',None
  row=q.stdout.rstrip(b'\0').split(b'\0')
  if len(row)!=1:return 'unavailable_tree',None
  meta,name=row[0].split(b'\t',1); mode,kind,oid=meta.decode('ascii').split()
  if name!=p.encode('utf-8') or kind!='blob' or mode not in ('100644','100755'):return 'non_regular',None
  return 'regular',oid
 results=[];absence=[]
 for r in rows:
  p=r['path'];state,oid=entry(p)
  if state=='regular':
   sz=git(repo,'cat-file','-s',oid)
   if sz.returncode:state='unavailable_blob'
   elif int(sz.stdout)!=r['bytes']:state='size_mismatch'
   else:
    b=git(repo,'cat-file','blob',oid)
    if b.returncode:state='unavailable_blob'
    elif len(b.stdout)!=r['bytes']:state='size_mismatch'
    else:state='equal' if hashlib.sha256(b.stdout).hexdigest()==r['sha256'] else 'digest_mismatch'
  results.append({'path':p,'state':state})
 for p in absent:
  state,_=entry(p)
  absence.append({'path':p,'state':'absent' if state=='missing' else 'present' if state in ('regular','non_regular') else state})
 ok=all(x['state']=='equal' for x in results) and all(x['state']=='absent' for x in absence)
 unavailable=any(x['state'].startswith('unavailable') for x in results+absence)
 return {'commit':commit,'status':'unknown' if unavailable else 'selected_scope_match' if ok else 'mismatch','files':results,'absent':absence}
if __name__=='__main__':
 repo,commit,receipt,*absent=sys.argv[1:]
 print(json.dumps(inspect(repo,commit,json.loads(Path(receipt).read_text()),absent),indent=2))
