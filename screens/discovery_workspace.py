"""Explore source-backed material with a bubble lens and a linked reading list."""
import re
from hashlib import sha256
from html import escape
import streamlit as st
from components.bubble_board import bubble_board
from services.papers import safe_url, is_retracted_or_notice
from services.ranking import shortlist, relevance_details
from services.research_map import map_data
from services.background_articles import article_full_text
from services.vault_session import persist_vault
from services.library import catalog, open_library


LENSES={
    'Topics':'Topic volume', 'Authors':'Authors', 'Institutions':'Institutions',
    'Countries':'Countries', 'Journals & sources':'Publication venues',
    'Years':'Publication years', 'Topics by citations':'Citation attention',
}
TYPES=['All','Papers & reports','Reviews','Background articles','Web articles','Official guidance','University articles','Source links','My reading list']


def source_links(papers):
    links=[]
    for paper in papers:
        if paper.get('is_retracted') is True:
            continue
        for kind,url in [('Original source',paper.get('paper_url')),('Free text',paper.get('oa_url'))]:
            url=safe_url(url)
            if not url or any(item['paper_url']==url for item in links):
                continue
            links.append({**paper,'id':paper['id']+'::'+kind,'title':kind+': '+paper['title'],
                'paper_type':'Source link','paper_url':url,'oa_url':url,'parent_id':paper['id'],
                'abstract':paper.get('abstract')})
    return links


def reading_ids():
    active=st.session_state.get('active_combo_id')
    combos=st.session_state.get('saved_combos',[])
    if isinstance(active,int) and 0<=active<len(combos):
        return combos[active].setdefault('reading_ids',[])
    return st.session_state.setdefault('loose_reading_ids',[])


def add_to_reading(item):
    ids=reading_ids()
    if item['id'] not in ids:
        ids.append(item['id'])
    st.session_state.setdefault('saved_papers',{}).setdefault(item['id'], item)
    persist_vault(added_item_id=item['id'])


def remove_from_reading(item):
    st.session_state.saved_papers.setdefault(item['id'], catalog().get(item['id'], item))
    ids=reading_ids()
    if item['id'] in ids:
        ids.remove(item['id'])
    persist_vault()


def save_actions(container, item, key):
    paper_id = item['id']
    saved = paper_id in catalog()
    active=st.session_state.get('active_combo_id')
    combos=st.session_state.get('saved_combos',[])
    in_map=isinstance(active,int) and 0<=active<len(combos)
    included=paper_id in reading_ids() if in_map else False
    if not saved:
        container.button('Save paper', key=key, on_click=add_to_reading,
                         args=(item,), type='tertiary',icon=':material/bookmark_add:',
                         help='Save this reading in Folders',width='content')
        return
    if in_map and not included:
        container.button('Add to map',key=key+'_membership',on_click=add_to_reading,
                         args=(item,),icon=':material/playlist_add:',type='tertiary',
                         help='Add this saved paper to '+combos[active]['name'])
    with container.popover('Saved paper',icon=':material/bookmark_added:',help='Organize this saved reading',width='content'):
        st.button('Organize paper', key=key+'_organize', on_click=open_library,
                  args=('all', paper_id))
        active = st.session_state.get('active_combo_id')
        if in_map and included:
            name = st.session_state.saved_combos[active]['name']
            included = paper_id in reading_ids()
            st.button(('Remove from ' if included else 'Include in ') + name,
                      key=key+'_membership', on_click=remove_from_reading if included else add_to_reading,
                      args=(item,))


def choose_reader(item, origin='Papers'):
    st.session_state.setdefault('reading_catalog',{})[item['id']]=item
    st.session_state.reader_id=item['id']
    st.session_state.reader_origin=origin
    st.session_state.ui_step='Read paper'
    st.session_state.nav_panel_open=False


def open_reader(item):
    choose_reader(item)
    st.rerun()


def close_preview():
    st.session_state.pop('preview_item',None)


def read_preview(item):
    close_preview()
    choose_reader(item)


