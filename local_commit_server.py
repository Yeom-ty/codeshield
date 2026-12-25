"""Local trusted-fixture Guard UI and immutable Git object check."""
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
from urllib.parse import urlparse
import argparse,json,subprocess,os
import commit_receipt as receipt
def start_git(repo,*args):
 # Read local objects only, no lazy promisor fetch, replacement refs or global credential helpers.
 e={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
 e.update(GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1',GIT_ALLOW_PROTOCOL='',GIT_CONFIG_NOSYSTEM='1',
          GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0',GIT_OPTIONAL_LOCKS='0')
 return subprocess.run(['git','--no-optional-locks','-C',str(repo),*args],env=e,capture_output=True,timeout=5,check=False)
receipt.git=start_git
def parse(s):
 def no_dupes(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError('duplicate JSON key')
   out[k]=v
  return out
 return json.loads(s,object_pairs_hook=no_dupes,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
def server(ui,repo,port=0):
 ui=Path(ui).resolve();repo=Path(repo).resolve(strict=True)
 if not repo.is_dir() or start_git(repo,'rev-parse','--is-inside-work-tree').stdout!=b'true\n':raise ValueError('select a trusted local fixture checkout at startup')
 static={}
 for p in ui.rglob('*'):
  if p.is_file() and not p.is_symlink() and p.suffix in ('.html','.js','.css','.json','.jsonl') and '__pycache__' not in p.parts:
   static['/'+p.relative_to(ui).as_posix()]=p
 static['/']=ui/'index.html'
 types={'.html':'text/html; charset=utf-8','.js':'application/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.jsonl':'application/x-ndjson'}
 class H(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  @property
  def host(self):return f'127.0.0.1:{self.server.server_port}'
  def send(self,code,body,content):
   self.send_response(code);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
   self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
   self.end_headers();self.wfile.write(body)
  def out(self,code,x):self.send(code,json.dumps(x,ensure_ascii=False).encode(),'application/json; charset=utf-8')
  def do_GET(self):
   if self.headers.get('Host')!=self.host:return self.out(403,{'error':'loopback host only'})
   if self.path not in static:return self.out(404,{'error':'not found'})
   p=static[self.path];self.send(200,p.read_bytes(),types[p.suffix])
  def do_POST(self):
   if self.headers.get('Host')!=self.host or self.headers.get('Origin')!='http://'+self.host:return self.out(403,{'error':'same-origin loopback only'})
   if self.path!='/api/commit-receipt':return self.out(404,{'error':'not found'})
   if self.headers.get_content_type()!='application/json':return self.out(415,{'error':'JSON only'})
   try:
    self.connection.settimeout(8)
    n=int(self.headers.get('Content-Length','0'))
    if not 1<=n<=120000:return self.out(413,{'error':'request size'})
    body=self.rfile.read(n)
    if len(body)!=n:raise ValueError('incomplete input')
    x=parse(body)
    if not isinstance(x,dict) or set(x)!={'commit','manifest','absent'} or not isinstance(x['absent'],list):raise ValueError('unexpected fields')
    result=receipt.inspect(repo,x['commit'],x['manifest'],tuple(x['absent']))
    result['basis']='local_git_object_selected_paths_only'
    return self.out(200,result)
   except (ValueError,UnicodeError,TypeError):return self.out(422,{'error':'invalid exact SHA, manifest or absence paths'})
   except (OSError,subprocess.SubprocessError):return self.out(503,{'error':'local object inspection unavailable'})
 return HTTPServer(('127.0.0.1',port),H)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--repo',required=True,help='trusted local fixture checkout, not a remote URL');p.add_argument('--port',type=int,default=8686);a=p.parse_args()
 s=server(Path(__file__).resolve().parent,a.repo,a.port);print(f'http://127.0.0.1:{s.server_port}',flush=True);s.serve_forever()

