"""Offline exact-commit content review, no approval or signature status implied."""
import argparse,hashlib,html,json,subprocess,sys,difflib
from pathlib import Path
from changed_scope import checked
from draft_scope import draft
from local_commit_server import start_git as git

def blob(repo,commit,path):
    # Literal exact path; no revision interpolation or working tree reads.
    x=git(repo,'--literal-pathspecs','ls-tree','-z',commit,'--',path)
    if x.returncode:raise ValueError('tree lookup unavailable')
    entries=x.stdout.rstrip(b'\0').split(b'\0') if x.stdout else []
    if not entries:return None
    if len(entries)!=1:raise ValueError('ambiguous path')
    metadata,name=entries[0].split(b'\t',1)
    mode,kind,oid=metadata.split()
    if name!=path.encode('utf8') or kind!=b'blob' or mode not in (b'100644',b'100755'):raise ValueError('unsupported exact path')
    q=git(repo,'cat-file','-s',oid.decode())
    if q.returncode or int(q.stdout)>5_000_000:raise ValueError('blob size unavailable or above existing bound')
    q=git(repo,'cat-file','blob',oid.decode())
    if q.returncode:raise ValueError('blob read failed')
    return q.stdout

def render(m, pairs):
    esc=lambda v:html.escape(str(v),quote=True)
    sha=lambda b:hashlib.sha256(b).hexdigest()
    sections=[]
    withheld=0
    for r in m['changes']:
        p=r['path'];old,new=pairs[p]
        if (old is None)!=(r['status']=='A') or (new is None)!=(r['status']=='D'):raise ValueError('presence mismatch')
        if new is not None and (len(new)!=r['bytes'] or sha(new)!=r['sha256']):raise ValueError('new blob/manifest mismatch')
        def summary(b):return 'Absent' if b is None else str(len(b))+' bytes; SHA-256 '+sha(b)
        try:
            if max(len(old or b''),len(new or b''))>65536:raise ValueError('preview limit')
            # JSON-escape each exact line, preserves CR LF and control characters explicitly.
            def lines(b):
                if b is None:return []
                if b'\0' in b:raise ValueError('nontext')
                return [json.dumps(x,ensure_ascii=False)+'\n' for x in b.decode('utf8','strict').splitlines(keepends=True)]
            diff=''.join(difflib.unified_diff(lines(old),lines(new),'before','after'))
            detail='<pre>'+esc(diff or '(No text change; check file modes.)')+'</pre>'
        except (ValueError,UnicodeError):
            withheld+=1;detail='<p>Text preview withheld; inspect exact blob separately.</p>'
        sections.append('<section><h2>'+esc(p)+'</h2><p>Change '+esc(r['status'])+'; mode '+esc(r['before_mode'])+' → '+esc(r.get('mode','absent'))+'</p><p>Before: <code>'+esc(summary(old))+'</code><br>After: <code>'+esc(summary(new))+'</code></p>'+detail+'</section>')
    head='<meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Exact change review</title><style>body{font:16px system-ui;max-width:980px;margin:auto;padding:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f2f2;padding:12px}code{overflow-wrap:anywhere}section{border-top:1px solid #bbb}</style>'
    return '<!doctype html>'+head+'<main><h1>Exact change content preview</h1><p>Unsigned review aid only; no approval or test execution implied. Literal source lines JSON quoted to show controls and line endings.</p><p>Base: <code>'+esc(m['base'])+'</code><br>Candidate: <code>'+esc(m['candidate'])+'</code></p><p>Text withheld for '+str(withheld)+' files.</p>'+''.join(sections)+'</main>',withheld

def review(repo,base,head):
    m=draft(repo,base,head)['proposed_manifest']
    if checked(repo,m)['status']!='exact_changed_scope_match':raise ValueError('native scope mismatch')
    pairs={r['path']:(blob(repo,base,r['path']),blob(repo,head,r['path'])) for r in m['changes']}
    return render(m,pairs)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','base','candidate','out'):p.add_argument('--'+k,required=True)
    a=p.parse_args()
    page,withheld=review(Path(a.repo).resolve(strict=True),a.base,a.candidate)
    with open(a.out,'x',encoding='utf8') as f:f.write(page)
    print(json.dumps({'status':'unsigned_content_preview','withheld':withheld,'approval_transferred':False}))
if __name__=='__main__':main()
