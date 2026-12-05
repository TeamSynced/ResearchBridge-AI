"""Local, pencil-friendly abstract workspace. Browser storage stays on this device."""
import json
from pathlib import Path
import streamlit as st
from services.papers import safe_url


HTML = r'''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{font:14px/1.4 system-ui,sans-serif;--bg:#f8efdd;--pane:#fff8eb;--line:#ae9c84;--ink:#30251f;--muted:#605348;--teal:#835a24;--note:#f5d484;--paper:#fffaed;--paperInk:#30251f}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--bg)}button,select,input,textarea{font:inherit}button,select{border:1px solid var(--line);border-radius:9px;background:var(--pane);color:var(--ink);padding:7px 9px;cursor:pointer}button:hover{border-color:var(--teal)}button.active{background:var(--teal);color:#fff8eb}button:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid var(--teal)}
.layout{display:grid;grid-template-columns:156px minmax(220px,1fr) minmax(250px,1fr);height:590px;gap:8px;padding:6px}.pane{min-width:0;background:var(--pane);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}.head{padding:10px;border-bottom:1px solid var(--line);display:flex;gap:6px;align-items:center;flex-wrap:wrap}.head strong{font-size:13px}.small{font-size:11px;color:var(--muted)}.docs{overflow:auto;padding:8px}.folder{margin:10px 0 4px;font-size:11px;font-weight:700;color:var(--teal);text-transform:uppercase}.doc{display:block;width:100%;text-align:left;margin:4px 0;padding:8px 7px;line-height:1.2}.doc.active{border-color:var(--teal);background:var(--note);color:var(--ink)}.move{width:100%;font-size:11px;margin:2px 0 7px;padding:3px}.document-scroll{position:relative;overflow:auto;flex:1;background:var(--paper);color:var(--paperInk)}.document-surface{position:relative;min-height:100%;padding:20px 23px 50px}.paper-title{font-size:17px;font-weight:700;margin:0 0 12px}.paper-text{white-space:pre-wrap;line-height:1.72;font-size:15px}.document-ink{position:absolute;inset:0;pointer-events:none;touch-action:none}.document-ink.drawing{pointer-events:auto;cursor:crosshair}.source{font-size:11px;color:var(--teal);text-decoration:none}.source:hover{text-decoration:underline}.board{position:relative;flex:1;overflow:hidden;background-image:radial-gradient(var(--line) 0.7px,transparent 0.7px);background-size:18px 18px}.board-ink,.links{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.board-ink.drawing{pointer-events:auto;cursor:crosshair}.note{position:absolute;z-index:3;width:160px;min-height:118px;border:1px solid var(--teal);border-radius:12px;background:var(--note);box-shadow:0 8px 18px #06162030;overflow:hidden}.note-quote{display:block;width:100%;border:0;border-radius:0;background:#fff7df;padding:7px 8px;text-align:left;font-size:11px;max-height:72px;overflow:auto;white-space:normal}.board{overflow:auto}.note.selected{outline:2px solid var(--teal)}.note-handle{cursor:grab;background:#dbb47466;padding:5px 8px;font-weight:700;font-size:11px;touch-action:none}.note textarea{display:block;width:100%;height:82px;resize:vertical;border:0;outline:0;background:transparent;color:var(--ink);padding:8px;font-size:12px}.note textarea::placeholder{color:var(--muted)}.status{padding:5px 10px;border-top:1px solid var(--line);font-size:11px;color:var(--muted)}
@media(max-width:650px){.layout{grid-template-columns:112px minmax(180px,1fr);grid-template-rows:290px 290px;height:590px}.docs-pane{grid-row:1 / 3}.board-pane{grid-column:2}.head{padding:6px}.head button{padding:5px;font-size:11px}}
body.notes-only {--pane:#fff8ed;--ink:#28231f;--line:#b6a694;--teal:#795837;--note:#fbe3a0;--bg:#f5e5d4}body.notes-only .layout{display:block;height:355px}body.notes-only .pane:not(.board-pane){display:none}body.notes-only .board-pane{height:100%}
body.fixed-document .layout{grid-template-columns:minmax(220px,1fr) minmax(250px,1fr)}body.fixed-document .docs-pane{display:none}
.head button.icon{width:30px;height:30px;padding:5px;display:inline-grid;place-items:center;border:0;background:transparent;border-radius:8px}.head button.icon:hover{background:#eadcc5}.head button.icon.active{background:var(--teal);color:white}.head button:disabled{opacity:.3;cursor:default}.head button svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}.head{gap:3px;padding:7px 9px}.head strong{margin-right:auto}.board-ink.drawing{z-index:5}.document-ink.drawing{z-index:5}</style></head><body class="__THEME__">
<div class="layout">
 <section class="pane docs-pane"><div class="head"><strong>Documents</strong><button id="add-folder" title="Create a folder">+ Folder</button></div><div class="docs" id="docs"></div></section>
 <section class="pane"><div class="head"><strong>Read</strong>__DOC_TOOLS__</div><div class="document-scroll" id="document-scroll"><div class="document-surface" id="document-surface"><div class="paper-title" id="paper-title"></div><div class="small" id="paper-label"></div><p class="paper-text" id="paper-text"></p><a class="source" id="source" target="_blank" rel="noopener noreferrer">Open original source ↗</a><canvas class="document-ink" id="document-ink"></canvas></div></div></section>
 <section class="pane board-pane"><div class="head"><strong>Linked notes</strong>__BOARD_TOOLS__</div><div class="board" id="board"><svg class="links" id="links"></svg><canvas class="board-ink" id="board-ink"></canvas></div><div class="status" id="status">Notes and ink are saved in this browser.</div></section>
</div><script id="paper-data" type="application/json">__PAPERS__</script><script>
const comparison=__COMPARISON__,workspaceId=__WORKSPACE_ID__;
const papers=JSON.parse(document.getElementById('paper-data').textContent);
let passageSelection=null;
let current=papers[0]?.id, folders=load('rb_folders_v1',['Reading tray']), assignment=load('rb_folders_for_papers_v1',{}), linkFirst=null, linking=false, docPen=false,boardPen=false;
const $=id=>document.getElementById(id), byId=id=>papers.find(p=>p.id===id), key=kind=>'rb_workspace_v1_'+kind+'_'+(workspaceId||current);
function load(k,fallback){try{return JSON.parse(localStorage.getItem(k))??fallback}catch{return fallback}}
function save(k,value){try{localStorage.setItem(k,JSON.stringify(value))}catch{$('status').textContent='Browser storage is full; notes may not persist.'}}
function state(){return load(key('notes'),{cards:[],links:[],docInk:[],boardInk:[]})}
function setState(value){save(key('notes'),value)}
function renderDocs(){const root=$('docs');root.replaceChildren();for(const folder of folders){const h=document.createElement('div');h.className='folder';h.textContent=folder;root.append(h);for(const paper of papers.filter(p=>(assignment[p.id]||'Reading tray')===folder)){const b=document.createElement('button');b.className='doc'+(paper.id===current?' active':'');b.textContent=paper.title;b.title=paper.title;b.onclick=()=>{current=paper.id;renderAll()};root.append(b);const move=document.createElement('select');move.className='move';move.title='Move paper to folder';for(const name of folders){const o=document.createElement('option');o.value=o.textContent=name;move.append(o)}move.value=folder;move.onchange=()=>{assignment[paper.id]=move.value;save('rb_folders_for_papers_v1',assignment);renderDocs()};root.append(move)}}}
function renderPaper(){passageSelection=null;const p=byId(current);$('paper-title').textContent=p.title;$('paper-label').textContent=p.scope|| (p.kind==='Background article'?'Wikipedia contributors · CC BY-SA 4.0':('Retrieved abstract · '+(p.date||'date unknown')));$('paper-text').textContent=p.abstract||'No preview text is available in this source record. Open the original source.';const source=$('source');source.href=p.url||'#';source.hidden=!p.url;requestAnimationFrame(()=>resizeCanvas($('document-ink'),$('document-surface'),state().docInk))}
function resizeCanvas(canvas,host,strokes){const w=host.clientWidth,h=host.clientHeight;canvas.width=Math.max(w,1);canvas.height=Math.max(h,1);canvas.style.width=w+'px';canvas.style.height=h+'px';drawStrokes(canvas,strokes)}
function drawLinks(s){const svg=$('links');svg.replaceChildren();const board=$('board');for(const [a,b] of s.links){const A=s.cards.find(c=>c.id===a),B=s.cards.find(c=>c.id===b);if(!A||!B)continue;const line=document.createElementNS('http://www.w3.org/2000/svg','line');line.setAttribute('x1',A.x+80);line.setAttribute('y1',A.y+58);line.setAttribute('x2',B.x+80);line.setAttribute('y2',B.y+58);line.setAttribute('stroke','#835a24');line.setAttribute('stroke-width','2');svg.append(line)}svg.setAttribute('viewBox',`0 0 ${board.clientWidth} ${board.clientHeight}`)}
function renderBoard(){const s=state(),board=$('board');board.querySelectorAll('.note').forEach(n=>n.remove());for(const card of s.cards){const el=document.createElement('div');el.className='note';el.style.left=card.x+'px';el.style.top=card.y+'px';el.dataset.id=card.id;const handle=document.createElement('div');handle.className='note-handle';handle.textContent='⋮⋮  Note';const area=document.createElement('textarea');area.placeholder='Write a thought, question, or connection…';area.value=card.text||'';area.oninput=()=>{card.text=area.value;const latest=state();const saved=latest.cards.find(c=>c.id===card.id);if(saved)saved.text=area.value;setState(latest)};handle.onclick=()=>{if(!linking)return;if(!linkFirst){linkFirst=card.id;el.classList.add('selected');$('status').textContent='Tap a second note to connect them.'}else if(linkFirst!==card.id){const latest=state();if(!latest.links.some(pair=>pair.includes(linkFirst)&&pair.includes(card.id)))latest.links.push([linkFirst,card.id]);setState(latest);linkFirst=null;linking=false;$('link-notes').classList.remove('active');$('status').textContent='Notes linked. Tap Link to make another connection.';renderBoard()}};let start=null;handle.onpointerdown=e=>{if(linking)return;start={x:e.clientX,y:e.clientY,left:card.x,top:card.y};handle.setPointerCapture(e.pointerId)};handle.onpointermove=e=>{if(!start)return;card.x=Math.max(0,Math.min(board.clientWidth-160,start.left+e.clientX-start.x));card.y=Math.max(0,Math.min(board.clientHeight-118,start.top+e.clientY-start.y));el.style.left=card.x+'px';el.style.top=card.y+'px';drawLinks(s)};handle.onpointerup=()=>{if(start){const latest=state(),saved=latest.cards.find(c=>c.id===card.id);if(saved){saved.x=card.x;saved.y=card.y}setState(latest);start=null}};el.append(handle);
if(card.quote?.text){
 const quote=document.createElement('button');quote.className='note-quote';
 quote.textContent='↗ '+(card.quote.paperTitle?card.quote.paperTitle+(card.quote.page?' · p. '+card.quote.page:'')+': ':'')+card.quote.text;quote.title='Show this passage in the paper';
 quote.onclick=()=>showPassage(card.quote);el.append(quote);
}
el.append(area);board.append(el)}drawLinks(s);resizeCanvas($('board-ink'),board,s.boardInk)}
function renderAll(){renderDocs();renderPaper();renderBoard()}
$('add-folder').onclick=()=>{const name=prompt('Folder name')?.trim().slice(0,35);if(name&&!folders.includes(name)){folders.push(name);save('rb_folders_v1',folders);renderDocs()}};
document.addEventListener('selectionchange',()=>{
 const selection=window.getSelection(),paper=$('paper-text');
 if(!selection||selection.isCollapsed||!paper.contains(selection.anchorNode)||!paper.contains(selection.focusNode))return;
 const range=selection.getRangeAt(0);if(!range.toString().trim())return;const prefix=range.cloneRange();
 prefix.selectNodeContents(paper);prefix.setEnd(range.startContainer,range.startOffset);
 passageSelection={start:prefix.toString().length,text:range.toString()};
});
function showPassage(quote){
 const paper=$('paper-text');
 if(paper.textContent.slice(quote.start,quote.start+quote.text.length)!==quote.text){
  $('status').textContent='The source text has changed. The saved quote is preserved.';return;
 }
 const range=document.createRange();
 range.setStart(paper.firstChild,quote.start);range.setEnd(paper.firstChild,quote.start+quote.text.length);
 const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);
 const viewport=$('document-scroll'),rect=range.getBoundingClientRect();
 viewport.scrollTop+=rect.top-viewport.getBoundingClientRect().top-45;
}
$('add-note').onpointerdown=e=>e.preventDefault();
$('add-note').onclick=()=>{
 const s=state(),columns=Math.max(1,Math.floor($('board').clientWidth/180));
 const index=s.cards.length;
 s.cards.push({id:String(Date.now())+Math.random(),x:12+(index%columns)*180,
  y:18+Math.floor(index/columns)*215,text:'',quote:passageSelection?{...passageSelection}:null});
 passageSelection=null;window.getSelection()?.removeAllRanges();setState(s);renderBoard();
 const area=$('board').querySelector('.note:last-child textarea');area?.focus();
};

$('link-notes').onclick=()=>{linking=!linking;linkFirst=null;$('link-notes').classList.toggle('active',linking);$('status').textContent=linking?'Tap two note handles to link them.':'Notes and ink are saved in this browser.'};
__COMPARISON_SETUP__
__PDF_SETUP__
__INK_TOOLS__
rebindInk();window.addEventListener('resize',()=>{renderPaper();renderBoard()});renderAll();
</script></body></html>'''


