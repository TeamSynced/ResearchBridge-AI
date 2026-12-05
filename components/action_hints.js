const bridgeKey = Symbol.for('researchbridge.actionHints');

export default function () {
    if (window[bridgeKey]) return;
    window[bridgeKey] = true;
    const shortcuts = new Set([
        'Save map', 'My maps', 'Add topic', 'Filters', 'Save paper',
        'Saved paper', 'About', 'Less', 'Preview', 'Close settings',
        'Previous', 'Next', 'Rename', 'Map help', 'Reading guide',
    ]);
    let hideTimer;
    const hint = document.createElement('div');
    hint.id = 'researchbridge-action-hint';
    hint.setAttribute('role', 'status');
    hint.setAttribute('aria-live', 'polite');
    hint.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;'
        + 'padding:5px 9px;border-radius:6px;background:#30251f;color:#fff8e7;'
        + 'font:12px system-ui;max-width:240px;box-shadow:0 2px 8px #0003;display:none';
    document.body.append(hint);

    const bubbleObserver = new ResizeObserver(() => schedule());
    const observed = new WeakSet();
    function fitBubbleLabels() {
        document.querySelectorAll('.st-key-result_bubbles button').forEach(button => {
            if (!observed.has(button)) { observed.add(button); bubbleObserver.observe(button); }
            const text = button.querySelector('[data-testid="stMarkdownContainer"]');
            if (!text || !button.clientWidth) return;
            const lines = text.querySelectorAll('p');
            let size = Math.min(13, button.clientWidth / 9);
            const apply = () => lines.forEach(line => {
                line.style.setProperty('font-size', size + 'px', 'important');
                line.style.setProperty('line-height', '1.12', 'important');
            });
            apply();
            while (size > 9 && (text.scrollHeight > button.clientHeight * .69
                    || text.scrollWidth > button.clientWidth * .72)) {
                size = Math.max(9, size - .5);
                apply();
            }
        });
    }

    function annotate() {
        document.querySelectorAll('.st-key-journal_hero').forEach(hero=>{
            const heading=hero.querySelector('h1,h2');
            const subtitle=hero.querySelector('.journal-subtitle')?.textContent.trim();
            if(heading && subtitle && heading.title!==subtitle)heading.title=subtitle;
        });
        const toolHints={check:'Check your background knowledge',prereq:'Review ideas behind this paper',
            reflect:'Write your interpretation of the abstract',assistant:'Get help with the abstract',notes:'Connect questions and notes'};
        Object.entries(toolHints).forEach(([key,text])=>{
            const summary=document.querySelector('.st-key-tool_'+key+' summary');
            if(summary && summary.title!==text)summary.title=text;
        });
        document.querySelectorAll('.st-key-journal_page button,[data-testid="stPopoverBody"] button').forEach(button => {
            const label = button.querySelector('p')?.textContent.trim();
            if (!label) return;
            const inSidebar = !!button.closest('[data-testid="stSidebar"]');
            const compact = !inSidebar && shortcuts.has(label)
                && !!button.querySelector('[data-testid="stIconMaterial"]');
            button.classList.toggle('rb-icon-action', compact);
            if (compact) {
                if (button.getAttribute('aria-label') !== label) button.setAttribute('aria-label', label);
                if (button.title !== label) button.title = label;
            }
        });
    }

    document.addEventListener('click', event => {
        const button = event.target.closest('button');
        if (!button || button.disabled || button.getAttribute('aria-disabled') === 'true') return;
        const label = button.querySelector('p')?.textContent.trim() || button.getAttribute('aria-label');
        if (!label || !button.closest('.st-key-journal_page,[data-testid="stPopoverBody"],[data-testid="stSidebar"]')) return;
        clearTimeout(hideTimer);
        const rect = button.getBoundingClientRect();
        hint.textContent = label === '→' ? 'Show topic options' : label.length > 90 ? 'Read paper' : label;
        hint.style.display = 'block';
        hint.style.left = Math.max(8, Math.min(rect.left, window.innerWidth - hint.offsetWidth - 8)) + 'px';
        hint.style.top = Math.max(8, Math.min(rect.bottom + 6, window.innerHeight - hint.offsetHeight - 8)) + 'px';
        hideTimer = setTimeout(() => { hint.style.display = 'none'; }, 1000);
    }, true);
    let scheduled = false;
    function schedule() {
        if (scheduled) return;
        scheduled = true;
        requestAnimationFrame(() => { scheduled = false; annotate(); fitBubbleLabels(); });
    }
    new MutationObserver(schedule).observe(document.body, {childList:true, subtree:true});
    annotate();
    fitBubbleLabels();
}
