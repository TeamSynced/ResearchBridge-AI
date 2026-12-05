// Ink histories belong to the current paper and remain separate on each panel.
const inkModes={};
function rebindInk(){inkPanelConfigs.forEach(([,kind,id])=>{if(!(kind in inkModes))inkModes[kind]=null;const canvas=$(id);if(!canvas.dataset.inkBound){canvas.dataset.inkBound='true';ink(canvas,()=>inkPanelConfigs.find(config=>config[2]===id)[1])}})}
function drawStrokes(canvas,strokes){
 const c=canvas.getContext('2d');c.clearRect(0,0,canvas.width,canvas.height);
 c.strokeStyle='#b05a43';c.lineWidth=2.3;c.lineCap='round';c.lineJoin='round';
 for(const points of strokes||[]){c.beginPath();points.forEach(([x,y],i)=>i?c.lineTo(x*canvas.width,y*canvas.height):c.moveTo(x*canvas.width,y*canvas.height));if(points.length===1){c.lineTo(points[0][0]*canvas.width+.1,points[0][1]*canvas.height+.1)}c.stroke()}
 updateInkButtons();
}
function updateInkButtons(){const s=state();for(const [prefix,kind] of inkPanelConfigs){
 $(''+prefix+'-undo').disabled=!(s[kind+'Undo']||[]).length;
 $(''+prefix+'-redo').disabled=!(s[kind+'Redo']||[]).length;
 $(''+prefix+'-clear').disabled=!(s[kind]||[]).length;
}}
function commitInk(kind,strokes){const s=state();s[kind+'Undo']=[...(s[kind+'Undo']||[]),s[kind]||[]].slice(-40);s[kind+'Redo']=[];s[kind]=strokes;setState(s);updateInkButtons()}
function ink(canvas,source){const getKind=typeof source==='function'?source:()=>source;let activeKind=null;let points=null,before=null,working=null;
 const point=e=>{const r=canvas.getBoundingClientRect();return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height]};
 function erase(at){const radius=12;working=working.filter(stroke=>!stroke.some((p,i)=>{
  const a=[p[0]*canvas.width,p[1]*canvas.height],b=i?[stroke[i-1][0]*canvas.width,stroke[i-1][1]*canvas.height]:a;
  const x=at[0]*canvas.width,y=at[1]*canvas.height,dx=a[0]-b[0],dy=a[1]-b[1];
  const t=Math.max(0,Math.min(1,((x-b[0])*dx+(y-b[1])*dy)/(dx*dx+dy*dy||1)));
  return Math.hypot(x-b[0]-t*dx,y-b[1]-t*dy)<=radius;
 }));}
 canvas.addEventListener('pointerdown',e=>{const kind=getKind();if(!inkModes[kind])return;activeKind=kind;e.preventDefault();canvas.setPointerCapture(e.pointerId);before=state()[kind]||[];working=before;points=[point(e)];if(inkModes[kind]==='eraser')erase(points[0]);drawStrokes(canvas,inkModes[kind]==='pen'?[...working,points]:working)});
 canvas.addEventListener('pointermove',e=>{const kind=activeKind;if(!points)return;points.push(point(e));if(inkModes[kind]==='eraser')erase(points.at(-1));drawStrokes(canvas,inkModes[kind]==='pen'?[...working,points]:working)});
 function finish(){const kind=activeKind;if(!points)return;const strokes=inkModes[kind]==='pen'?[...working,points]:working;if(JSON.stringify(strokes)!==JSON.stringify(before))commitInk(kind,strokes);points=null;drawStrokes(canvas,state()[kind])}
 canvas.addEventListener('pointerup',finish);canvas.addEventListener('pointercancel',finish);
}
for(const [prefix,,canvasId] of inkPanelConfigs){
 const currentKind=()=>inkPanelConfigs.find(config=>config[0]===prefix)[1];
 const canvas=$(canvasId);
 for(const mode of ['pen','eraser'])$(prefix+'-'+mode).onclick=()=>{const kind=currentKind();
  inkModes[kind]=inkModes[kind]===mode?null:mode;
  if(prefix==='board'&&inkModes[kind]){linking=false;linkFirst=null;$('link-notes').classList.remove('active')}
  canvas.classList.toggle('drawing',!!inkModes[kind]);
  for(const tool of ['pen','eraser']){const button=$(prefix+'-'+tool);button.classList.toggle('active',inkModes[kind]===tool);button.setAttribute('aria-pressed',String(inkModes[kind]===tool))}
 };
 for(const action of ['undo','redo'])$(prefix+'-'+action).onclick=()=>{const kind=currentKind();
  const s=state(),from=kind+(action==='undo'?'Undo':'Redo'),to=kind+(action==='undo'?'Redo':'Undo');
  if(!s[from]?.length)return;s[to]=[...(s[to]||[]),s[kind]||[]].slice(-40);s[kind]=s[from].pop();setState(s);drawStrokes(canvas,s[kind]);
 };
 $(prefix+'-clear').onclick=()=>{const kind=currentKind();if(!(state()[kind]||[]).length)return;commitInk(kind,[]);drawStrokes(canvas,[])};
}
$('link-notes').onclick=()=>{
 linking=!linking;linkFirst=null;inkModes.boardInk=null;$('board-ink').classList.remove('drawing');
 $('board-pen').classList.remove('active');$('board-eraser').classList.remove('active');
 $('link-notes').classList.toggle('active',linking);$('link-notes').setAttribute('aria-pressed',String(linking));
 $('status').textContent=linking?'Choose the headers of two note cards to connect them.':'Notes and ink are saved in this browser.';
};
function wrapLines(context,text,width){const lines=[];for(const paragraph of String(text).split('\n')){let line='';for(const word of paragraph.split(/\s+/)){const next=line?line+' '+word:word;if(context.measureText(next).width>width&&line){lines.push(line);line=word}else line=next}lines.push(line)}return lines}
function notesImage(){
 const s=state(),board=$('board'),width=Math.max(board.clientWidth,300);
 const probe=document.createElement('canvas').getContext('2d');probe.font='12px sans-serif';
 const cards=s.cards.map(card=>{const body=wrapLines(probe,card.text||'',140);probe.font='11px sans-serif';const quote=card.quote?.text?wrapLines(probe,(card.quote.paperTitle?card.quote.paperTitle+(card.quote.page?' · p. '+card.quote.page:'')+': ':'')+card.quote.text,140):[];probe.font='12px sans-serif';return {...card,body,quoteLines:quote,height:Math.max(118,38+body.length*17+quote.length*15)}});
 const height=Math.max(board.clientHeight,...cards.map(c=>c.y+c.height+20));
 const canvas=document.createElement('canvas');canvas.width=width*2;canvas.height=height*2;const c=canvas.getContext('2d');c.scale(2,2);c.fillStyle='#fff8eb';c.fillRect(0,0,width,height);
 c.fillStyle='#cbbda6';for(let x=9;x<width;x+=18)for(let y=9;y<height;y+=18){c.beginPath();c.arc(x,y,.6,0,Math.PI*2);c.fill()}
 c.strokeStyle='#835a24';c.lineWidth=2;for(const [a,b] of s.links){const A=cards.find(v=>v.id===a),B=cards.find(v=>v.id===b);if(A&&B){c.beginPath();c.moveTo(A.x+80,A.y+58);c.lineTo(B.x+80,B.y+58);c.stroke()}}
 for(const card of cards){c.fillStyle='#fbe3a0';c.strokeStyle='#795837';c.fillRect(card.x,card.y,160,card.height);c.strokeRect(card.x,card.y,160,card.height);c.fillStyle='#30251f';c.font='bold 11px sans-serif';c.fillText('Note',card.x+10,card.y+18);let y=card.y+38;c.font='11px sans-serif';for(const line of card.quoteLines){c.fillText(line,card.x+10,y);y+=15}c.font='12px sans-serif';for(const line of card.body){c.fillText(line,card.x+10,y);y+=17}}
 c.strokeStyle='#b05a43';c.lineWidth=2.3;c.lineCap='round';for(const points of s.boardInk||[]){c.beginPath();points.forEach(([x,y],i)=>i?c.lineTo(x*board.clientWidth,y*board.clientHeight):c.moveTo(x*board.clientWidth,y*board.clientHeight));c.stroke()}
 return canvas;
}
// A self-contained image PDF preserves note cards, connections and handwriting.
function pdfBytes(canvas){
 const encoder=new TextEncoder(),chunks=[],offsets=[0];let length=0;
 const put=value=>{const bytes=typeof value==='string'?encoder.encode(value):value;chunks.push(bytes);length+=bytes.length};
 const object=(id,body)=>{offsets[id]=length;put(id+' 0 obj\n');put(body);put('\nendobj\n')};
 const pageWidth=595.28,pageHeight=841.89,margin=24,drawWidth=pageWidth-margin*2;
 const sliceHeight=Math.floor((pageHeight-margin*2)/drawWidth*canvas.width);
 const count=Math.ceil(canvas.height/sliceHeight);
 put('%PDF-1.4\n');object(1,'<< /Type /Catalog /Pages 2 0 R >>');object(2,'<< /Type /Pages /Count '+count+' /Kids ['+Array.from({length:count},(_,i)=>(3+i*3)+' 0 R').join(' ')+'] >>');
 for(let i=0;i<count;i++){
  const slice=document.createElement('canvas');slice.width=canvas.width;slice.height=Math.min(sliceHeight,canvas.height-i*sliceHeight);slice.getContext('2d').drawImage(canvas,0,i*sliceHeight,slice.width,slice.height,0,0,slice.width,slice.height);
  const binary=atob(slice.toDataURL('image/jpeg',.94).split(',')[1]);const jpeg=Uint8Array.from(binary,ch=>ch.charCodeAt(0));const id=3+i*3,drawHeight=slice.height/slice.width*drawWidth;
  object(id,'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 '+pageWidth+' '+pageHeight+'] /Resources << /XObject << /Image '+(id+1)+' 0 R >> >> /Contents '+(id+2)+' 0 R >>');
  offsets[id+1]=length;put((id+1)+' 0 obj\n<< /Type /XObject /Subtype /Image /Width '+slice.width+' /Height '+slice.height+' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length '+jpeg.length+' >>\nstream\n');put(jpeg);put('\nendstream\nendobj\n');
  const stream='q '+drawWidth+' 0 0 '+drawHeight+' '+margin+' '+(pageHeight-margin-drawHeight)+' cm /Image Do Q\n';object(id+2,'<< /Length '+encoder.encode(stream).length+' >>\nstream\n'+stream+'endstream');
 }
 const start=length;put('xref\n0 '+offsets.length+'\n0000000000 65535 f \n');for(const offset of offsets.slice(1))put(String(offset).padStart(10,'0')+' 00000 n \n');put('trailer\n<< /Size '+offsets.length+' /Root 1 0 R >>\nstartxref\n'+start+'\n%%EOF');
 const output=new Uint8Array(length);let cursor=0;for(const chunk of chunks){output.set(chunk,cursor);cursor+=chunk.length}return output;
}
$('export-notes').onclick=()=>{try{const bytes=pdfBytes(notesImage());const url=URL.createObjectURL(new Blob([bytes],{type:'application/pdf'}));const anchor=document.createElement('a');anchor.href=url;anchor.download='researchbridge-notes.pdf';anchor.click();setTimeout(()=>URL.revokeObjectURL(url),2000);$('status').textContent='Notes, connections and ink exported as PDF.'}catch{$('status').textContent='PDF export failed. Your notes are still saved; please try again.'}};
