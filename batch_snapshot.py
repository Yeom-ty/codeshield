"""Fast exact native Git immutable blob snapshot for ordinary local review."""
import hashlib,json,os,re,subprocess
from pathlib import Path
from changed_scope import SHA,REG,pathok,SCHEMA
from local_commit_server import start_git as git
class TooLarge(Exception):pass
def batch(repo,oids,check):
 e={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
 e.update(GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1',GIT_ALLOW_PROTOCOL='',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',GIT_OPTIONAL_LOCKS='0')
 args=['git','--no-optional-locks','-C',str(repo),'cat-file','--batch-check' if check else '--batch']
 p=subprocess.run(args,input=(''.join(x+'\n' for x in oids)).encode('ascii'),env=e,capture_output=True,timeout=5)
 if p.returncode:raise ValueError('batch object unavailable')
 return p.stdout
def parse_header(line,oid):
 fields=line.decode('ascii').split()
 if len(fields)!=3 or fields[0]!=oid or fields[1]!='blob' or not fields[2].isdigit():raise ValueError('unexpected blob identity')
 n=int(fields[2])
 if n>5_000_000:raise ValueError('blob above original limit')
 return n
def read_objects(repo,oids):
 if not oids:return {}
 sizes=batch(repo,oids,True).splitlines()
 if len(sizes)!=len(oids):raise ValueError('batch size count')
 expected=[parse_header(s,x) for s,x in zip(sizes,oids)]
 if sum(expected)>48_000_000:raise TooLarge()
 raw=batch(repo,oids,False);at=0;out={}
 for oid,n in zip(oids,expected):
  end=raw.index(b'\n',at)
  if parse_header(raw[at:end],oid)!=n:raise ValueError('batch size changed')
  start=end+1;stop=start+n
  if raw[stop:stop+1]!=b'\n':raise ValueError('batch frame')
  out[oid]=raw[start:stop];at=stop+1
 if at!=len(raw):raise ValueError('extra batch data')
 return out
def snapshot(repo,base,candidate):
 if not all(isinstance(x,str) and SHA.fullmatch(x) for x in (base,candidate)) or len(base)!=len(candidate):raise ValueError('exact same-format commit IDs required')
 for x in (base,candidate):
  p=git(repo,'cat-file','-t',x)
  if p.returncode or p.stdout!=b'commit\n':raise ValueError('commit unavailable')
 t=git(repo,'-c','diff.ignoreSubmodules=none','diff-tree','--no-commit-id','--no-renames','--no-ext-diff','--no-textconv','--ignore-submodules=none','--raw','--abbrev='+str(len(base)),'-r','-z',base,candidate,'--')
 if t.returncode:raise ValueError('diff unavailable')
 raw=t.stdout.split(b'\0')
 if raw[-1]!=b'' or len(raw)%2!=1 or len(raw)>1025:raise ValueError('scope limit')
 entries=[];oids=set();zero='0'*len(base);seen=set()
 for a,b in zip(raw[::2],raw[1::2]):
  old,new,o0,o1,status=a[1:].decode('ascii').split();path=b.decode('utf8','strict')
  if not pathok(path) or path in seen or status not in ('A','D','M') or (status=='A' and old!='000000') or (status!='A' and old not in REG) or (status=='D' and new!='000000') or (status!='D' and new not in REG):raise ValueError('unsupported path/status')
  if not all(SHA.fullmatch(x) and len(x)==len(base) for x in (o0,o1)) or (o0==zero)!=(status=='A') or (o1==zero)!=(status=='D'):raise ValueError('unexpected raw object identity')
  seen.add(path);oids.update(x for x in (o0,o1) if x!=zero)
  entries.append((path,status,old,new,o0,o1))
 objects=read_objects(repo,sorted(oids));changes=[];pairs={}
 for path,status,old,new,o0,o1 in sorted(entries):
  x,y=objects.get(o0),objects.get(o1);r=dict(path=path,status=status,before_mode=old)
  if y is not None:r.update(mode=new,bytes=len(y),sha256=hashlib.sha256(y).hexdigest())
  changes.append(r);pairs[path]=(x,y)
 m=dict(schema=SCHEMA,base=base,candidate=candidate,changes=changes)
 if len(json.dumps(m).encode())>200000:raise ValueError('proposed manifest exceeds bound')
 return m,pairs
