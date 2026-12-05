let inkPanelConfigs=[['doc','docInk','document-ink'],['board','boardInk','board-ink']];
if(comparison){
 const style=document.createElement('style');style.textContent=`
 body.fixed-document .layout{grid-template-columns:minmax(0,3fr) minmax(300px,1fr);height:710px;gap:10px}
 .comparison-papers{display:grid;grid-template-columns:repeat(var(--count),minmax(0,1fr));gap:8px;min-width:0;overflow:hidden}
 .comparison-papers .pane{min-width:0}.comparison-papers .head{gap:1px;padding:6px;flex-wrap:wrap}
 .comparison-papers .head strong{font-size:11px}.comparison-papers .document-surface{padding:15px 14px 40px}
 .comparison-papers .paper-title{font-size:14px;line-height:1.35}.comparison-papers .paper-text{font-size:13px;line-height:1.65}
 .board-pane .head strong{flex-basis:100%;margin-bottom:2px}
 @media(max-width:850px){body.fixed-document .layout{grid-template-columns:minmax(0,2fr) minmax(260px,1fr)}.comparison-papers{overflow-x:auto;grid-template-columns:repeat(var(--count),minmax(190px,1fr))}}
 `;document.head.append(style);
 const template=$('document-scroll').closest('section'),wrap=document.createElement('div');
 wrap.className='comparison-papers';wrap.style.setProperty('--count',papers.length);
 template.before(wrap);template.style.display='none';
 papers.forEach((paper,index)=>{
  const pane=template.cloneNode(true);pane.style.display='';const prefix='compare-'+index,kind='paperInk:'+paper.id;
  const idMap={'doc-pen':prefix+'-pen','doc-eraser':prefix+'-eraser','doc-undo':prefix+'-undo','doc-redo':prefix+'-redo','doc-clear':prefix+'-clear',
   'document-scroll':prefix+'-scroll','document-surface':prefix+'-surface','paper-title':prefix+'-title','paper-label':prefix+'-label','paper-text':prefix+'-text','source':prefix+'-source','document-ink':prefix+'-ink'};
  pane.querySelectorAll('[id]').forEach(node=>node.id=idMap[node.id]||prefix+'-'+node.id);
  pane.querySelector('strong').textContent='Paper '+(index+1);
  pane.querySelector('#'+prefix+'-title').textContent=paper.title;
  pane.querySelector('#'+prefix+'-label').textContent=paper.scope||'Retrieved abstract';
  const text=pane.querySelector('#'+prefix+'-text');text.textContent=paper.abstract||'Reading text is unavailable from public sources.';text.dataset.paperId=paper.id;
  const source=pane.querySelector('#'+prefix+'-source');source.href=paper.url||'#';source.hidden=!paper.url;
  wrap.append(pane);inkPanelConfigs.push([prefix,kind,prefix+'-ink']);
 });
 renderPaper=()=>{passageSelection=null;requestAnimationFrame(()=>papers.forEach((paper,index)=>{
  const prefix='compare-'+index;resizeCanvas($(prefix+'-ink'),$(prefix+'-surface'),state()['paperInk:'+paper.id]||[]);
 }))};
 document.addEventListener('selectionchange',()=>{
  const selection=window.getSelection();if(!selection||selection.isCollapsed)return;
  const anchor=selection.anchorNode?.parentElement?.closest('[data-paper-id]'),focus=selection.focusNode?.parentElement?.closest('[data-paper-id]');
  if(!anchor||anchor!==focus)return;
  const range=selection.getRangeAt(0);if(!range.toString().trim())return;const prefix=range.cloneRange();prefix.selectNodeContents(anchor);prefix.setEnd(range.startContainer,range.startOffset);
  const paper=papers.find(p=>p.id===anchor.dataset.paperId);
  passageSelection={start:prefix.toString().length,text:range.toString(),paperId:paper.id,paperTitle:paper.title};
 });
 showPassage=quote=>{
  const index=papers.findIndex(p=>p.id===(quote.paperId||papers[0]?.id));
  if(index<0){$('status').textContent='Select “'+(quote.paperTitle||'the source paper')+'” above to see this passage.';return}
  const text=$('compare-'+index+'-text');
  if(text.textContent.slice(quote.start,quote.start+quote.text.length)!==quote.text){$('status').textContent='The source text has changed. Your saved quote is preserved.';return}
  const range=document.createRange();range.setStart(text.firstChild,quote.start);range.setEnd(text.firstChild,quote.start+quote.text.length);
  const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);
  const viewport=$('compare-'+index+'-scroll');viewport.scrollTop+=range.getBoundingClientRect().top-viewport.getBoundingClientRect().top-40;
 };
}
