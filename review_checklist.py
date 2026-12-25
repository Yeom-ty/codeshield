"""Create independent, local review checklist; never grants approval."""
import argparse,html,json,hashlib
from pathlib import Path
from review_packet import members,verify_bytes
SCRIPT="'use strict';function collect(doc){const rows=[...doc.querySelectorAll('[data-review-entry]')].map(r=>({path:r.dataset.path,status:r.dataset.status,decision:r.querySelector('select').value,notes:r.querySelector('textarea').value,source_preview:r.dataset.preview}));return {schema:'guard-unsigned-reviewer-notes-v1',manifest_sha256:doc.getElementById('review-checklist').dataset.manifest,entries:rows,all_marked_reviewed:rows.every(r=>r.decision==='reviewed'),approval_transferred:false};}\ndocument.getElementById('notes-export').onclick=()=>{let data=collect(document),blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='unsigned-reviewer-notes.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};"
SCRIPT+="\nasync function restore(doc,file){\n const status=doc.getElementById('notes-import-status');\n try{\n  if(!file||file.size>1048576)throw Error('Choose notes JSON up to 1 MiB');\n  const d=JSON.parse(await file.text()),rows=[...doc.querySelectorAll('[data-review-entry]')];\n  const schema='guard-unsigned-reviewer-notes-v1';\n  if(!d||d.schema!==schema||d.approval_transferred!==false||d.manifest_sha256!==doc.getElementById('review-checklist').dataset.manifest)throw Error('Notes do not belong to this exact review manifest');\n  if(!Array.isArray(d.entries)||d.entries.length!==rows.length)throw Error('Notes row count differs');\n  const by=new Map();\n  for(const r of d.entries){\n   if(!r||typeof r.path!=='string'||by.has(r.path)||!['not_reviewed','reviewed','defer'].includes(r.decision)||typeof r.notes!=='string'||r.notes.length>10000)throw Error('Notes rows invalid');\n   by.set(r.path,r);\n  }\n  const next=rows.map(el=>{const r=by.get(el.dataset.path);if(!r||r.status!==el.dataset.status||r.source_preview!==el.dataset.preview)throw Error('Notes path/status/preview differs');return [el,r]});\n  // Atomic application only after every row validates. No approval imported.\n  for(const [el,r] of next){el.querySelector('select').value=r.decision;el.querySelector('textarea').value=r.notes;}\n  status.textContent=next.length+' notes rows restored; unsigned only.';\n }catch(e){status.textContent=e.message+'; no decisions changed.';}\n}\ndocument.getElementById('notes-import').onchange=async e=>{await restore(document,e.target.files[0]);e.target.value='';};\n"
def render_checklist(items):
 m=json.loads(items['manifest.json']);page=items['review.html'].decode()
 sections=page.split('<section>')
 if len(sections)!=len(m['changes'])+1 or '</main>' not in sections[-1]:raise ValueError('preview sections mismatch')
 q=lambda v:html.escape(str(v),quote=True)
 header='<section id="review-checklist" data-manifest="'+hashlib.sha256(items['manifest.json']).hexdigest()+'"><h2>Local reviewer notes</h2><p>Use the exact source diff below. For withheld files, inspect source bytes separately before marking reviewed. Notes are unsigned, not a review approval or test result.</p><ol>'
 for i,r in enumerate(m['changes']):
  piece=sections[i+1];withheld='Text preview withheld;' in piece
  ident='review-'+str(i+1)
  header+='<li data-review-entry data-path="'+q(r['path'])+'" data-status="'+q(r['status'])+'" data-preview="'+('withheld' if withheld else 'text')+'"><p><a href="#'+ident+'">'+q(r['path'])+'</a> · '+q(r['status'])+' · '+('source preview withheld' if withheld else 'source diff available')+'</p><label>Decision <select><option value="not_reviewed">Not reviewed</option><option value="reviewed">Reviewer marked reviewed</option><option value="defer">Needs further inspection</option></select></label><label> Notes <textarea rows="2"></textarea></label></li>'
 header+='</ol><button id="notes-export" type="button">Download unsigned notes JSON</button> <label>Resume prior unsigned notes <input id="notes-import" type="file" accept=".json,application/json"></label><p id="notes-import-status" role="status"></p></section>'
 body=sections[0]+header+''.join('<section id="review-'+str(i)+'">'+s for i,s in enumerate(sections[1:],1))
 return body+'<script>'+SCRIPT+'</script>'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('repo','base','candidate','packet','out'):p.add_argument('--'+k,required=True)
 a=p.parse_args();packet=Path(a.packet)
 if packet.stat().st_size>50_000_000:raise ValueError('packet too big')
 items=members(Path(a.repo).resolve(strict=True),a.base,a.candidate);verify_bytes(packet.read_bytes(),items)
 with open(a.out,'x',encoding='utf8') as f:f.write(render_checklist(items))
 print('Unsigned checklist created; no approval.')
if __name__=='__main__':main()
