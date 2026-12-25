"""Export selected-file evidence from an explicitly trusted local Git checkout."""
import argparse,json,subprocess,sys
from pathlib import Path
from local_commit_server import start_git,parse
import commit_receipt
SCHEMA='codeshield-commit-evidence-v1'
BASIS='local_git_object_selected_paths_only'
def export(repo,commit,manifest,absent=()):
 repo=Path(repo).resolve(strict=True)
 if not repo.is_dir() or start_git(repo,'rev-parse','--is-inside-work-tree').stdout!=b'true\n':
  raise ValueError('trusted local Git working checkout required')
 rows=commit_receipt.validate(manifest)
 manifest={'schema':'codeshield-local-files-v1','files':sorted(({k:r[k] for k in ('path','bytes','sha256')} for r in rows),key=lambda x:x['path'])}
 report=commit_receipt.inspect(repo,commit,manifest,tuple(sorted(absent)))
 return {'schema':SCHEMA,'basis':BASIS,'commit':commit,'manifest':manifest,'expected_absent':sorted(absent),'result':{k:report[k] for k in ('status','files','absent')}}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',required=True);p.add_argument('--commit',required=True);p.add_argument('--manifest',required=True);p.add_argument('--absent',action='append',default=[]);a=p.parse_args()
 try:
  with open(a.manifest,'rb') as f: b=f.read(80001)
  if not 1<=len(b)<=80000:raise ValueError('manifest size')
  receipt=export(a.repo,a.commit,parse(b),a.absent)
  print(json.dumps(receipt,sort_keys=True,indent=2))
  return {'selected_scope_match':0,'mismatch':1,'unknown':2,'unavailable_commit':2}[receipt['result']['status']]
 except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as e:
  print(f'Cannot export: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())