@st.dialog('Quick preview',width='large',on_dismiss=close_preview)
def quick_preview(item):
    item=latest_reading(item)
    st.subheader(item['title'])
    st.caption(' · '.join(filter(None,[item.get('paper_type'),item.get('source_name'),item.get('publication_date')])))
    if item.get('paper_type')=='Background article' and item.get('source_name')=='Wikipedia' and st.button('Load article text',key='preview_full_text'):
        try:
            with st.spinner(''):
                text=full_article(item['title'])
            if text:
                st.session_state.setdefault('reading_full_text',{})[content_key(item)]=text
        except Exception:
            st.caption('Article text is unavailable. The retrieved introduction is shown.')
    content=reading_text(item)
    expanded={**item,'abstract':content}
    with st.container(height=350,border=True):
        st.write(content or 'No preview text came with this source. Open its original page to inspect it.')
    if item.get('paper_type')=='Background article':
        st.caption('Text: Wikipedia contributors · CC BY-SA 4.0. Open the original page for authors and history.')
    else:
        st.caption(item.get('content_scope') or 'This preview shows the retrieved abstract, not the complete paper.')
    url=safe_url(item.get('paper_url'))
    left,right=st.columns(2)
    if url:
        left.link_button('Original source',url,width='stretch')
    if right.button('Read paper',icon=':material/menu_book:',key='preview_read',type='primary',width='stretch',
                    on_click=read_preview,args=(expanded,)):
        # The dialog reruns on its own. Render the destination in a full app run.
        st.rerun()


@st.cache_data(ttl=1800,show_spinner=False,max_entries=40)
def full_article(title):
    return article_full_text(title)


def latest_reading(item):
    records=[*st.session_state.get('saved_papers',{}).values(),
             *st.session_state.get('papers',[]),*st.session_state.get('background_articles',[])]
    latest=next((record for record in reversed(records) if record['id']==item['id']),None)
    if latest:
        return latest
    if item.get('parent_id'):
        parent=next((record for record in reversed(records) if record['id']==item['parent_id']),None)
        if parent:
            return {**item,'abstract':parent.get('abstract')}
    return item


def content_key(item):
    return sha256(repr((item['id'],item.get('title'),item.get('paper_url'),
                        item.get('abstract'),item.get('content_scope'))).encode()).hexdigest()


def reading_text(item):
    return st.session_state.get('reading_full_text',{}).get(content_key(item),item.get('abstract')) or ''


def short_explanation(item):
    abstract=reading_text(latest_reading(item))
    if not abstract:
        return 'No summary text was supplied by the source. Use Preview or open the original page.'
    sentences=re.split(r'(?<=[.!?])\s+',abstract.strip())
    return ' '.join(sentences[:2])[:520]


def item_card(item,index,query,on_explain=None):
    item=latest_reading(item)
    source=item.get('provenance',{}).get('source','Source')
    with st.container(border=True,key=f'reading_card_{index}'):
        meta=list(filter(None,[item.get('paper_type') or 'Research record',source,item.get('publication_date')]))
        if item.get('paper_type') not in ('Background article','Source link'):
            if isinstance(item.get('cited_by_count'),int):
                meta.append(f"{item['cited_by_count']} citations reported")
            if item.get('oa_url'):
                meta.append('free text link')
        st.caption(' · '.join(meta))
        st.markdown('**'+item['title']+'**')
        if item.get('paper_type')=='Background article':
            st.caption('A starting explanation from Wikipedia, not research evidence.')
        elif item.get('paper_type')=='Source link':
            st.caption('Opens an original page linked to a research record.')
        else:
            _,hits=relevance_details(item,query)
            st.caption(('Matches your words: '+', '.join(hits[:5])) if hits else
                'A broader result. Check the abstract to decide if it fits.')
        actions=st.container(horizontal=True,gap='xxsmall',key=f'reading_actions_{index}')
        save_actions(actions, item, f'reading_add_{index}')
        with actions:
            from components.pdf_attachment import control
            control(item,'discovery_'+str(index))
        expanded=item['id']==st.session_state.get('expanded_reading_id')
        if actions.button('Less' if expanded else 'About',key=f'reading_about_{index}',width='content',
                          type='tertiary',icon=':material/expand_less:' if expanded else ':material/expand_more:',
                          help='Hide summary' if expanded else 'Show a short summary'):
            current=st.session_state.get('expanded_reading_id')
            st.session_state.expanded_reading_id=None if current==item['id'] else item['id']
            st.rerun()
        if actions.button('Preview',key=f'reading_preview_{index}',width='content',type='tertiary',
                          icon=':material/visibility:',help='Preview this reading'):
            st.session_state.preview_item=dict(item)
        if item['id']==st.session_state.get('expanded_reading_id'):
            st.write(short_explanation(item))
            st.caption(item.get('content_scope') or 'From the retrieved abstract or article introduction.')
            if on_explain and item.get('abstract') and item.get('paper_type') not in ('Background article','Source link'):
                if st.button('Explain simply',key=f'reading_explain_{index}'):
                    with st.spinner('Checking the source text…'):
                        result=on_explain(item)
                    if result:
                        st.session_state.setdefault('reading_explanations',{})[item['id']]=result
                        st.session_state.setdefault('reading_explanation_sources',{})[item['id']]=content_key(item)
                result=st.session_state.get('reading_explanations',{}).get(item['id'])
                if result and st.session_state.get('reading_explanation_sources',{}).get(item['id'])==content_key(item):
                    st.write(result['simple'])
                    st.caption('From abstract: '+result['excerpt'])


