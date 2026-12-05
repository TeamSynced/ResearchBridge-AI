// PDF pages keep their original appearance; transparent text remains selectable.
const pdfViews=new Map();
const pdfStyle=document.createElement('style');pdfStyle.textContent=`
.pdf-page{position:relative;background:white;margin:0 0 10px;overflow:hidden;border:1px solid #ded7c9;isolation:isolate}
.pdf-page img{display:block;width:100%;height:100%;position:absolute;inset:0;pointer-events:none}
.pdf-text{position:absolute;left:0;top:0;transform-origin:0 0;color:transparent;line-height:1;user-select:text}
.pdf-text span{position:absolute;white-space:pre;transform-origin:0 0;font-family:Arial,sans-serif;color:transparent;cursor:text}
.pdf-text span::selection{color:transparent;background:#cdab5670}
.pdf-page-number{font-size:10px;color:#78695c;text-align:right;margin:6px 0}
.pdf-reading{white-space:normal!important}.pdf-reading .pdf-page{line-height:1}
.pdf-mode{font-size:10px!important;padding:3px 6px!important;border-radius:6px!important;max-height:25px}
.pdf-note-mark{background:#ecd67a70}.pdf-reading-empty{font:12px/1.5 system-ui;color:#78695c}
`;document.head.append(pdfStyle);
function rangeAt(root,start,length){
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let node,offset=0,begin=null,end=null;
 while(node=walker.nextNode()){
  const next=offset+node.textContent.length;
  if(begin===null&&start>=offset&&start<=next)begin=[node,start-offset];
  if(start+length>=offset&&start+length<=next){end=[node,start+length-offset];break}offset=next;
 }
 if(!begin||!end)return null;const range=document.createRange();range.setStart(...begin);range.setEnd(...end);return range;
}
function sizePdfText(view){
 view.text.querySelectorAll('.pdf-page').forEach(page=>{
  const layer=page.querySelector('.pdf-text');layer.style.transform='scale('+page.clientWidth/Number(page.dataset.width)+')';
  layer.querySelectorAll('span').forEach(span=>{const measured=span.offsetWidth;const width=Number(span.dataset.width);if(measured>0&&width>0)span.style.transform='scaleX('+(width/measured)+')'});
 });
}
function renderPdf(view){
 const paper=view.paper,root=view.text;root.replaceChildren();root.classList.add('pdf-reading');
 paper.pdf.pages.forEach((data,index)=>{
  const number=document.createElement('div');number.className='pdf-page-number';number.textContent='Page '+(index+1)+' / '+paper.pdf.pages.length;root.append(number);
  const page=document.createElement('div');page.className='pdf-page';page.dataset.width=data.width;page.style.aspectRatio=data.width+'/'+data.height;
  const image=document.createElement('img');image.src='data:image/jpeg;base64,'+data.image;image.alt='PDF page '+(index+1);image.loading='lazy';page.append(image);
  const layer=document.createElement('div');layer.className='pdf-text';layer.dataset.page=String(index+1);layer.dataset.paperId=paper.id;layer.dataset.pdfHash=paper.pdf.digest;layer.style.width=data.width+'px';layer.style.height=data.height+'px';
  for(const line of data.lines){const span=document.createElement('span');span.textContent=line.text;span.style.cssText='left:'+line.bbox[0]+'px;top:'+line.bbox[1]+'px;font-size:'+line.size+'px;height:'+(line.bbox[3]-line.bbox[1])+'px';span.dataset.width=line.bbox[2]-line.bbox[0];layer.append(span);layer.append(document.createTextNode('\n'))}
  page.append(layer);root.append(page);
 });
 if(!paper.pdf.has_text){const info=document.createElement('div');info.className='pdf-reading-empty';info.textContent='Image-only PDF: drawing is available; this file has no selectable text.';root.prepend(info)}
 requestAnimationFrame(()=>sizePdfText(view));
}
function applyPdfView(view){
 const mode=load('rb_pdf_mode_'+view.paper.id+'_'+view.paper.pdf.digest,'pdf');
 if(mode==='pdf')renderPdf(view);else{view.text.classList.remove('pdf-reading');view.text.textContent=view.paper.abstract||'No reading text is available.'}
 view.mode=mode;view.pdfButton.classList.toggle('active',mode==='pdf');view.textButton.classList.toggle('active',mode==='text');
 const config=inkPanelConfigs.find(([prefix])=>prefix===view.prefix);
 config[1]=mode==='pdf'?'pdfInk:'+view.paper.id+':'+view.paper.pdf.digest:view.textKind;
 requestAnimationFrame(()=>{resizeCanvas($(config[2]),view.surface,state()[config[1]]||[]);updateInkButtons()});
}
for(const [index,paper] of papers.entries()){
 if(!paper.pdf)continue;
 if(!comparison&&paper.id!==current)continue;
 const prefix=comparison?'compare-'+index:'doc';
 const text=$(comparison?prefix+'-text':'paper-text'),surface=$(comparison?prefix+'-surface':'document-surface');
 const head=surface.closest('section').querySelector('.head');
 const pdfButton=document.createElement('button'),textButton=document.createElement('button');pdfButton.className=textButton.className='pdf-mode';pdfButton.textContent='PDF';textButton.textContent='Text';pdfButton.title='Open attached PDF';textButton.title='Read extracted text';
 head.append(pdfButton,textButton);
 const view={paper,prefix,text,surface,pdfButton,textButton,textKind:comparison?'paperInk:'+paper.id:'docInk'};pdfViews.set(paper.id,view);
 for(const [mode,button] of [['pdf',pdfButton],['text',textButton]])button.onclick=()=>{save('rb_pdf_mode_'+paper.id+'_'+paper.pdf.digest,mode);applyPdfView(view);rebindInk();};
 // Setup runs before ink listeners; choose the correct persisted ink layer now.
 const config=inkPanelConfigs.find(([name])=>name===prefix);if(load('rb_pdf_mode_'+paper.id+'_'+paper.pdf.digest,'pdf')==='pdf')config[1]='pdfInk:'+paper.id+':'+paper.pdf.digest;
}
const renderBeforePdf=renderPaper;
renderPaper=()=>{renderBeforePdf();pdfViews.forEach(view=>applyPdfView(view))};
document.addEventListener('selectionchange',()=>{
 const selection=window.getSelection();if(!selection||selection.isCollapsed)return;
 const range=selection.getRangeAt(0);if(!range.toString().trim())return;
 const closest=node=>(node.nodeType===1?node:node.parentElement)?.closest('.pdf-text');
 const a=closest(range.startContainer),b=closest(range.endContainer);
 if(!a||!b)return;
 if(a.dataset.paperId!==b.dataset.paperId){passageSelection=null;return}
 const prefix=range.cloneRange();prefix.selectNodeContents(a);prefix.setEnd(range.startContainer,range.startOffset);
 const end=range.cloneRange();end.selectNodeContents(b);end.setEnd(range.endContainer,range.endOffset);
 const start=prefix.toString().length,endOffset=end.toString().length;
 const view=pdfViews.get(a.dataset.paperId),first=Number(a.dataset.page),last=Number(b.dataset.page);
 const layers=[...view.text.querySelectorAll('.pdf-text')].slice(first-1,last);
 const text=layers.map((layer,index)=>layer.textContent.slice(index===0?start:0,index===layers.length-1?endOffset:undefined)).join('\n');
 if(!text.trim())return;
 passageSelection={start,text,paperId:view.paper.id,paperTitle:view.paper.title,
                   page:first,endPage:last,endOffset,pdfHash:a.dataset.pdfHash};
});
const showBeforePdf=showPassage;
showPassage=quote=>{
 if(!quote.pdfHash){showBeforePdf(quote);return}
 const view=pdfViews.get(quote.paperId);
 if(!view){$('status').textContent='Select '+(quote.paperTitle||'the source paper')+' to open this passage.';return}
 if(view.paper.pdf.digest!==quote.pdfHash){$('status').textContent='This note refers to an earlier PDF attachment. Your quote is preserved.';return}
 if(view.mode!=='pdf'){save('rb_pdf_mode_'+view.paper.id+'_'+view.paper.pdf.digest,'pdf');applyPdfView(view);rebindInk()}
 const layer=view.text.querySelector('.pdf-text[data-page="'+quote.page+'"]');
 const endLayer=view.text.querySelector('.pdf-text[data-page="'+(quote.endPage||quote.page)+'"]');
 if(!layer||!endLayer){$('status').textContent='Your quote is preserved, but its page could not be matched.';return}
 const startRange=rangeAt(layer,quote.start,0),endRange=rangeAt(endLayer,quote.endOffset??(quote.start+quote.text.length),0);
 if(!startRange||!endRange)return;const range=document.createRange();range.setStart(startRange.startContainer,startRange.startOffset);range.setEnd(endRange.startContainer,endRange.startOffset);
 const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);
 const scroll=view.surface.parentElement;scroll.scrollTop+=layer.closest('.pdf-page').getBoundingClientRect().top-scroll.getBoundingClientRect().top-12;
};