def reading_workspace(paper, saved_papers, *, notes_only=False, fixed_document=False, comparison_papers=None, workspace_id=None, legacy_notes_id=None):
    records=[paper] if fixed_document else [paper,*[item for item in saved_papers.values() if item['id']!=paper['id']]]
    if comparison_papers is not None:
        records=comparison_papers[:3]
    from services.pdf_attachments import apply,viewer_data
    records=[apply(record) for record in records]
    payload=[dict(id=item['id'],title=item['title'],abstract=item.get('abstract') or '',
        pdf=viewer_data(item),scope=item.get('content_scope'),kind=item.get('paper_type'),date=item.get('publication_date'),url=safe_url(item.get('oa_url')) or safe_url(item.get('paper_url')))
        for item in records]
    data=json.dumps(payload,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    theme = "notes-only" if notes_only else "fixed-document" if fixed_document else ""
    paths={
        'pen':'M12 3l5 5M4 20l4-1L20 7a2 2 0 0 0-4-4L4 15z',
        'eraser':'M4 14l7-9a2 2 0 0 1 3 0l6 5a2 2 0 0 1 0 3l-7 8H8zM10 9l7 6M13 21h8',
        'undo':'M9 4L4 9l5 5M4 9h10a6 6 0 0 1 0 12',
        'redo':'M15 4l5 5-5 5M20 9H10a6 6 0 0 0 0 12',
        'clear':'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 10v7M14 10v7',
        'add':'M12 4v16M4 12h16',
        'link':'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2',
        'export':'M12 3v12M7 10l5 5 5-5M4 16v5h16v-5'}
    def icon(identity,label,shape):
        return f'<button class="icon" id="{identity}" title="{label}" aria-label="{label}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{paths[shape]}"/></svg></button>'
    def tools(prefix):
        return ''.join(icon(prefix+'-'+kind,label,kind) for kind,label in [
            ('pen','Pen'),('eraser','Eraser'),('undo','Undo ink'),('redo','Redo ink'),('clear','Clear ink')])
    doc_tools=tools('doc')
    board_tools=(icon('add-note','Add note','add')+icon('link-notes','Connect two note cards','link')+
                 tools('board')+icon('export-notes','Export notes as PDF','export'))
    html=(HTML.replace('__PAPERS__',data).replace('__THEME__',theme)
          .replace('__DOC_TOOLS__',doc_tools).replace('__BOARD_TOOLS__',board_tools)
          .replace('__COMPARISON__','true' if comparison_papers is not None else 'false')
          .replace('__WORKSPACE_ID__',json.dumps(legacy_notes_id or ('comparison:'+workspace_id if workspace_id else None)).replace('<','\\u003c'))
          .replace('__COMPARISON_SETUP__',Path(__file__).with_name('comparison_workspace.js').read_text())
          .replace('__PDF_SETUP__',Path(__file__).with_name('pdf_workspace.js').read_text())
          .replace('__INK_TOOLS__',Path(__file__).with_name('reading_workspace_tools.js').read_text()))
    st.iframe(html,
              height=360 if notes_only else 730 if comparison_papers is not None else 610)