def items_for_type(ranked,articles,kind):
    if isinstance(kind,(list,tuple)):
        if not kind or 'All' in kind:
            return items_for_type(ranked,articles,'All')
        selected={item['id'] for category in kind for item in items_for_type(ranked,articles,category)}
        candidates=[*items_for_type(ranked,articles,'All'),*source_links(ranked),
                    *items_for_type(ranked,articles,'My reading list')]
        return list({item['id']:item for item in candidates if item['id'] in selected}.values())
    if kind=='Papers & reports':
        return [paper for paper in ranked if paper.get('paper_type')!='review']
    if kind=='Reviews':
        return [paper for paper in ranked if paper.get('paper_type')=='review']
    categories={'Background articles':('Background article',),
                'Web articles':('Web article','Official guidance','University article'),
                'Official guidance':('Official guidance',),'University articles':('University article',)}
    if kind in categories:
        return [item for item in articles if item.get('paper_type') in categories[kind]]
    if kind=='Source links':
        return source_links(ranked)
    if kind=='My reading list':
        saved={**st.session_state.get('saved_papers',{}),
               **{item['id']:item for item in [*ranked,*articles,*source_links(ranked)]}}
        return [saved[identity] for identity in dict.fromkeys(reading_ids()) if identity in saved
                and not is_retracted_or_notice(saved[identity])]
    return [*ranked[:2],*articles[:2],*ranked[2:],*articles[2:]]


def reset_result_page():
    st.session_state.reading_page=0


def clear_result_filter():
    st.session_state.pop('map_selected',None)
    reset_result_page()


