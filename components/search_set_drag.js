const key=Symbol.for('researchbridge.setDrag');
export default function(component) {
    if(window[key]) {window[key].component=component;window[key].annotate();return;}
    const bridge={component};window[key]=bridge;
    const find=(node,prefix)=> {
        const item=node?.closest('[class*="st-key-'+prefix+'"]');
        return Array.from(item?.classList||[]).find(c=>c.startsWith('st-key-'+prefix))?.slice(7);
    };
    bridge.annotate=()=>Object.keys(bridge.component.data.handles).forEach(handle=>{
        const node=document.querySelector('.st-key-'+handle);
        if(node) {node.draggable=true;node.title='Drag to another search set to copy';}
    });
    let handle=null;
    document.addEventListener('dragstart',e=>{
        const found=find(e.target,'setcard_');
        if(!Object.hasOwn(bridge.component.data.handles,found))return;
        handle=found;e.dataTransfer.effectAllowed='copy';e.dataTransfer.setData('text/plain',found);
    });
    document.addEventListener('dragover',e=>{
        if(handle && find(e.target,'setlane_')) {e.preventDefault();e.dataTransfer.dropEffect='copy';}
    });
    document.addEventListener('drop',e=>{
        const lane=find(e.target,'setlane_');
        if(!handle || !lane)return;
        e.preventDefault();const destination=Number(lane.slice('setlane_'.length));
        if(bridge.component.data.indices.includes(destination))
            bridge.component.setTriggerValue('copy',{handle,destination,nonce:Date.now()});
        handle=null;
    });
    document.addEventListener('dragend',()=>{handle=null;});
    new MutationObserver(bridge.annotate).observe(document.body,{childList:true,subtree:true});
    bridge.annotate();
}
