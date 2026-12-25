"""Create an unapproved exact-change manifest draft from trusted local objects."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
from changed_scope import SHA,REG,pathok,SCHEMA
from local_commit_server import start_git as git
def draft(repo,base,candidate):
 if not all(isinstance(x,str) and SHA.fullmatch(x) for x in (base,candidate)) or len(base)!=len(candidate):raise ValueError('exact same-format commit IDs required')
 for x in (base,candidate):
  t=git(repo,'cat-file','-t',x)
  if t.returncode or t.stdout!=b'commit\n':raise ValueError('commit unavailable')
 t=git(repo,'-c','diff.ignoreSubmodules=none','diff-tree','--no-commit-id','--no-renames','--no-ext-diff','--no-textconv','--ignore-submodules=none','--raw','--abbrev='+str(len(base)),'-r','-z',base,candidate,'--')
 if t.returncode:raise ValueError('diff unavailable')
 data=t.stdout.split(b'\0')
 if data[-1]!=b'' or len(data)%2!=1 or len(data)>1025:raise ValueError('scope limit')
 changes=[]
 for a,b in zip(data[::2],data[1::2]):
  old,new,oid0,oid1,status=a[1:].decode('ascii').split(); p=b.decode('utf-8','strict')
  if not pathok(p) or status not in ('A','D','M') or (status=='A' and old!='000000') or (status!='A' and old not in REG) or (status=='D' and new!='000000') or (status!='D' and new not in REG):raise ValueError('unsupported path or status')
  r=dict(path=p,status=status,before_mode=old)
  if status!='D':
   q=git(repo,'cat-file','-s',oid1)
   if q.returncode or not 0<=int(q.stdout)<=5_000_000:raise ValueError('blob unavailable or over limit')
   n=int(q.stdout);q=git(repo,'cat-file','blob',oid1)
   if q.returncode or len(q.stdout)!=n:raise ValueError('blob unavailable')
   r.update(mode=new,bytes=n,sha256=hashlib.sha256(q.stdout).hexdigest())
  changes.append(r)
 manifest=dict(schema=SCHEMA,base=base,candidate=candidate,changes=sorted(changes,key=lambda x:x['path']))
 if len(json.dumps(manifest).encode())>200000:raise ValueError('proposed manifest exceeds conservative size bound')
 return dict(schema='codeshield-unapproved-scope-draft-v1',state='requires_independent_review',proposed_manifest=manifest)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',required=True);p.add_argument('--base',required=True);p.add_argument('--candidate',required=True);a=p.parse_args()
 try:
  repo=Path(a.repo).resolve(strict=True)
  if not repo.is_dir() or git(repo,'rev-parse','--is-inside-work-tree').stdout!=b'true\n':raise ValueError('trusted local checkout required')
  print(json.dumps(draft(repo,a.base,a.candidate),sort_keys=True,indent=2));return 0
 except (OSError,ValueError,UnicodeError,subprocess.SubprocessError) as e: print(str(e),file=sys.stderr);return 2
