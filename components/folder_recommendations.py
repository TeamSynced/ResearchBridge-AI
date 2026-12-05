import streamlit as st
from services import library,folder_recommendations as recommend,discover_session
from services.papers import safe_url
from services.vault_session import persist_vault


def folder_records(folder_id):
    catalog=library.catalog()
    ids={identity for identity,folder in st.session_state.paper_folders.items() if folder==folder_id}
    ids.update(identity for combo in st.session_state.saved_combos if combo.get('folder_id')==folder_id
               for identity in combo.get('reading_ids',[]))
    return [row for identity,row in catalog.items() if identity in ids]


def local_pool():
    state=st.session_state
    rows=[*state.get('papers',[]),*(state.get('discovery_sample') or [])]
    for combo in state.saved_combos:
        rows.extend(combo.get('papers',[]))
        for batch in combo.get('source_batches',{}).values():
            rows.extend(batch)
    for batch in state.get('selected_source_batches',{}).values():
        rows.extend(batch)
    return [row for row in rows if isinstance(row,dict) and row.get('id') and row.get('title')]


def start(folder_id):
    folder=st.session_state.folders.get(folder_id)
    if not folder:
        return
    profile=recommend.context(folder,folder_records(folder_id))
    choices=recommend.rank(profile,local_pool(),library.catalog().values())
    previous=st.session_state.setdefault('folder_recommendations',{}).get(folder_id,{})
    if previous.get('advisor'):
        previous['advisor'].cancel()
    job=discover_session.SUMMARIES.submit(recommend.ai_order,profile,choices) if choices else None
    st.session_state.folder_recommendations[folder_id]=dict(choices=choices,advisor=job,dismissed=set())


def add(folder_id,row):
    if folder_id not in st.session_state.folders:
        return
    if recommend.identity(row) in {recommend.identity(item) for item in library.catalog().values()}:
        return
    st.session_state.saved_papers[row['id']]=row
    st.session_state.paper_folders[row['id']]=folder_id
    persist_vault(fields=('saved_papers','paper_folders'))


@st.dialog('Paper preview')
def preview(row):
    st.subheader(row['title'])
    st.caption(' · '.join(filter(None,[row.get('source_name'),row.get('publication_date')])))
    st.write(row.get('abstract') or 'No abstract supplied.')
    if url:=safe_url(row.get('oa_url') or row.get('paper_url')):
        st.link_button('Original source',url)


def dismiss(folder_id,identity):
    st.session_state.folder_recommendations[folder_id]['dismissed'].add(identity)


def render(folder_id):
    if folder_id not in st.session_state.folders:
        return
    state=st.session_state.get('folder_recommendations',{}).get(folder_id)
    with st.container(horizontal=True,gap='small',vertical_alignment='center'):
        st.button('Recommend papers',icon=':material/auto_awesome:',key='folder_recommend_'+folder_id,
                  on_click=start,args=(folder_id,),help='Related papers already retrieved; optional on-device AI ranking')
        if state and state.get('ai_ids'):
            st.caption('AI-ranked')
    if not state:
        return
    advisor=state.get('advisor')
    if advisor and advisor.done() and not state.get('advice_read'):
        state['advice_read']=True
        state['ai_ids']=advisor.result() if not advisor.cancelled() and advisor.exception() is None else []
    excluded={recommend.identity(row) for row in library.catalog().values()}
    choices=[item for item in state['choices'] if recommend.identity(item['record']) not in excluded
             and item['record']['id'] not in state['dismissed']]
    order=state.get('ai_ids',[])
    choices.sort(key=lambda item:order.index(item['record']['id']) if item['record']['id'] in order else len(order))
    if advisor and not state.get('advice_read'):
        from screens.home import poll_discovery
        poll_discovery([],[advisor],False)
    if not choices:
        st.caption('No new matches in retrieved papers. Search more topics in Discover, then try again.')
    for item in choices[:5]:
        row=item['record'];key='folder_rec_'+folder_id+'_'+row['id']
        with st.container(border=True,key=key,gap='xxsmall'):
            st.markdown('**'+row['title']+'**')
            st.caption(item['reason'])
            with st.container(horizontal=True,gap='xxsmall'):
                st.button('Add',icon=':material/add:',key=key+'_add',on_click=add,args=(folder_id,row),help='Add to this folder')
                st.button('Preview',icon=':material/visibility:',key=key+'_preview',on_click=preview,args=(row,))
                st.button('×',key=key+'_dismiss',on_click=dismiss,args=(folder_id,row['id']),help='Dismiss')