def render_discovery_workspace(papers,articles,query,weights,on_explain=None,on_read_map=None):
    st.header('Research workspace')
    question=st.session_state.get('research_question','').strip() or query
    with st.container(key='results_research_question'):
        st.write(question)
    tags=list(dict.fromkeys(st.session_state.get('selected_directions',[])))
    if tags:
        st.markdown('<div class="research-topic-tags">'+''.join(
            '<span>'+escape(tag)+'</span>' for tag in tags)+'</div>',unsafe_allow_html=True)
    active=st.session_state.get('active_combo_id')
    combos=st.session_state.get('saved_combos',[])
    if isinstance(active,int) and 0<=active<len(combos):
        with st.container(horizontal=True,vertical_alignment='center',gap='small',key='results_saved_actions'):
            if on_read_map:
                count=len(set(reading_ids()))
                st.button(f'Read saved papers ({count})',key='read_map_papers',icon=':material/menu_book:',
                          disabled=not count,on_click=on_read_map)
    with st.container(key='result_filters',gap='xxsmall'):
        types_col,group_col,order_col=st.columns([5,3,3],gap='small')
    previous=st.session_state.get('reading_type')
    if isinstance(previous,str):
        st.session_state.reading_type=[] if previous=='All' else [previous]
    with types_col:
        kind=st.multiselect('Type',TYPES[1:],key='reading_type',placeholder='All types',on_change=reset_result_page)
    with group_col:
        old_lens=st.session_state.get('bubble_lens')
        if old_lens in ('Venues','Citations','Reviews'):
            st.session_state.bubble_lens={'Venues':'Journals & sources','Citations':'Topics by citations','Reviews':'Topics'}[old_lens]
        scope=items_for_type([row for row in papers if not is_retracted_or_notice(row)],
                            [row for row in articles if not is_retracted_or_notice(row)],kind)
        names={name:name+(' · unavailable' if not any(group['value']>0 for group in map_data(scope,lens)['groups'].values()) else '')
               for name,lens in LENSES.items()}
        label=st.selectbox('Group by',list(LENSES),key='bubble_lens',format_func=names.__getitem__)
        view=LENSES[label]
        st.session_state.map_view=view
    with order_col:
        order=st.selectbox('Order',['Start here','Best match','Newest','Free text'],key='result_order',on_change=reset_result_page)
    left,right=st.columns([5,7],gap='small')
    valid=[paper for paper in papers if not is_retracted_or_notice(paper)]
    articles=[item for item in articles if not is_retracted_or_notice(item)]
    goal={'Start here':'Help me start','Best match':'Best matches',
          'Newest':'Recent research','Free text':'Free to read'}[order]
    ranked=shortlist(valid,query,weights,goal)
    items=items_for_type(ranked,articles,kind)
    if order=='Best match' and st.session_state.get('concept_edges'):
        from services.question_review import rank_connected_records
        items=rank_connected_records(items,st.session_state.concept_edges,query)
    if order!='Start here':
        items=shortlist(items,query,weights,goal)
    with left:
        # Source links share their parent's metadata and count as one reading.
        metadata=[{**item,'id':item.get('parent_id',item['id'])} for item in items]
        data=map_data(metadata,view)
        positive={key:item for key,item in data['groups'].items() if item['value']>0}
        by_id={paper['id']:paper for paper in data['records']}
        recurring=[(key,item) for key,item in positive.items() if item['value']>=2]
        candidates=recurring if view=='Topic volume' and recurring else list(positive.items())
        shown={key:{**item,'unit':'citations' if view=='Citation attention' else 'readings','relevance':sum(relevance_details(by_id[paper_id],query)[0]
            for paper_id in item['paper_ids'] if paper_id in by_id)/max(len(item['paper_ids']),1)}
            for key,item in candidates[:10]}
        signature=(query,view,tuple(sorted(kind)),tuple(sorted({item['id'] for item in metadata})))
        if st.session_state.get('map_signature')!=signature:
            st.session_state.pop('map_selected',None)
            st.session_state.map_signature=signature
            reset_result_page()
        if st.session_state.get('map_selected') not in positive:
            st.session_state.pop('map_selected',None)
        if shown:
            selected=bubble_board({key:1 for key in shown},metrics=shown,namespace='result_bubbles')
            if selected:
                st.session_state.map_selected=selected
                reset_result_page()
        else:
            messages={'Countries':'These sources do not supply author countries.',
                      'Institutions':'These sources do not supply author institutions.',
                      'Authors':'These sources do not supply author names.',
                      'Publication venues':'These sources do not supply journal or source names.',
                      'Citation attention':'No positive citation counts are supplied for these readings.'}
            st.info((messages.get(view,'No grouping details are supplied for these readings.') if items else 'No readings match these types.')+
                    ' Your reading list stays on the right.')
        metric='reported citations' if view=='Citation attention' else 'matching readings'
        hint=f"Size: {metric}. Colour: relative wording match, not quality. {data['missing']} readings lack metadata for this grouping."
        st.markdown(f'<div class="bubble-legend" tabindex="0" title="{hint}"><span></span>Weaker → stronger wording match</div>',unsafe_allow_html=True)
    with right:
        key=st.session_state.get('map_selected')
        if key in data['groups']:
            group=data['groups'][key]
            paper_ids=set(group['paper_ids'])
            items=[item for item in items if item.get('parent_id',item['id']) in paper_ids]
            with st.container(horizontal=True,vertical_alignment='center',gap='small'):
                st.caption('Filtered by '+label.lower()+' · '+group['label'])
                st.button('Clear filter',key='clear_map_selection',icon=':material/filter_alt_off:',
                          on_click=clear_result_filter,width='content')
        st.caption(f'{len(items)} results')
        if not items:
            st.info('No saved readings yet. Save papers from the results first.' if kind==['My reading list']
                    else 'No readings of this type were found. Choose another type.')
            return
        with st.container(height=620,border=False,key='continuous_results'):
            for index,item in enumerate(items):
                item_card(item,index,query,on_explain)
    if preview_item:=st.session_state.get('preview_item'):
        quick_preview(preview_item)
