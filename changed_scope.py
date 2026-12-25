"""Gate exact changed scope between two trusted, explicitly selected local commit IDs."""
import argparse,hashlib,json,re,subprocess,sys
from normal_paths import supported_path
from pathlib import Path
from local_commit_server import start_git as git,parse
SCHEMA='codeshield-changed-scope-v1'
SHA=re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})')
SEG=re.compile(r'[A-Za-z0-9_.-]+')
REG={'100644','100755'}
def pathok(p):
 return supported_path(p)
def checked(repo,manifest):
 if not isinstance(manifest,dict) or set(manifest)!={'schema','base','candidate','changes'} or manifest['schema']!=SCHEMA:raise ValueError('manifest shape')
 base,candidate,changes=[manifest[x] for x in ('base','candidate','changes')]
 if not all(isinstance(x,str) and SHA.fullmatch(x) for x in (base,candidate)) or len(base)!=len(candidate):raise ValueError('exact same-format object IDs required')
 if not isinstance(changes,list) or len(changes)>512:raise ValueError('scope limit')
 expected={}
 for row in changes:
  if not isinstance(row,dict) or not pathok(row.get('path')) or row['path'] in expected:raise ValueError('invalid or duplicate path')
  status=row.get('status')
  keys={'path','status','before_mode'}|({'mode','bytes','sha256'} if status!='D' else set())
  if set(row)!=keys or status not in ('A','D','M') or (row['before_mode']!='000000' if status=='A' else row['before_mode'] not in REG):raise ValueError('invalid expected status/mode')
  if status!='D' and (row['mode'] not in REG or type(row['bytes']) is not int or not 0<=row['bytes']<=5_000_000 or not isinstance(row['sha256'],str) or not re.fullmatch('[0-9a-f]{64}',row['sha256'])):raise ValueError('invalid expected content')
  expected[row['path']]=row
 report=dict(basis='exact_base_candidate_tree_delta_only',base=base,candidate=candidate,extra=[],missing=[],different=[],unsupported=[],checked_changes=0)
 def finish(status):
  report['status']=status;return report
 for c in (base,candidate):
  t=git(repo,'cat-file','-t',c)
  if t.returncode or t.stdout!=b'commit\n':return finish('unavailable')
 t=git(repo,'-c','diff.ignoreSubmodules=none','diff-tree','--no-commit-id','--no-renames','--no-ext-diff','--no-textconv','--ignore-submodules=none','--raw','--abbrev='+str(len(base)),'-r','-z',base,candidate,'--')
 if t.returncode:return finish('unavailable')
 data=t.stdout.split(b'\0')
 if data[-1]!=b'' or len(data)%2!=1 or len(data)>1025:return finish('unavailable')
 actual={}
 for a,b in zip(data[::2],data[1::2]):
  old,new,oid0,oid1,status=a[1:].decode('ascii').split()
  p=b.decode('utf-8','backslashreplace')
  if not pathok(p) or status not in ('A','D','M') or old not in REG|{'000000'} or new not in REG|{'000000'}:
   report['unsupported'].append(p);continue
  actual[p]=(old,new,oid1,status)
 report['extra']=sorted(actual.keys()-expected.keys())
 report['missing']=sorted(expected.keys()-actual.keys())
 for p in sorted(actual.keys()&expected.keys()):
  old,new,oid,status=actual[p]; row=expected[p]; report['checked_changes']+=1
  if status!=row['status'] or old!=row['before_mode'] or (status!='D' and new!=row['mode']):report['different'].append(p);continue
  if status=='D':continue
  q=git(repo,'cat-file','-s',oid)
  if q.returncode:return finish('unavailable')
  if int(q.stdout)!=row['bytes']:report['different'].append(p);continue
  q=git(repo,'cat-file','blob',oid)
  if q.returncode:return finish('unavailable')
  if len(q.stdout)!=row['bytes'] or hashlib.sha256(q.stdout).hexdigest()!=row['sha256']:report['different'].append(p)
 if report['unsupported']:return finish('unsupported')
 return finish('changed_scope_mismatch' if any(report[k] for k in ('extra','missing','different')) else 'exact_changed_scope_match')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',required=True);p.add_argument('--manifest',required=True);a=p.parse_args()
 try:
  repo=Path(a.repo).resolve(strict=True)
  if not repo.is_dir() or git(repo,'rev-parse','--is-inside-work-tree').stdout!=b'true\n':raise ValueError('trusted local checkout required')
  with open(a.manifest,'rb') as f:b=f.read(256001)
  if not 1<=len(b)<=256000:raise ValueError('manifest size')
  r=checked(repo,parse(b));r["manifest_sha256"]=hashlib.sha256(b).hexdigest();print(json.dumps(r,sort_keys=True,indent=2))
  return {'exact_changed_scope_match':0,'changed_scope_mismatch':1}.get(r['status'],2)
 except (OSError,ValueError,subprocess.SubprocessError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())

