const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
function fixture(){
 let saved={cards:[],links:[],docInk:[],boardInk:[]};const elements={};
 const ctx={clearRect(){},beginPath(){},lineTo(){},moveTo(){},stroke(){},scale(){},fillRect(){},strokeRect(){},fillText(){},arc(){},fill(){},drawImage(){},measureText:t=>({width:t.length*6})};
 function element(id){return elements[id]??={clientWidth:400,clientHeight:400,width:400,height:400,disabled:false,classList:{toggle(){},remove(){}},setAttribute(){},addEventListener(name,fn){this[name]=fn},setPointerCapture(){},getContext:()=>ctx,getBoundingClientRect:()=>({left:0,top:0,width:400,height:400}),toDataURL:()=> 'data:image/jpeg;base64,/9j/2Q=='};}
 const sandbox={console,TextEncoder,Uint8Array,Math,JSON,atob,Blob,URL,setTimeout,
 inkPanelConfigs:[['doc','docInk','document-ink'],['board','boardInk','board-ink']],document:{createElement:()=>element('export-canvas')},$:element,
 state:()=>structuredClone(saved),setState:s=>{saved=structuredClone(s)},linking:false,linkFirst:null};
 vm.createContext(sandbox);vm.runInContext(fs.readFileSync('components/reading_workspace_tools.js','utf8'),sandbox);
 return {sandbox,element,saved:()=>saved};
}
test('panel ink history supports erase, undo, redo and clear independently',()=>{
 const {sandbox:s,element:e,saved}=fixture();vm.runInContext("ink($('document-ink'),'docInk');ink($('board-ink'),'boardInk')",s);
 e('doc-pen').onclick();const event={clientX:30,clientY:30,pointerId:1,preventDefault(){}};
 e('document-ink').pointerdown(event);e('document-ink').pointerup();assert.equal(saved().docInk.length,1);assert.equal(saved().boardInk.length,0);
 e('doc-eraser').onclick();e('document-ink').pointerdown(event);e('document-ink').pointerup();assert.equal(saved().docInk.length,0);
 e('doc-undo').onclick();assert.equal(saved().docInk.length,1);e('doc-redo').onclick();assert.equal(saved().docInk.length,0);
 e('doc-undo').onclick();e('doc-clear').onclick();assert.equal(saved().docInk.length,0);e('doc-undo').onclick();assert.equal(saved().docInk.length,1);
 e('doc-undo').onclick();e('doc-pen').onclick();e('document-ink').pointerdown(event);e('document-ink').pointerup();assert.equal(saved().docInkRedo.length,0);
});
test('PDF paginates the complete notes area with valid object offsets',()=>{
 const {sandbox:s}=fixture();const bytes=vm.runInContext("pdfBytes({width:800,height:3000})",s);const text=Buffer.from(bytes).toString('latin1');
 assert.ok(text.startsWith('%PDF-1.4'));assert.match(text,/\/Count 3/);assert.match(text,/\/Subtype \/Image/);assert.ok(text.endsWith('%%EOF'));
 const start=Number(text.match(/startxref\n(\d+)/)[1]);assert.equal(text.slice(start,start+4),'xref');
 const entries=text.slice(start).split('\n').slice(3,14);for(let i=0;i<entries.length;i++){const offset=Number(entries[i].slice(0,10));assert.ok(text.slice(offset).startsWith((i+1)+' 0 obj'))}
});
