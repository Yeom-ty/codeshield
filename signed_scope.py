"""Require established OpenSSH reviewer signatures before checking the exact local change scope."""
import argparse,hashlib,json,re,subprocess,sys
from pathlib import Path
from changed_scope import checked,SHA,SCHEMA
from local_commit_server import start_git as git,parse
NS='codeshield-scope-v1'
def report(repo,manifest,signature,allowed,principal,base,candidate,ssh='/usr/bin/ssh-keygen'):
 if not all(isinstance(k,str) and SHA.fullmatch(k) for k in (base,candidate)) or len(base)!=len(candidate):
  raise ValueError('provide exact expected base and candidate IDs')
 if not re.fullmatch(r'[A-Za-z0-9_.@+-]{1,128}',principal):raise ValueError('invalid configured reviewer principal')
 for name,limit in ((signature,16384),(allowed,65536),(manifest,256000)):
  if not name.is_file() or not 1<=name.stat().st_size<=limit:raise ValueError('missing or oversized input')
 with manifest.open('rb') as f:b=f.read(256001)
 if not 1<=len(b)<=256000:raise ValueError('manifest size')
 m=parse(b)
 if not isinstance(m,dict) or m.get('schema')!=SCHEMA or (m.get('base'),m.get('candidate'))!=(base,candidate):
  raise ValueError('unsigned draft or manifest does not name this requested commit pair')
 p=subprocess.run([ssh,'-Y','verify','-f',str(allowed),'-I',principal,'-n',NS,'-s',str(signature)],input=b,capture_output=True,timeout=5)
 if p.returncode:raise ValueError('reviewer signature not verified under configured policy')
 z=checked(repo,m);z['manifest_sha256']=hashlib.sha256(b).hexdigest()
 return z
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for option in ('repo','manifest','signature','allowed-signers','principal','base','candidate'):p.add_argument('--'+option,required=True)
 a=p.parse_args()
 try:
  repo=Path(a.repo).resolve(strict=True)
  if not repo.is_dir() or git(repo,'rev-parse','--is-inside-work-tree').stdout!=b'true\n':raise ValueError('trusted local checkout required')
  z=report(repo,Path(a.manifest).resolve(),Path(a.signature).resolve(),Path(a.allowed_signers).resolve(),a.principal,a.base,a.candidate)
  print('Approved manifest signature checked for configured reviewer '+a.principal+'; export itself is unsigned.',file=sys.stderr)
  print(json.dumps(z,sort_keys=True,indent=2))
  return {'exact_changed_scope_match':0,'changed_scope_mismatch':1}.get(z['status'],2)
 except (OSError,ValueError,UnicodeError,subprocess.SubprocessError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())

