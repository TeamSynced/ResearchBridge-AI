"""Beginner-first discovery: express a question, choose a direction, open real research."""
from dataclasses import asdict
from copy import deepcopy
import os
import re
from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import streamlit as st
from services.papers import DiscoveryError, is_retracted_or_notice, search_papers, safe_url
from services.ranking import query_from_question, suggest_directions, shortlist
from services.discovery_ai import AIUnavailable, DEFAULT_MODEL, DEFAULT_HF_MODEL, guided_plan, interpret_question, explain_abstract
from components.paper_card import paper_card
from components.bubble_board import combination_board
from components.reading_workspace import reading_workspace
from services.demo_map import demo_papers
from screens.journal import journal_header
from screens.library import library_sidebar, render_library
from screens.research_matrix import render as render_research_matrix
from services.library import catalog as library_catalog, open_library
from screens.paper_reader import load_retrieved_paper, open_manual_reader
from services.ai_explainer import CARD_TITLES, generate_explanations, load_provider_configs
from services.paper_reader import validate_paper_input
from services.topic_signals import topic_signals, expand_directions_from_sample
from services.background_articles import search_background_articles
from screens.discovery_workspace import choose_reader, render_discovery_workspace, save_actions
from services.vault_session import initialize_vault, persist_vault

MAX_COMBOS=30

def secret(name, default=''):
    value=os.getenv(name,default)
    try:
        return st.secrets.get(name,value)
    except st.errors.StreamlitSecretNotFoundError:
        return value


def coach_configs():
    try:
        return load_provider_configs(st.secrets)
    except st.errors.StreamlitSecretNotFoundError:
        return load_provider_configs({})


def reserve_demo_ai_call(provider):
    if provider != 'huggingface':
        return True
    used=st.session_state.get('hf_requests_used',0)
    if used>=2:
        return False
    st.session_state.hf_requests_used=used+1
    return True


def explain_result_item(item,ai_key,model,provider):
    configs=coach_configs()
    if any(config.free_plan_confirmed for config in configs):
        try:
            generated=generate_explanations(item['title'],item['abstract'],configs,
                session_usage=st.session_state.setdefault('coach_usage',{}))
        except ValueError as exc:
            st.warning(str(exc))
            return None
        if generated.pack:
            card=generated.pack['research_problem']
            return {'simple':card['explanation'],'excerpt':card['supporting_excerpt'] or 'No supporting excerpt supplied.'}
        st.warning(generated.fair_use_notice or 'AI help is unavailable right now.')
        return None
    if not reserve_demo_ai_call(provider):
        st.warning('The free demo AI limit is reached for this session.')
        return None
    try:
        result=explain_abstract(item,st.session_state.get('topic',''),ai_key,model,provider)
        return {'simple':result['orientation'],'excerpt':result['evidence_quote']}
    except AIUnavailable as exc:
        st.warning(str(exc))
        return None


@st.cache_data(ttl=900, show_spinner=False, max_entries=40)
def retrieve(query, year, key, extra_queries=()):
    return search_papers(query,year,key,extra_queries)


def preview_topic_sample(question,plan):
    """Small live sample for bubble sizing; failure leaves counts unknown."""
    query=query_from_question(question)
    extra=(plan['directions'][0]['query'],) if plan.get('directions') else ()
    try:
        return retrieve(query,None,secret('OPENALEX_API_KEY'),extra)
    except DiscoveryError:
        return None


@st.cache_data(ttl=900,show_spinner=False,max_entries=40)
def retrieve_background(query):
    try:
        return search_background_articles(query,limit=5)
    except Exception:
        return []


def forget_session_key():
    st.session_state.gemini_session_key=''
    st.session_state.hf_session_key=''
    st.session_state.ai_guidance_opt_in=False


def combined_direction_query(plan, selected, fallback):
    phrases = [item['query'] for item in plan['directions'] if item['label'] in selected]
    if not phrases:
        return query_from_question(fallback)
    words = []
    seen = set()
    for phrase in phrases:
        for word in phrase.split():
            if word.casefold() not in seen:
                words.append(word)
                seen.add(word.casefold())
    return ' '.join(words)[:500]


def select_direction(label):
    selected = list(st.session_state.get('selected_directions', []))
    if label in selected:
        selected.remove(label)
    else:
        selected.append(label)
    st.session_state.selected_directions = selected
    st.session_state.last_selected_direction=label
    st.session_state.active_combo_id=None
    st.session_state.query = combined_direction_query(
        st.session_state.discovery_plan, selected, st.session_state.get('topic', ''))
    st.session_state.ui_step = 'Direction'


def discard_review():
    review=st.session_state.pop('map_review',{})
    for job in review.get('jobs',[]):
        job.cancel()
    if review.get('advisor'):
        review['advisor'].cancel()


def start_map_review():
    from services.discover_session import start_sources
    state=st.session_state
    question=state.research_question.strip()
    discard_review()
    old=state.pop('draft_work',None)
    if old:
        old[1].cancel()
    state.discovery_plan['question_locked']=True
    state.query=query_from_question(question)
    state.discovery_plan['review_question']=question
    index=state.get('active_combo_id')
    combos=state.get('saved_combos',[])
    if isinstance(index,int) and 0<=index<len(combos):
        saved=state.get('saved_papers',{})
        originals=state.discovery_plan.setdefault('original_readings',{})
        originals.update({i:saved[i] for i in combos[index].get('reading_ids',[]) if i in saved})
    state.map_review=dict(question=question, jobs=start_sources(question,custom_source_domains(),
        secret('OPENALEX_API_KEY'),retrieve_web), seen=set(), cards=[], decided=set(), records={})


def review_cards(plan,labels):
    from services import discover_session as search, question_review
    state=st.session_state
    review=state.get('map_review')
    if not review or review['question']!=state.get('research_question'):
        return []
    complete=[job for job in review['jobs'] if job.done() and job not in review['seen']]
    anchors=state.get('selected_directions') or labels
    if complete and anchors:
        review['seen'].update(complete)
        review['records'].update({r['id']:r for r in search.collect(complete)})
        excluded=set()
        excluded.update(plan.get('kept_papers',{}))
        excluded.update(review['decided'])
        excluded.update(c['record']['id'] for c in review['cards'])
        added=question_review.candidates(review['question'],review['records'].values(),anchors,excluded)
        review['cards'].extend(added[:max(0,5-len(review['cards']))])
    pending=[job for job in review['jobs'] if job not in review['seen']]
    if not pending and not review['cards'] and not review.get('broadened'):
        review['broadened']=True
        words=query_from_question(review['question']).split()
        broader=' '.join(words[:6])
        if broader and broader!=query_from_question(review['question']):
            review['jobs'].extend(search.start_sources(broader,custom_source_domains(),secret('OPENALEX_API_KEY'),retrieve_web))
            pending=[job for job in review['jobs'] if job not in review['seen']]
    if not pending and review['cards'] and 'advisor' not in review and state.get('use_local_ai',True):
        review['advisor']=search.SUMMARIES.submit(question_review.advise,review['question'],list(anchors),list(review['cards']))
    advisor=review.get('advisor')
    if advisor and advisor.done() and not review.get('advice_read'):
        review['advice_read']=True
        if not advisor.cancelled() and advisor.exception() is None:
            preferred=[c for c in advisor.result() if c['record']['id'] not in review['decided']]
            ids={c['record']['id'] for c in preferred}
            review['cards']=preferred+[c for c in review['cards'] if c['record']['id'] not in ids]
    waiting=pending+([advisor] if advisor and not review.get('advice_read') else [])
    if waiting:
        poll_discovery(waiting,[],not review['cards'])
    return review['cards'][:3]


def decide_map_card(card,keep):
    state=st.session_state
    review=state.map_review
    row=card['record']
    review['decided'].add(row['id'])
    review['cards']=[c for c in review['cards'] if c['record']['id']!=row['id']]
    if not keep:
        return
    plan=state.discovery_plan
    plan.setdefault('kept_papers',{})[row['id']]=row
    label=card['label']
    if label==card['anchor']:
        label='Reading: '+label
    direction=next((d for d in plan['directions'] if d['label']==label),None)
    if direction is None:
        direction=dict(label=label,query=label,meaning=card['reason'],sources=[])
        plan['directions'].append(direction)
        sections=plan.setdefault('sections',[dict(id='initial',title=state.topic,labels=[
            d['label'] for d in plan['directions'] if d['label']!=label])])
        section=next((s for s in sections if s['id']=='suggestions'),None)
        if section is None:
            section=dict(id='suggestions',title='Kept suggestions',labels=[])
            sections.append(section)
        section['labels'].append(label)
    if not any(s['id']==row['id'] for s in direction.get('sources',[])):
        direction.setdefault('sources',[]).append(dict(id=row['id'],title=row['title'],context=row.get('abstract','')))
    edge=[card['anchor'],label]
    edges=state.setdefault('concept_edges',[])
    if edge not in edges and edge[::-1] not in edges:
        edges.append(edge)
    state.selected_directions=list(dict.fromkeys([*state.get('concept_selected',[]),*(label for pair in edges for label in pair)]))


def keep_all_map_cards():
    # Snapshot the current batch: later arriving suggestions still need approval.
    for card in list(st.session_state.get('map_review',{}).get('cards',[])):
        decide_map_card(card,True)


def topic_partition(plan):
    import streamlit.components.v1 as components
    from pathlib import Path
    labels=[item['label'] for item in plan['directions']]
    canvas=components.declare_component('concept_connections',path=str(Path(__file__).resolve().parents[1]/'components'/'concept_canvas'))
    sections=plan.get('sections',[{'id':'initial','title':st.session_state.get('topic',''),'labels':labels}])
    cards=review_cards(plan,labels)
    proposals=[[card['anchor'],card['label']] for card in cards]
    event=canvas(selected=st.session_state.get('concept_selected',[]),proposals=proposals,labels=labels,sections=sections,edges=st.session_state.get('concept_edges',[]),accepted_event=st.session_state.get('concept_event'),key='concept_canvas',default=None)
    if event and event.get('nonce')!=st.session_state.get('concept_event'):
        st.session_state.concept_event=event['nonce']
        removed=set(event.get('removed_labels',[])) & set(labels)
        if removed:
            plan['directions']=[item for item in plan['directions'] if item['label'] not in removed]
            labels=[label for label in labels if label not in removed]
            for label in removed:
                st.session_state.get('selected_source_batches',{}).pop(label,None)
            if not labels:
                st.session_state.update(topic='',query='',research_question='')
                plan['question_locked']=False
        previous_edges=st.session_state.get('concept_edges',[])
        edges=[pair for pair in event.get('edges',[]) if len(pair)==2 and pair[0]!=pair[1] and all(label in labels for label in pair)]
        st.session_state.concept_edges=edges
        if 'sections' in event:
            st.session_state.discovery_plan['sections']=event['sections']
        standalone=[label for label in dict.fromkeys(event.get('selected',st.session_state.get('concept_selected',[]))) if label in labels]
        st.session_state.concept_selected=standalone
        selected=list(dict.fromkeys([*standalone,*(label for pair in edges for label in pair)]))
        st.session_state.selected_directions=selected
        st.session_state.active_combo_id=None
        discard_review()
        from services import discover_session as search, question_review
        old=st.session_state.pop('draft_work',None)
        if old:
            old[1].cancel()
        if edges:
            edited=plan.get('question_edit_basis','')
            if plan.get('question_locked') and not edited:
                edited=st.session_state.get('research_question','')
                plan['question_edit_basis']=edited
                plan['question_edit_topics']=list(dict.fromkeys(label for pair in previous_edges for label in pair))
            st.session_state.research_question=question_review.combined_question(edges,edited,plan.get('question_edit_topics',[]))
            st.session_state.query=query_from_question(st.session_state.research_question)
        if standalone and not plan.get('question_locked'):
            unlinked=[label for label in standalone if not any(label in pair for pair in edges)]
            base=st.session_state.get('research_question','') if edges else st.session_state.get('topic','')
            st.session_state.research_question=base+(' — '+', '.join(unlinked) if unlinked else '')
            st.session_state.query=query_from_question(st.session_state.research_question)
        if edges and not standalone and not plan.get('question_locked'):
            if st.session_state.get('use_local_ai',True):
                st.session_state.draft_work=(repr(edges),search.SUMMARIES.submit(question_review.draft_question,
                    [s['title'] for s in sections], edges,
                    [{'topic':d['label'],'scope':d.get('meaning',''),
                      'sources':[{'title':s.get('title',''),'text':s.get('context','')[:400]}
                                 for s in d.get('sources',[])[:3]]}
                     for d in plan.get('directions',[])
                     if d['label'] in {label for pair in edges for label in pair}]))
        elif not edges and not standalone and not plan.get('question_locked'):
            st.session_state.research_question=st.session_state.get('topic','')
            st.session_state.query=query_from_question(st.session_state.get('topic',''))
        st.rerun()
    state=st.session_state
    if state.get('selected_directions') or state.get('concept_edges') or plan.get('question_locked'):
        work=state.get('draft_work')
        if work and not plan.get('question_locked') and work[0]==repr(state.get('concept_edges')):
            future=work[1]
            if future.done():
                state.pop('draft_work',None)
                if not future.cancelled() and future.exception() is None and future.result():
                    state.research_question=future.result()
            else:
                poll_discovery([future],[],False)
        state.setdefault('research_question',state.get('topic',''))
        st.text_area('Your research question',height='content',key='research_question',on_change=update_research_question)
        st.button('Suggest additions →',key='expand_map_question',help='Find possible topics and readings for your edited question',
            disabled=not state.research_question.strip(),on_click=start_map_review,width='content')
        if state.get('map_review'):
            if not cards and all(job.done() for job in state.map_review['jobs']):
                st.caption('No more suggestions for this question.')
            if cards:
                count=len(state.map_review['cards'])
                st.button(f'Keep all ({count})',key='review_keep_all',icon=':material/done_all:',
                          on_click=keep_all_map_cards,width='content',
                          help='Keep all current suggestions; new suggestions remain undecided')
            for card in cards:
                row=card['record']
                with st.container(border=True,key='addition_card_'+row['id'],gap='xxsmall'):
                    st.markdown('**'+card['label']+'**')
                    st.caption('Connects to '+card['anchor'])
                    st.write(card['reason'])
                    if url:=safe_url(row.get('paper_url') or row.get('oa_url')):
                        st.link_button(row['title'],url,type='tertiary')
                    else:
                        st.caption(row['title'])
                    with st.container(horizontal=True,gap='xxsmall'):
                        for keep,label in ((True,'+ Keep'),(False,'× Skip')):
                            st.button(label,key=f"review_{keep}_{row['id']}",on_click=decide_map_card,args=(card,keep))
    return st.button('View papers →',key='view_map_papers',type='primary',
        disabled=not state.get('query','').strip(),width='content')


def load_results(query, year_value, year_label, openalex_key, extra_queries=()):
    with st.spinner(''):
        papers=retrieve(query,year_value,openalex_key,extra_queries)
    with st.spinner(''):
        articles=retrieve_background(query)
        web,notice=web_with_sources(query)
        articles=[*articles,*web]
        st.session_state.web_search_notice=notice
    st.session_state.papers=papers
    st.session_state.pop('search_failure',None)
    st.session_state.background_articles=articles
    st.session_state.nav_panel_open=False
    st.session_state.pop('map_selected',None)
    old=st.session_state.get('weights',{}) if st.session_state.get('searched_query')==query else {}
    terms=suggest_directions(papers)
    st.session_state.weights={term:old.get(term,1) for term in terms}
    for term,weight in old.items():
        if weight>1:
            st.session_state.weights[term]=weight
    st.session_state.searched_query=query
    st.session_state.searched_year=year_label
    st.session_state.search_phrases=[query,*extra_queries]
    st.session_state.pop('selected_paper',None)
    if st.session_state.get('selected_directions'):
        save_current_combo()
        return papers
    active=st.session_state.get('active_combo_id')
    combos=st.session_state.get('saved_combos',[])
    if (isinstance(active,int) and 0<=active<len(combos)
            and combos[active]['query']==query and combos[active]['year_filter']==year_label):
        combos[active]['papers']=papers
        combos[active]['weights']=dict(st.session_state.weights)
        combos[active]['searched_year']=year_label
    persist_vault()
    return papers


def save_current_combo():
    plan=st.session_state.get('discovery_plan')
    if not plan:
        return
    selected=list(st.session_state.get('selected_directions',[]))
    query=st.session_state.get('query','').strip()
    name=' + '.join(selected) or query or 'My question'
    sample=st.session_state.get('discovery_sample')
    compact_sample=[dict(title=paper.get('title'),abstract=(paper.get('abstract') or '')[:1200],
        topics=paper.get('topics') or [],keywords=paper.get('keywords') or [],
        is_retracted=paper.get('is_retracted'))
        for paper in (sample or [])[:80]] if sample is not None else None
    combo=dict(name=name[:75],topic=st.session_state.get('topic',''),plan=plan,
        selected=selected,query=query,year_filter=st.session_state.get('year_filter','Any year'),
        papers=list(st.session_state.get('papers',[])) if (st.session_state.get('searched_query')==query
            and st.session_state.get('searched_year')==st.session_state.get('year_filter','Any year')) else [],
        weights=dict(st.session_state.get('weights',{})),
        articles=list(st.session_state.get('background_articles',[])),reading_ids=[],sample=compact_sample,
        concept_selected=list(st.session_state.get('concept_selected',[])),concept_edges=list(st.session_state.get('concept_edges',[])),source_batches=dict(st.session_state.get('selected_source_batches',{})),
        research_question=st.session_state.get('research_question',''),
        searched_year=st.session_state.get('searched_year','Any year'))
    combos=st.session_state.setdefault('saved_combos',[])
    working=st.session_state.get('working_combo_id')
    match=next((i for i,item in enumerate(combos) if item.get('id')==working),None) if working else next(
        (i for i,item in enumerate(combos) if item['query']==query and item['selected']==selected
         and item['topic']==combo['topic'] and item['year_filter']==combo['year_filter']),None)
    previous=combos[match] if match is not None else {}
    combo.update(id=previous.get('id') or working or uuid4().hex,
        created_at=previous.get('created_at') or datetime.now(timezone.utc).isoformat(),
        permanent=previous.get('permanent',True) if previous else False,
        folder_id=previous.get('folder_id'))
    if match is None:
        if len(combos)>=MAX_COMBOS:
            st.session_state.combo_limit_notice=True
            return
        # Papers explicitly saved before their map was created travel with it.
        available={paper['id'] for paper in [*combo['papers'],*combo['articles']]}
        available.update(record['id'] for batch in combo['source_batches'].values() for record in batch)
        combo['reading_ids']=list(dict.fromkeys(identity for identity in st.session_state.get('loose_reading_ids',[]) if identity in available))
        st.session_state.loose_reading_ids=[identity for identity in st.session_state.get('loose_reading_ids',[]) if identity not in combo['reading_ids']]
        combos.append(deepcopy(combo))
        match=len(combos)-1
    else:
        combo['reading_ids']=list(combos[match].get('reading_ids',[]))
        combo['name']=combos[match]['name']
        combos[match]=deepcopy(combo)
    st.session_state.active_combo_id=match
    st.session_state.working_combo_id=combo['id']
    persist_vault()


def autosave_research():
    state=st.session_state
    if not state.get('discovery_plan',{}).get('directions') or not state.get('query','').strip():
        return
    if not state.get('working_combo_id'):
        active=state.get('active_combo_id')
        combos=state.get('saved_combos',[])
        if isinstance(active,int) and 0<=active<len(combos):
            state.working_combo_id=combos[active].setdefault('id',uuid4().hex)
        else:
            state.working_combo_id=uuid4().hex
    signature=repr([state.working_combo_id,state.discovery_plan,state.get('query'),
        state.get('selected_directions'),state.get('concept_edges'),state.get('research_question'),
        state.get('year_filter'),state.get('papers'),state.get('background_articles')])
    if signature!=state.get('autosave_signature'):
        save_current_combo()
        if state.get('vault_saved',True):
            state.autosave_signature=signature


def rename_combo(index):
    name=st.session_state.get(f'combo_name_{index}','').strip()[:75]
    if name:
        st.session_state.saved_combos[index]['name']=name
        st.session_state.saved_combos[index]['permanent']=True
        if persist_vault():
            st.session_state.edit_combo_index=None


def remove_combo(index):
    combos=st.session_state.saved_combos
    deleted={'index':index,'combo':combos.pop(index),
        'was_active':st.session_state.get('active_combo_id')==index}
    active=st.session_state.get('active_combo_id')
    if isinstance(active,int):
        st.session_state.active_combo_id=None if active==index else active-1 if active>index else active
    if persist_vault():
        st.session_state.deleted_combo=deleted


def undo_remove_combo():
    deleted=st.session_state.get('deleted_combo')
    if not deleted:
        return
    index=min(deleted['index'],len(st.session_state.saved_combos))
    st.session_state.saved_combos.insert(index,deleted['combo'])
    active=st.session_state.get('active_combo_id')
    if deleted['was_active']:
        st.session_state.active_combo_id=index
    elif isinstance(active,int) and active>=index:
        st.session_state.active_combo_id=active+1
    if persist_vault():
        st.session_state.pop('deleted_combo',None)


def open_combo(index):
    discard_review()
    st.session_state.pop("draft_work",None)
    combo=deepcopy(st.session_state.saved_combos[index])
    identity=combo.get('id') or uuid4().hex
    st.session_state.saved_combos[index]['id']=identity
    st.session_state.working_combo_id=identity
    st.session_state.active_combo_id=index
    if not persist_vault():
        return False
    st.session_state.pop('search_failure',None)
    st.session_state.update(topic=combo['topic'],question=combo['topic'],
        discovery_plan=combo['plan'],selected_directions=list(combo['selected']),query=combo['query'],
        year_filter=combo['year_filter'],result_page=0,paper_view='Papers',last_selected_direction=None,
        selected_source_batches=combo.get('source_batches',{}),discovery_sample=combo.get('sample'),concept_edges=combo.get('concept_edges',[]),concept_selected=combo.get('concept_selected',[]),
        research_question=combo.get('research_question',combo['topic']))
    if combo['papers']:
        st.session_state.update(papers=list(combo['papers']),weights=dict(combo['weights']),
            background_articles=list(combo.get('articles',[])),
            searched_query=combo['query'],searched_year=combo['searched_year'],ui_step='Papers')
    else:
        for key in ('papers','weights','searched_query','background_articles'):
            st.session_state.pop(key,None)
        st.session_state.ui_step='Direction'
    st.session_state.nav_panel_open=False
    return True


def render_combo_tray():
    combos=st.session_state.setdefault('saved_combos',[])
    if st.session_state.get('combo_limit_notice'):
        st.warning(f'Folders is full at {MAX_COMBOS} research sets. Remove one to save another.')
    if st.session_state.get('deleted_combo'):
        st.button('Undo',icon=':material/undo:',key='undo_combo',on_click=undo_remove_combo,width='content')
    if not combos:
        st.caption('Your research appears automatically in Recent.')
        return
    for index,combo in enumerate(combos):
        count=len(combo['papers'])
        label=combo['name']+(f' · {count} papers' if count else ' · ready to search')
        open_button,edit_button,remove_button=st.columns([6,1,1],gap='small')
        open_button.button(label,key=f'combo_{index}',on_click=open_combo,args=(index,),
            type='primary' if st.session_state.get('active_combo_id')==index else 'secondary',width='stretch')
        edit_button.button('✎',key=f'combo_edit_{index}',help='Rename study set',
            on_click=lambda i=index: st.session_state.update(edit_combo_index=i))
        remove_button.button('×',key=f'combo_remove_{index}',help='Remove study set',
            on_click=remove_combo,args=(index,))
        if st.session_state.get('edit_combo_index')==index:
            st.text_input('Study set name',value=combo['name'],key=f'combo_name_{index}',max_chars=75)
            st.button('Save',key=f'combo_rename_{index}',on_click=rename_combo,args=(index,))
    if st.session_state.get('vault_saved',True):
        st.caption('Bookmark this page to return to your saved study sets.')


def open_combo_reading(index):
    if open_combo(index):
        st.session_state.ui_step='Combo reading'


def edit_combo(index):
    if open_combo(index):
        st.session_state.ui_step='Direction'


def read_active_map():
    active=st.session_state.get('active_combo_id')
    if isinstance(active,int) and 0<=active<len(st.session_state.saved_combos):
        open_combo_reading(active)


def page_combo_reading(ai_key='',enabled=False,model='',provider='huggingface'):
    index=st.session_state.get('active_combo_id')
    combos=st.session_state.get('saved_combos',[])
    if not isinstance(index,int) or not 0<=index<len(combos):
        st.session_state.ui_step='Vault'
        st.rerun()
    combo=combos[index]
    st.header(combo['name'])
    with st.container(horizontal=True):
        st.button('Folders',icon=':material/arrow_back:',on_click=open_library)
        st.button('Edit map',on_click=edit_combo,args=(index,))
        if combo.get('papers') or combo.get('articles'):
            st.button('View papers',on_click=open_combo,args=(index,))
    catalog={p['id']:p for p in [*combo.get('papers',[]),*combo.get('articles',[])]}
    catalog.update(st.session_state.get('saved_papers',{}))
    items=[catalog[i] for i in combo.get('reading_ids',[]) if i in catalog]
    if not items:
        st.info('No papers saved in this map yet. Open its results and save the papers you want to read.')
        return
    library,reader=st.columns([1,3],gap='small')
    with library:
        st.caption(f'{len(items)} saved items')
        selected=st.radio('Documents',[p['id'] for p in items],
            format_func=lambda key:catalog[key]['title'],key=f'study_document_{index}',label_visibility='collapsed')
    with reader:
        paper=catalog[selected]
        st.session_state.reader_id=paper['id']
        st.session_state.reader_origin='Combo reading'
        st.session_state.setdefault('reading_catalog',{})[paper['id']]=paper
        st.subheader(paper['title'])
        text,original,notes,coach,foundations=st.tabs(['Abstract','Original source','Notes & board','Learning tools','Foundations'])
        with text:
            with st.container(height=540,border=True):
                st.write(paper.get('abstract') or 'No abstract supplied. Open Original source to read the paper.')
            st.caption('Retrieved abstract. Open Original source for the complete document.')
        with original:
            url=safe_url(paper.get('oa_url') or paper.get('paper_url'))
            if url:
                st.link_button('Original source',url)
                st.iframe(url,height=560)
                st.caption('If the publisher blocks this preview, open Original source in a new tab.')
            else:
                st.caption('No source link supplied.')
        with notes:
            reading_workspace(paper,{},fixed_document=True)

        with coach:
            render_reading_tools(paper,ai_key,enabled,model,provider)
        with foundations:
            from screens.knowledge_check import render_knowledge_check
            render_knowledge_check(paper)


def page_vault():
    st.header('Folders')
    st.button('Search topics',icon=':material/search:', on_click=go, args=('Question',))
    combos=st.session_state.get('saved_combos',[])
    if not combos:
        st.caption('No research folders yet.')
        return
    rows=[{'Saved map':c['name'],'Topics':' + '.join(c.get('selected',[])),
        'Found':len(c.get('papers',[]))+len(c.get('articles',[])), 'Saved':len(set(c.get('reading_ids',[])))} for c in combos]
    import streamlit.components.v1 as components
    from pathlib import Path
    table=components.declare_component('vault_double_click',path=str(Path(__file__).resolve().parents[1]/'components'/'vault_table'))
    event=table(rows=rows,key='vault_table',default=None)
    selected=[]
    if event and 0<=event.get('index',-1)<len(combos):
        selected=[event['index']]
        if event.get('action')=='open' and event.get('nonce')!=st.session_state.get('vault_open_event'):
            st.session_state.vault_open_event=event['nonce']
            open_combo_reading(selected[0])
            st.rerun()
    if selected:
        index=selected[0]
        with st.container(horizontal=True):
            st.button('Read papers',icon=':material/menu_book:',on_click=open_combo_reading,args=(index,),key='vault_open')
            st.button('Edit map',icon=':material/edit:',on_click=edit_combo,args=(index,),key='vault_edit')
            with st.popover('Rename',icon=':material/edit:'):
                st.text_input('Name',value=combos[index]['name'],key=f'combo_name_{index}',max_chars=75)
                st.button('Save',on_click=rename_combo,args=(index,))
            st.button('Delete map',icon=':material/delete_outline:',on_click=remove_combo,args=(index,))
    if st.session_state.get('deleted_combo'):
        st.button('Undo',icon=':material/undo:',on_click=undo_remove_combo)


STEPS = ['Question', 'Direction', 'Papers', 'My Library', 'Sources']


def go(step):
    st.session_state.ui_step=step


DISCOVERY_STATE_KEYS=(
    'question','submitted_topic','topic','query','discovery_plan','discovery_sample',
    'selected_directions','selected_source_batches','concept_edges','concept_selected','concept_event',
    'research_question','meaning_question','grouped_plan','grouping_signature',
    'topic_jobs','topic_writers','topic_batches','topic_seen','topic_search_sample',
    'topic_limit','topic_started','search_record_count','source_search_seconds',
    'summary_seconds','retry_topic_summary','summary_offset','papers','background_articles',
    'weights','searched_query','searched_year','selected_paper','reader_id','plan_direction',
    'last_selected_direction','map_selected','map_signature','concept_canvas','exact_search_edit',
    'search_failure','abstract_help','web_search_notice','result_page','reading_page',
    'research_goal','year_filter','active_combo_id','working_combo_id','autosave_signature','preview_item',
)


def fresh_discover():
    from copy import deepcopy
    state=st.session_state
    if state.get('discovery_plan'):
        # Retain the last unfinished map within this session for recovery.
        state.last_discovery={key:deepcopy(state[key]) for key in DISCOVERY_STATE_KEYS
                              if key in state and key not in ('topic_jobs','topic_writers','topic_batches','topic_seen')}
    old_active=state.get('active_combo_id')
    state.active_combo_id=None
    if not persist_vault(fields=('active_combo_id',)):
        state.active_combo_id=old_active
        return
    discard_review()
    draft=state.pop('draft_work',None)
    if draft:
        draft[1].cancel()
    for future in [*state.get('topic_jobs',[]),*state.get('topic_writers',{})]:
        future.cancel()
    for key in list(state):
        if key in DISCOVERY_STATE_KEYS or key.startswith('search_meaning_'):
            state.pop(key,None)
    state.update(ui_step='Question',nav_panel_open=False)
    state.search_panel_revision=state.get('search_panel_revision',0)+1


def resume_last_discovery():
    state=st.session_state
    state.update(state.get('last_discovery',{}))
    active=state.get('active_combo_id')
    if not isinstance(active,int) or not 0<=active<len(state.get('saved_combos',[])):
        state.active_combo_id=None
    persist_vault(fields=('active_combo_id',))
    state.ui_step='Papers' if state.get('papers') or state.get('background_articles') else 'Direction'


def open_nav(step):
    st.session_state.nav_panel_open = step == "Settings" and not st.session_state.get("nav_panel_open")
    if step in STEPS:
        st.session_state.ui_step=step


def open_workspaces():
    st.session_state.nav_panel_open = False
    go('Workspaces')


def open_knowledge_check(paper=None, lessons_only=False):
    st.session_state.knowledge_return = st.session_state.ui_step
    st.session_state.knowledge_check_paper = paper
    st.session_state.knowledge_lessons_only = lessons_only
    st.session_state.nav_panel_open = False
    go('Knowledge check')


def close_nav():
    st.session_state.nav_panel_open=False


def sidebar():
    st.session_state.setdefault('nav_panel_open',False)
    with st.sidebar:
        st.html('<div class="journal-brand"><img src="app/static/journal/brand.svg" alt="">ResearchBridge</div>')
        step = st.session_state.ui_step
        settings = st.session_state.nav_panel_open
        def nav(label, key, icon, active, callback, *args):
            st.button(label, key=key, icon=f":material/{icon}:",
                      type="primary" if active and not settings else "tertiary",
                      width="stretch", on_click=callback, args=args)
        nav("New research", "rail_Question", "add_circle", step in ("Question", "Direction", "Papers"),
            fresh_discover)
        nav("My Library", "rail_My Library", "local_library", step in ("My Library", "Saved", "Vault", "Combo reading"), open_library)
        with st.container(key="library_tree", gap=None):
            library_sidebar()
        nav("Guided Reading", "rail_guided", "menu_book", step == "Guided reading",
            open_tool, "Guided reading")
        nav("Workspace", "rail_workspace", "dashboard", step in ("Workspaces", "Workspace picker", "Read paper"),
            open_workspaces)
        st.button("Settings", key="rail_Settings", icon=":material/settings:",
                  type="primary" if settings else "tertiary", width="stretch", on_click=open_nav, args=("Settings",))
    provider=st.session_state.get('ai_provider','Hugging Face')
    hf_key=st.session_state.get('hf_session_key','') or secret('HF_TOKEN')
    gemini_key=st.session_state.get('gemini_session_key','') or secret('GEMINI_API_KEY')
    ai_key=hf_key if provider=='Hugging Face' else gemini_key
    model=secret('HF_MODEL',DEFAULT_HF_MODEL) if provider=='Hugging Face' else secret('GEMINI_MODEL',DEFAULT_MODEL)
    enabled=st.session_state.get('ai_guidance_opt_in',False)
    if st.session_state.nav_panel_open:
        with st.container(key='nav_panel',border=True):
            with st.container(horizontal=True,vertical_alignment='center',key='settings_heading'):
                st.subheader('Settings')
                st.button('Close settings',icon=':material/close:',key='nav_close',on_click=close_nav)
            with st.expander('Learning tools'):
                st.button('Knowledge check & learning cards',on_click=open_knowledge_check)
            with st.expander('Search sources'):
                source_settings()
            with st.expander('Search details'):
                search_diagnostics()
            with st.expander('Local AI · free'):
                st.toggle('Use local AI for search summaries',value=True,key='use_local_ai')
                st.caption('Ready · local topic summaries' if local_ai_ready() else 'Local model is not running. Start Ollama and download qwen3:4b.')
            with st.expander('AI connection'):
                provider=st.selectbox('Provider', ['Hugging Face','Gemini'], key='ai_provider')
                hf_key=st.text_input('Hugging Face token (this session only)',type='password',key='hf_session_key') or secret('HF_TOKEN')
                gemini_key=st.text_input('Gemini key (this session only)',type='password',key='gemini_session_key') or secret('GEMINI_API_KEY')
                ai_key=hf_key if provider=='Hugging Face' else gemini_key
                model=secret('HF_MODEL',DEFAULT_HF_MODEL) if provider=='Hugging Face' else secret('GEMINI_MODEL',DEFAULT_MODEL)
                enabled=st.checkbox('Use live AI guidance',key='ai_guidance_opt_in')
                if provider=='Hugging Face':
                    st.link_button('Get a free Hugging Face token ↗','https://huggingface.co/settings/tokens')
                    st.caption(f"Free account credits · {max(0,2-st.session_state.get('hf_requests_used',0))} demo calls left")
                else:
                    st.link_button('Get a Gemini API key ↗','https://aistudio.google.com/api-keys')
                st.button('Forget session key',on_click=forget_session_key)
            with st.expander('Rehearsal & examples'):
                if st.button('Try an example research map',key='try_map_demo'):
                    install_search(demo_papers(),'Illustrative research-map demo','Illustrative years','Papers')
                    st.rerun()
                from services.rehearsal import saved_searches
                for item in saved_searches():
                    if st.button('Load saved real search: '+item['label'],key='saved_'+item['label']):
                        install_search(item['papers'],item['query'],'Saved search; original timestamps preserved','Papers')
                        st.rerun()
    return ai_key, enabled, 'huggingface' if provider=='Hugging Face' else 'gemini', model


def install_search(papers,query,year,step):
    st.session_state.update(papers=papers,query=query,discovery_plan=guided_plan(query),
        weights={term:1 for term in suggest_directions(papers)},searched_query=query,
        searched_year=year,background_articles=[],nav_panel_open=False,
        ui_step='Papers' if step=='Bubble map' else step,
        result_page=0,selected_directions=[],active_combo_id=None)
    for key in ('map_selected','reader_id','plan_direction','search_failure'):
        st.session_state.pop(key,None)


@st.fragment(run_every=0.8)
def poll_discovery(sources, writers, waiting):
    if any(job.done() for job in (*sources,*writers)):
        st.rerun()
    if waiting:
        st.markdown('<span role="status" aria-label="Searching" class="rb-wait"></span>',unsafe_allow_html=True)


def page_question(ai_key,enabled,model,provider):
    with st.container(key='topic_query_shell'):
        with st.form('topic_query_form',border=False,enter_to_submit=False):
            field,arrow=st.columns([12,1],gap='small',vertical_alignment='bottom')
            with field:
                draft=st.text_input('Your research question',key='question',
                    placeholder='Type a topic',max_chars=700,label_visibility='collapsed',autocomplete='off')
            with arrow:
                submitted=st.form_submit_button('→',help='Show topic options',type='tertiary')
    submitted=submitted and bool(draft.strip())
    from services import discover_session as discovery
    from time import monotonic
    state = st.session_state
    if submitted:
        for future in [*state.get('topic_jobs', []), *state.get('topic_writers', [])]:
            future.cancel()
        question = draft.strip()
        jobs = discovery.start_sources(question, custom_source_domains(), secret('OPENALEX_API_KEY'), retrieve_web)
        state.update(submitted_topic=question, topic_jobs=jobs, topic_writers={}, topic_batches=[],
                     topic_consumed=False, topic_overview_started=False, topic_summary_notice='', topic_summary_started=0, topic_search_sample=[], topic_seen=set(), topic_limit=3, topic_started=monotonic(),
                     grouped_plan={'origin':'Source groups','directions':[]})
        for key in list(state):
            if key.startswith('search_meaning_'):
                del state[key]
        with st.spinner(''):
            discovery.first_sample(jobs)
    question = state.get('submitted_topic','')
    if not question:
        return
    jobs = state.get('topic_jobs', [])
    meaning_plan = state.get('grouped_plan', {'directions':[]})
    choices = meaning_plan['directions']
    if jobs:
        complete = [job for job in jobs if job.done() and job not in state.topic_seen]
        if complete:
            state.topic_seen.update(complete)
            records = discovery.collect(complete)
            from services.scholarly import merge_records
            known = {record['id'] for record in state.topic_search_sample}
            combined=merge_records([*state.topic_search_sample,*records])
            fresh = [record for record in combined if record['id'] not in known]
            state.topic_search_sample=combined
            if fresh:
                raw, extra = discovery.initial_choices(question, fresh)
                state.topic_batches.append((len(choices), raw, len(extra)))
                choices.extend(extra)
                state.search_record_count = len(state.topic_search_sample)
                state.source_search_seconds = round(monotonic()-state.topic_started,2)
    sample = state.get('topic_search_sample', [])
    if state.get('topic_consumed'):
        return
    pending_sources = [job for job in jobs if job not in state.get('topic_seen',set())]
    if pending_sources and monotonic() - state.topic_started < 25:
        poll_discovery(pending_sources, [], True)
        return
    if not sample:
        st.info('No sources came back. Try fewer words and tap the arrow to retry.')
        return
    from services.live_concepts import source_concepts
    meaning_plan = source_concepts(question, sample, limit=24)
    readable = bool(meaning_plan.get('directions'))
    selected_meanings = []
    build_map = True
    if build_map:
        state.topic_consumed = True
        same_question=question.strip()==st.session_state.get('topic','').strip()
        old_plan=st.session_state.get('discovery_plan',{})
        previous_selected=list(st.session_state.get('selected_directions',[]))
        previous_directions=st.session_state.get('discovery_plan',{}).get('directions',[]) if same_question else []
        plan=meaning_plan

        # Keep the actual records behind selected groups, not just their labels.
        selected_ids={source['id'] for group in selected_meanings for source in group.get('sources',[])}
        retained_records=[record for record in sample if not selected_meanings or record['id'] in selected_ids]
        source_batches=dict(st.session_state.get('selected_source_batches',{}))
        source_batches[question.strip()]=retained_records
        st.session_state.selected_source_batches=source_batches
        if not readable:
            plan={**plan,'directions':[{'label':question[:50],'query':query_from_question(question),
                'meaning':'All retrieved source records; topic summaries are unavailable.',
                'sources':[],'source_count':len(retained_records)}],
                'origin':'Full source sample · summaries unavailable'}
        if selected_meanings:
            plan={**plan,'directions':[member for group in selected_meanings for member in group.get('members',[group])],
                'understanding':'The meanings you selected.',
                'origin':'User-selected search meanings'}
        if retained_records:
            from services.live_concepts import source_concepts
            # A checkbox groups papers. Each paper can contribute several map
            # concepts, even when the checkbox list assigned it to one group.
            topics=source_concepts(question,retained_records,limit=36)['directions']
            metadata={term.casefold() for record in retained_records
                      for term in [*(record.get('keywords') or []),*(record.get('topics') or [])]
                      if isinstance(term,str)}
            topics.sort(key=lambda item: (item['label'].casefold() in metadata,item['source_count'],
                any(item['label'].casefold() in source['title'].casefold() for source in item['sources'])),reverse=True)
            seen={item['label'].casefold() for item in plan['directions']}
            for item in topics:
                if len(seen)>=24:
                    break
                if item['label'].casefold() not in seen:
                    plan={**plan,'directions':[*plan['directions'],item]}
                    seen.add(item['label'].casefold())
        focused_question=' '.join(direction['query'] for direction in selected_meanings) if selected_meanings else question
        if not plan.get('directions'):
            plan={**plan,'directions':[{'label':question[:50],'query':query_from_question(question),'meaning':'Your original search phrase; no source concepts were available.'}]}
        # A checkbox refines the search; it must not undo an explicit bubble choice.
        labels={direction['label'] for direction in plan['directions']}
        retained=[direction for direction in previous_directions
            if direction['label'] in previous_selected and direction['label'] not in labels]
        plan={**plan,'directions':[*plan['directions'],*retained]}
        existing=list(old_plan.get('directions',[]))
        sections=list(old_plan.get('sections',[]))
        if existing and not sections:
            sections=[{'id':'initial','title':st.session_state.get('topic',''),'labels':[d['label'] for d in existing]}]
        if same_question and sections:
            section=next((section for section in sections if section['title']==question),sections[-1])
        else:
            section={'id':f'section_{len(sections)}','title':question,'labels':[]}
            sections.append(section)
        known={d['label']:d for d in existing}
        for direction in plan['directions']:
            label=direction['label']
            if label not in known:
                existing.append(direction)
                known[label]=direction
            elif direction.get('sources'):
                merged={source['id']:source for source in [*known[label].get('sources',[]), *direction['sources']]}
                known[label]={**known[label], 'sources':list(merged.values()), 'source_count':len(merged)}
            if label not in section['labels'] and not any(label in other['labels'] for other in sections if other is not section):
                section['labels'].append(label)
        discard_review()
        plan={**plan,'directions':list(known.values()),'sections':sections,
              **{k:old_plan[k] for k in ('kept_papers','original_readings','question_locked','question_edit_basis','question_edit_topics','review_question') if k in old_plan}}
        query=combined_direction_query(plan,previous_selected,focused_question) if previous_selected else query_from_question(focused_question)
        st.session_state.update(topic=question,research_goal='Help me start',discovery_plan=plan,
            query=query,ui_step='Direction',result_page=0,
            selected_directions=previous_selected,active_combo_id=None,discovery_sample=sample,last_selected_direction=None)
        for name in ('plan_direction','papers','weights','searched_query','selected_paper','abstract_help','map_selected','reader_id'):
            st.session_state.pop(name,None)
        st.session_state.search_panel_revision=st.session_state.get('search_panel_revision',0)+1
        st.rerun()


def page_direction(openalex_key,ai_key='',enabled=False,model='',provider='huggingface'):
    plan=st.session_state.discovery_plan
    journal_header('Discover', 'Shape a question, connect ideas, and find your papers.', 'Discover',search=False)
    if st.session_state.pop('ai_notice', None):
        st.caption('AI unavailable or not configured. Showing guided search concepts.')
    with st.container(key='discovery_toolbar',horizontal=True,gap='xxsmall'):
        with st.popover('Add topic',icon=':material/add:',width='content',key=f"search_panel_{st.session_state.get('search_panel_revision',0)}"):
            page_question(ai_key,enabled,model,provider)
        with st.popover('Filters',icon=':material/tune:',width='content'):
            year=st.selectbox('Publication window',['Any year','Since 2024','Since 2020','Since 2015'],key='year_filter')
            st.session_state.exact_search_edit=st.session_state.get('query','')
            st.text_input('Exact search terms',key='exact_search_edit',max_chars=500,on_change=update_exact_search)
            if st.session_state.get('query','').strip():
                st.link_button('Search the web ↗','https://www.google.com/search?'+urlencode({'q':st.session_state.query}))
    search_now=topic_partition(plan)
    query=st.session_state.get('query','')
    if search_now:
        try:
            batches=st.session_state.get('selected_source_batches',{})
            active_labels=set(st.session_state.get('selected_directions',[]))
            focused=[item for item in plan['directions'] if item['label'] in active_labels and item.get('sources')]
            # Connections can span the board. With no focus, use the latest topic's readings.
            source_batches=batches.values() if focused else [batches.get(st.session_state.get('topic','').strip(),[])]
            selected_records=list({record['id']:record for records in source_batches for record in records}.values())
            if selected_records or plan.get('kept_papers') or plan.get('original_readings'):
                if focused:
                    matches={source['id'] for item in focused for source in item['sources']}
                    selected_records=[record for record in selected_records if record['id'] in matches]
                selected_records=list({r['id']:r for r in [*selected_records,*plan.get('original_readings',{}).values(),*plan.get('kept_papers',{}).values()]}.values())
                if plan.get('review_question'):
                    state_question=st.session_state.get('research_question') or plan['review_question']
                    st.session_state.query=query_from_question(state_question)
                    query=st.session_state.query
                    st.session_state.result_order='Best match'
                cutoff=None if year=='Any year' else int(year[-4:])
                def eligible(record):
                    if record.get('is_retracted') is True:return False
                    if cutoff:
                        try:return int((record.get('publication_date') or '')[:4])>=cutoff
                        except ValueError:return False
                    return True
                edges=st.session_state.get('concept_edges',[])
                if active_labels and not plan.get('review_question'):
                    connected_terms=' '.join(st.session_state.get('selected_directions',[]))
                    try:
                        connected_results=retrieve(query_from_question(connected_terms),year,openalex_key)
                        selected_records=list({r['id']:r for r in [*selected_records,*connected_results]}.values())
                    except DiscoveryError:
                        pass
                    from services.question_review import rank_connected_records
                    selected_records=rank_connected_records(selected_records, edges, query)
                    st.session_state.result_order='Best match'
                records=[record for record in selected_records if eligible(record)]
                papers=[record for record in records if not record.get('content_scope') and record.get('paper_type')!='Background article']
                st.session_state.update(papers=papers,background_articles=[record for record in records if record.get('content_scope') or record.get('paper_type')=='Background article'],
                    searched_query=query,searched_year=year,weights={},search_phrases=[query],reading_page=0)
                selected=st.session_state.get('selected_directions',[])
                saved_search=any(isinstance(combo,dict) and combo.get('query')==query
                    and combo.get('selected',[])==selected
                    and combo.get('topic')==st.session_state.get('topic','')
                    and combo.get('year_filter','Any year')==year
                    for combo in st.session_state.get('saved_combos',[]))
                if selected or saved_search:
                    save_current_combo()
                st.session_state.pop('search_failure',None)
            else:
                papers=load_results(query,None if year=='Any year' else int(year[-4:]),year,openalex_key)
            if papers or st.session_state.get('background_articles'):
                st.session_state.ui_step='Papers'
                st.session_state.result_page=0
                st.rerun()
            else:
                show_source_warnings(papers)
                message='No records found. Try a shorter phrase, a different direction, or Any year.'
                st.session_state.search_failure=(query,message)
                st.warning(message)
        except DiscoveryError as exc:
            message=str(exc)
            st.session_state.search_failure=(query,message)
            st.error(message)


def sample_notice(papers):
    if any(p.get('provenance',{}).get('source')=='Illustrative interface demo' for p in papers):
        st.warning('Example data: invented records for trying the interface.')
    elif any(p.get('rehearsal_snapshot') for p in papers):
        st.info('Saved real-paper search for rehearsal · original timestamps preserved')


def page_papers(ai_key,enabled,model,provider):
    sample_notice(st.session_state.papers)
    show_source_warnings(st.session_state.papers)
    available=enabled and (bool(ai_key) or any(config.free_plan_confirmed for config in coach_configs()))
    explain=(lambda item: explain_result_item(item,ai_key,model,provider)) if available else None
    render_discovery_workspace(st.session_state.papers,
        st.session_state.get('background_articles',[]),
        st.session_state.searched_query,st.session_state.weights,explain,on_read_map=read_active_map)


def show_paper_results():
    papers=st.session_state.papers
    st.header('A few places to begin')
    st.caption(f"{len(papers)} source records · {st.session_state.searched_query}")
    sample_notice(papers)
    goal=st.selectbox('Choose what helps you now',['Help me start','Best matches','Recent research','Free to read'],key='paper_goal')
    ranked=shortlist(papers,st.session_state.searched_query,st.session_state.weights,goal)
    if not ranked:
        st.warning('No eligible records to recommend. Change your direction.')
        return
    page=min(st.session_state.get('result_page',0),max((len(ranked)-1)//2,0))
    st.session_state.result_page=page
    for paper in ranked[page*2:page*2+2]:
        paper_card(paper,st.session_state.weights,query=st.session_state.searched_query,compact=True)
    prev,position,nxt=st.columns([1,2,1])
    prev.button('Previous',icon=':material/chevron_left:',disabled=page==0,on_click=set_result_page,args=(page-1,),width='content')
    position.caption(f'{page*2+1}–{min(page*2+2,len(ranked))} of {len(ranked)} · 2 papers at a time')
    nxt.button('Next',icon=':material/chevron_right:',disabled=(page+1)*2>=len(ranked),on_click=set_result_page,args=(page+1,),width='content')


def set_result_page(page):
    st.session_state.result_page=page


def current_reader_paper(prefer_catalog):
    reader_id=st.session_state.get('reader_id')
    catalog=st.session_state.get('reading_catalog',{})
    paper=catalog.get(reader_id)
    if paper is None:
        paper=next((p for p in st.session_state.get('papers',[]) if p['id']==reader_id),None)
    if paper is None:
        paper=st.session_state.get('saved_papers',{}).get(reader_id)
    if paper is None:
        paper=catalog.get(reader_id)
    return paper


def render_reading_tools(paper,ai_key,enabled,model,provider):
    if paper.get('content_scope') or paper.get('paper_type') in ('Background article','Source link'):
        st.info('Open the original source to explore this background reading. Paper learning tools use research abstracts.')
        return
    usable_abstract=not validate_paper_input(paper['title'],paper.get('abstract'))
    with st.container(horizontal=True):
        st.button('Knowledge Check',key='check_'+paper['id'],on_click=open_knowledge_check,args=(paper,))
        st.button('Background lessons',key='lessons_'+paper['id'],on_click=open_knowledge_check,args=(paper,True))
        guided_reading_button(paper)
    st.subheader('AI Guided Learning')
    if not usable_abstract:
        st.info('This record needs a usable abstract. Open Original source to read more.')
        return
    st.caption('Free reading guide · based on the abstract text')
    for prompt in ('What question are the authors investigating?', 'How did they study it?', 'Which result is actually stated?'):
        st.write('• '+prompt)
    render_ai_guidance(paper,ai_key,enabled,model,provider)


def reader_documents(paper=None):
    state=st.session_state
    origin=state.get('reader_origin','Papers')
    if origin=='Papers':
        records=[*state.get('papers',[]),*state.get('background_articles',[])]
        papers={item['id']:item for item in records}
    elif origin=='Combo reading':
        active=state.get('active_combo_id')
        combos=state.get('saved_combos',[])
        combo=combos[active] if isinstance(active,int) and 0<=active<len(combos) else {}
        catalog={item['id']:item for item in [*combo.get('papers',[]),*combo.get('articles',[])]}
        catalog.update(library_catalog())
        papers={identity:catalog[identity] for identity in combo.get('reading_ids',[]) if identity in catalog}
    else:
        papers=dict(library_catalog())
    if paper:
        papers[paper['id']]=paper
    return papers


def switch_reader_document():
    state=st.session_state
    current=current_reader_paper(True)
    papers=reader_documents(current)
    selected=state.reader_document
    if selected in papers:
        choose_reader(papers[selected],state.get('reader_origin','Papers'))


def page_reader(ai_key,enabled,model,provider):
    standalone = st.session_state.ui_step == 'Read paper'
    origin = st.session_state.get('reader_origin')
    from_library = standalone and origin == 'My Library'
    from_workspace = standalone and origin in ('Workspace', 'Workspace picker')
    from_map = standalone and origin == 'Combo reading'
    back_step = 'My Library' if from_library else 'Combo reading' if from_map else 'Papers'
    back_label = 'Back to Library' if from_library else 'Back to map' if from_map else 'Back to papers'
    paper = current_reader_paper(from_library or from_workspace)
    if standalone:
        with st.container(horizontal=True):
            if origin == 'Workspace picker':
                st.button('Back to Library', icon=':material/arrow_back:', on_click=return_to_picker, args=('Read paper',))
            if not from_workspace:
                st.button(back_label, icon=':material/arrow_back:', on_click=go, args=(back_step,))
            if origin == 'Workspace':
                st.button('Back to Workspace', icon=':material/arrow_back:', on_click=open_workspaces)
            st.button('Open from Library', on_click=open_workspace_picker, args=('Read paper',))
    else:
        st.button(back_label, icon=':material/arrow_back:', on_click=go, args=(back_step,))
    if paper is None:
        st.info('Choose a paper from your results or Folders.')
        return
    if standalone:
        papers=reader_documents(paper)
        if len(papers)>1:
            titles=[item['title'] for item in papers.values()]
            labels={identity:item['title']+(f' · Reading {index+1}' if titles.count(item['title'])>1 else '')
                    for index,(identity,item) in enumerate(papers.items())}
            st.session_state.reader_document=paper['id']
            st.selectbox('Paper',list(papers),format_func=labels.__getitem__,
                         key='reader_document',on_change=switch_reader_document)
    is_background = paper.get('paper_type') == 'Background article'
    st.subheader(paper['title'])
    from components.pdf_attachment import control
    control(paper,'reader_'+paper['id'])
    if from_workspace:
        workspace_paper_details(paper)
    else:
        st.caption(' · '.join(filter(None,[paper.get('publication_date'),paper.get('source_name')])))
    if is_background:
        st.caption('Text: Wikipedia contributors · CC BY-SA 4.0. Original page links to its authors and history.')
    workspace_tab,abstract_tab,help_tab,details_tab,source_tab=st.tabs(
        ['Workspace','Abstract','Read & Learn','Source details','Original page'],
        default='Read & Learn' if origin == 'Workspace' else 'Workspace')
    with workspace_tab:
        if paper.get('content_scope'):
            st.caption(paper['content_scope'])
        st.caption(('Read this background article, group items, connect notes, and draw.' if is_background else
            'Read the retrieved abstract, group saved items, connect notes, and draw. The full paper opens at its source.'))
        reading_workspace(paper,{},fixed_document=True)
    with abstract_tab:
        st.caption('Background article text; use research records for evidence.' if is_background else
            'Retrieved abstract only; the full paper has not been reviewed.')
        with st.container(height=330,border=True):
            st.write(paper.get('abstract') or 'Abstract unavailable. Open the original source to inspect the paper.')
    with help_tab:
        render_reading_tools(paper,ai_key,enabled,model,provider)
    with details_tab:
        with st.container(height=330,border=True):
            st.write('**Authors:** '+(', '.join(paper.get('authors') or []) or 'Unavailable'))
            st.write('**Record source:** '+((paper.get('provenance') or {}).get('source') or 'Unknown'))
            st.write('**Type:** '+(paper.get('paper_type') or 'Unknown'))
            st.caption('Originally retrieved: '+(paper.get('retrieved_at') or 'Unknown'))
            st.caption('Publication type does not establish peer review. Relevance is not a quality assessment.')
    original_url=safe_url(paper.get('paper_url'))
    free_text_url=safe_url(paper.get('oa_url'))
    with source_tab:
        source_url=free_text_url or original_url
        if source_url:
            st.caption('Some publishers block embedded previews. If the preview is blank, open the source in a new tab.')
            st.link_button('Open original in a new tab ↗',source_url)
            st.iframe(source_url,height=610)
        else:
            st.info('This source record did not provide a usable original-page link.')
    actions=st.columns(3)
    if original_url:
        actions[0].link_button('Original source ↗',original_url,width='stretch')
    if free_text_url:
        actions[1].link_button('Free text ↗',free_text_url,width='stretch')
    if not (from_library or from_workspace):
        save_actions(actions[2], paper, 'reader_save_' + paper['id'])


def guided_reading_button(paper):
    if paper.get('content_scope'):
        st.caption('Guided research reading requires a paper abstract, not a web snippet.')
        return
    if st.button('Guided reading', key='learn_'+paper['id']):
        st.session_state.selected_paper = paper
        try:
            load_retrieved_paper(paper,allow_missing=True)
        except ValueError:
            st.info('This record needs a longer abstract for guided reading. You can still open the original source.')
        else:
            st.session_state.pop('guided_picker', None)
            st.session_state.pop('manual_picker', None)
            st.session_state.guided_standalone = False
            st.session_state.guided_return=st.session_state.ui_step
            go('Guided reading')
            st.rerun()


PICKER_ACTIONS = {
    "Guided reading": "Guided reading",
    "Learning Assistant": "Learning assistant",
    "Notes": "Notes",
    "Read paper": "Read paper",
}


def open_workspace_picker(return_to, target="Read paper"):
    st.session_state.setdefault("picker_origins", {})[target] = return_to
    st.session_state.update(workspace_picker_return=return_to, picker_target=target,
                            picker_selection=[], workspace_query="", nav_panel_open=False)
    go("Workspace picker")


def activate_study_paper(target, index):
    state = st.session_state
    queue = state.study_queues[target]
    paper = queue["papers"][index]
    if target == "Guided reading":
        state.pop("manual_picker", None)
        load_retrieved_paper(paper,allow_missing=True)
        state.guided_picker = True
    if target == "Learning Assistant":
        state.assistant_picker = True
    queue["index"] = index
    go(target)


def return_to_picker(target):
    state = st.session_state
    if state.picker_target != target:
        origin = state.picker_origins[target]
        open_workspace_picker(origin, target)
        queue = state.get("study_queues", {}).get(target)
        if queue:
            state.picker_selection = [paper["id"] for paper in queue["papers"]]
    else:
        go("Workspace picker")


def study_navigation(target):
    queue = st.session_state.study_queues[target]
    index = queue["index"]
    with st.container(horizontal=True, vertical_alignment="center"):
        st.button("Back to Library", icon=':material/arrow_back:', on_click=return_to_picker, args=(target,))
        if len(queue["papers"]) > 1:
            st.button("Previous", icon=':material/chevron_left:', disabled=index == 0,
                      on_click=activate_study_paper, args=(target, index - 1))
            st.caption(f"Paper {index + 1} of {len(queue['papers'])}")
            st.button("Next", icon=':material/chevron_right:', disabled=index == len(queue["papers"]) - 1,
                      on_click=activate_study_paper, args=(target, index + 1))


def pick_study_paper(paper_id, widget):
    selection = st.session_state.picker_selection
    if st.session_state[widget]:
        selection.append(paper_id)
    else:
        selection.remove(paper_id)


def workspace_paper_details(paper):
    details = [', '.join(paper.get('authors') or []), paper.get('source_name'), paper.get('publication_date'),
               (paper.get('provenance') or {}).get('source')]
    if metadata := ' · '.join(dict.fromkeys(value for value in details if value)):
        st.caption(metadata)
    st.caption(st.session_state.reading_status.get(paper['id'], 'To Read'))


def page_workspaces():
    from screens.workspaces import render
    render()


def open_manual_from_picker():
    open_manual_reader()
    st.session_state.manual_picker = True


def page_workspace_picker():
    state = st.session_state
    target = state.picker_target
    action = PICKER_ACTIONS[target]
    multiple = target in ("Guided reading", "Learning Assistant")
    st.header("Choose papers" if multiple else "Choose a paper")
    st.button("Back", icon=':material/arrow_back:', on_click=go, args=(state.workspace_picker_return,))
    if target == "Guided reading":
        st.button("Paste abstract", on_click=open_manual_from_picker)
    papers = library_catalog()
    if not papers:
        st.info("Your folders have no saved papers yet.")
        st.button("Search topics", on_click=go, args=("Question",))
        return
    query = st.text_input("Search saved papers", key="workspace_query").strip().casefold()
    selected = [key for key in state.picker_selection if key in papers]
    state.picker_selection = selected

    if multiple:
        st.caption(f"{len(selected)} selected for learning")
        if st.button("Start Learning" if len(selected) > 1 else action,
                     key="start_learning", type="primary", disabled=not selected):
            state.setdefault("study_queues", {})[target] = {"papers": [papers[key] for key in selected]}
            activate_study_paper(target, 0)
            st.rerun()

    matches = [paper for paper in papers.values() if query in ' '.join([
        paper['title'], ' '.join(paper.get('authors') or []), paper.get('source_name') or '',
    ]).casefold()]
    if not matches:
        st.info("No saved papers match your search.")
    for paper in matches:
        paper_id = paper["id"]
        if multiple:
            usable = paper.get("paper_type") not in ("Background article", "Source link", "Web article", "Official guidance", "University article")
            widget = "study_select_" + paper_id
            state[widget] = paper_id in selected
            st.checkbox(paper["title"], key=widget, disabled=not usable,
                        on_change=pick_study_paper, args=(paper_id, widget))
            if not usable:
                st.caption("Requires a research record with a usable abstract.")
        else:
            with st.container(horizontal=True, vertical_alignment="center"):
                st.text(paper["title"])
                if st.button(action, key="workspace_pick_" + paper_id, help=paper["title"]):
                    if target == "Read paper":
                        choose_reader(paper, "Workspace picker")
                    else:
                        state.setdefault("paper_tools", {})[target] = (paper, "Workspace picker")
                        go(target)
                    st.rerun()


def render_ai_guidance(paper, ai_key, enabled, model, provider):
    if paper.get('content_scope'):
        st.caption('This is a web search snippet. Open the original page; research-abstract explanations are unavailable for snippets.')
        return
    configs = coach_configs()
    team_ai_ready = any(config.free_plan_confirmed for config in configs)
    if not paper.get('abstract'):
        st.info('An abstract is needed before we can explain it.')
    elif not enabled:
        st.caption('Enable live AI guidance in Settings to request an explanation.')
    elif not team_ai_ready and not ai_key:
        st.caption('Connect a provider in Settings to request an explanation.')
    elif st.button('Explain simply',key='explain_'+paper['id']):
        if team_ai_ready:
            try:
                with st.spinner(''):
                    generated=generate_explanations(paper['title'],paper['abstract'],configs,
                        session_usage=st.session_state.setdefault('coach_usage',{}))
                if generated.pack:
                    st.session_state.setdefault('abstract_help_by_paper', {})[paper['id']]={'source':'learning_coach','result':generated.pack}
                else:
                    st.warning(generated.fair_use_notice or next((attempt.message for attempt in reversed(generated.attempts)), 'Learning Coach is unavailable.'))
            except ValueError as exc:
                st.warning(str(exc))
        else:
            try:
                if not reserve_demo_ai_call(provider):
                    st.warning('Hugging Face demo limit reached for this session. The free reading guide is available above.')
                else:
                    with st.spinner(''):
                        result=explain_abstract(paper,st.session_state.get('topic',''),ai_key,model,provider)
                    st.session_state.setdefault('abstract_help_by_paper', {})[paper['id']]={'source':provider,'result':result}
            except AIUnavailable as exc:
                st.warning(str(exc))
    help_result=st.session_state.get('abstract_help_by_paper', {}).get(paper['id'])
    if help_result:
        with st.container(height=330,border=True):
            if help_result.get('source')=='learning_coach':
                for name,title in CARD_TITLES.items():
                    card=help_result['result'][name]
                    st.write('**'+title+'**')
                    st.write(card['explanation'])
                    if card['supporting_excerpt']:
                        st.caption('From abstract: '+card['supporting_excerpt'])
            else:
                st.write(help_result['result']['orientation'])
                st.caption('AI explanation based on the retrieved abstract. Check the original source.')
                st.text(help_result['result']['evidence_quote'])
                st.write(help_result['result']['reading_tip'])


def open_guided():
    st.session_state.nav_panel_open = False
    go("Guided reading")


def open_tool(target):
    if target == 'Learning Assistant':
        resume_guided_assistant()
        return
    state = st.session_state
    origin = state.ui_step
    if origin == "Workspace picker":
        origin = state.workspace_picker_return
    state.nav_panel_open = False
    if origin == target:
        go(target)
        return
    if origin in ("Notes", "Learning Assistant"):
        previous = state.get("paper_tools", {}).get(origin)
        from_queue = origin == "Learning Assistant" and state.get("assistant_picker")
        if not from_queue and previous and previous[1] == target:
            go(target)
            return
    if target == "Guided reading":
        state.guided_standalone = True
        go(target)
        return
    if origin in ("Read paper","Combo reading"):
        paper = current_reader_paper(True)
    elif origin == "Guided reading":
        active = state.get("paper_reader", {}).get("paper")
        paper = asdict(active) if active else None
    elif origin == "Learning Assistant":
        paper = current_tool_paper()
    elif origin == "Notes":
        note = state.get("paper_tools", {}).get("Notes")
        paper = note[0] if note else None
    else:
        paper = None
    if paper:
        state.setdefault("paper_tools", {})[target] = (paper, origin)
        if target == 'Notes':
            state.notes_section='My Notes'
        if target == "Learning Assistant":
            state.assistant_picker = False
        go(target)
    elif target == "Notes":
        go(target)
    else:
        open_workspace_picker(origin, target)


def current_tool_paper():
    state = st.session_state
    if state.get("assistant_picker"):
        queue = state.study_queues["Learning Assistant"]
        return queue["papers"][queue["index"]]
    return state.paper_tools["Learning Assistant"][0]


def paper_tool_heading(step, paper):
    state = st.session_state
    if step == "Learning Assistant" and state.get("assistant_picker"):
        study_navigation(step)
    else:
        origin = state.paper_tools[step][1]
        if origin == "Workspace picker":
            st.button("Back to Library", icon=':material/arrow_back:', on_click=return_to_picker, args=(step,))
        else:
            st.button("Back", icon=':material/arrow_back:', on_click=go, args=(origin,))
    st.button("Open from Library", icon=':material/folder_open:', on_click=open_workspace_picker, args=(step, step))
    st.subheader(paper["title"])
    workspace_paper_details(paper)
    if paper.get("doi"):
        st.caption(f"DOI · {paper['doi']}")


def page_notes():
    st.title("Notes")
    section = st.radio("Notes section", ("My Notes", "Research Matrix"), horizontal=True,
                       label_visibility="collapsed", key="notes_section")
    if section == "Research Matrix":
        render_research_matrix()
        return
    note = st.session_state.get("paper_tools", {}).get("Notes")
    if note is None:
        st.button("Open from Library", icon=':material/folder_open:', on_click=open_workspace_picker, args=("Notes", "Notes"))
        return
    paper = note[0]
    paper_tool_heading("Notes", paper)
    reading_workspace(paper, {},fixed_document=True)


def resume_guided_assistant():
    """Keep old assistant links working inside the shared paper reader."""
    from screens.paper_reader import _use_lookup_match, select_tool
    state=st.session_state
    paper=None
    if state.get('assistant_picker'):
        queue=state.get('study_queues',{}).get('Learning Assistant',{})
        papers=queue.get('papers',[])
        index=queue.get('index',0)
        if 0 <= index < len(papers):
            paper=papers[index]
    if paper is None:
        previous=state.get('paper_tools',{}).get('Learning Assistant')
        paper=previous[0] if previous else None
    if paper:
        _use_lookup_match(paper)
    select_tool('assistant')
    state.guided_standalone=True
    state.nav_panel_open=False
    state.ui_step='Guided reading'



def open_guided_saved_choice():
    state=st.session_state
    choice=state.get('guided_saved_choice')
    paper=library_catalog().get(choice)
    state.guided_submitted_text=choice or ''
    state.guided_saved_choice=None
    if not paper:
        from screens.paper_reader import start_reader_lookup
        start_reader_lookup(state.get('guided_submitted_text',''))
        return
    from screens.paper_reader import _use_lookup_match,start_reader_lookup
    _use_lookup_match(paper)
    from services.library import set_status
    set_status(paper['id'],'Reading')


def page_guided_reading(ai_key, enabled, model, provider):
    from screens.paper_reader import render_journal_reader

    journal_header("Guided Reading", "Read closely, make connections, and put ideas into your own words.",
                   "Guided Reading", guided=True, search=False)
    if st.session_state.get("guided_picker"):
        study_navigation("Guided reading")
    toolbar=st.container(horizontal=True,gap='small',key='guided_toolbar')
    with toolbar:
        with st.popover('Recent readings',icon=':material/history:',width='content'):
            history=st.session_state.get('reading_history',{})
            if not history:
                st.caption('No recent readings yet.')
            for entry in sorted(history.values(),key=lambda item:item.get('opened',0),reverse=True):
                record=entry['record']
                if st.button(record['title'],key='recent_guided_'+record['id'],width='stretch'):
                    from screens.paper_reader import _use_lookup_match
                    _use_lookup_match(record)
                    st.rerun()
    papers=library_catalog()
    unread={key:paper for key,paper in papers.items() if key not in st.session_state.get("reading_history",{})}
    options=sorted(unread,key=lambda key:unread[key]['title'].casefold())
    st.selectbox('Choose a saved paper',options,index=None,
                 format_func=lambda key: unread[key]['title'] if key in unread else key,
                 placeholder='Paper title, link, abstract, or saved paper…',key='guided_saved_choice',
                 accept_new_options=True,
                 label_visibility='collapsed',on_change=open_guided_saved_choice)
    render_journal_reader(lambda record: render_ai_guidance(record, ai_key, enabled, model, provider))
    if st.session_state.get('guided_picker'):
        return
    if st.session_state.get("manual_picker"):
        toolbar.button("Back to Library", icon=':material/arrow_back:', on_click=return_to_picker, args=("Guided reading",))
    elif st.session_state.get('guided_standalone') or st.session_state.get('guided_return')=='My Library':
        toolbar.button('Back to Library', icon=':material/arrow_back:', on_click=go, args=('My Library',))
    elif st.session_state.get('reader_id'):
        from_map=st.session_state.get('reader_origin')=='Combo reading'
        toolbar.button('Back to map' if from_map else 'Back to paper', icon=':material/arrow_back:',
                  on_click=go, args=('Combo reading' if from_map else 'Read paper',))


def show_source_warnings(papers, *, details=False):
    first=papers[0] if papers else {}
    for notice in getattr(papers,'notices',first.get('search_notices',[])):
        st.warning(notice)
    excluded=[paper for paper in papers if is_retracted_or_notice(paper)]
    if excluded and details:
        st.subheader('Excluded retractions and notices')
        for paper in excluded:
            status='Retracted paper' if paper.get('is_retracted') is True else 'Retraction notice'
            st.warning(f"{status} · {paper['title']}")
    elif excluded:
        st.warning(f'{len(excluded)} retracted papers or notices were excluded. See Sources & transparency.')


def page_sources():
    st.header('Sources & transparency')
    papers=st.session_state.get('papers',[])
    sample_notice(papers)
    st.write('Titles, authors, dates and links come from scholarly source records. The app shows retrieved abstracts and leaves missing metadata unknown.')
    st.caption('Citation counts vary by provider and measure attention. Check the paper’s methods before relying on its findings.')
    if failure:=st.session_state.get('search_failure'):
        query,message=failure
        st.write(f'Latest search · {query}')
        st.error(message)
    if query:=st.session_state.get('searched_query'):
        st.write(f'Search details · {query}')
        if papers and papers[0].get('retrieved_at'):
            st.caption('Originally retrieved · '+papers[0]['retrieved_at'])
        providers=getattr(papers,'sources',papers[0].get('search_sources',[]) if papers else [])
        if providers:
            st.write('Providers that responded · '+', '.join(providers))
        if not papers:
            st.info('This search returned no paper records.')
        show_source_warnings(papers,details=True)
    elif not failure:
        st.info('Search for papers to see which providers responded, search warnings, and records excluded for retraction.')


def render():
    initialize_vault()
    if error:=st.session_state.get('vault_error'):
        st.error(error)
    # Keep search choices and board intentions across Library/reader navigation.
    for key in list(st.session_state):
        if key.startswith(('search_meaning_','custom_source_','study_document_')) or key in ('research_question','meaning_question','reader_document'):
            st.session_state[key]=st.session_state[key]
    # Keep editable values when Streamlit removes widgets on inactive steps.
    for key in ('question','query','plan_direction','year_filter','paper_goal','board_mode','map_view','map_topic','gemini_session_key','hf_session_key','ai_provider','ai_guidance_opt_in','use_local_ai','workspace_query','library_search','library_sort','library_unassigned'):
        if key in st.session_state:
            st.session_state[key]=st.session_state[key]
    st.session_state.setdefault('ui_step','Question')
    st.session_state.setdefault('nav_panel_open',False)
    st.html(Path(__file__).with_name("workspace.css"))
    from components.action_hints import render_action_hints
    render_action_hints()
    with st.container(key="journal_page"):
        ai_key, enabled, provider, model = sidebar()
        if not st.session_state.nav_panel_open:
            screen=re.sub(r'[^a-z0-9]+','_',st.session_state.ui_step.lower()).strip('_')
            with st.container(key='screen_'+screen):
                render_destination(ai_key, enabled, model, provider)
            if st.session_state.ui_step in ('Direction','Papers'):
                autosave_research()


def render_destination(ai_key, enabled, model, provider):
    step = st.session_state.ui_step
    if step=='Question' or (step=='Direction' and 'discovery_plan' not in st.session_state):
        journal_header('Discover','Start with a question. Build connections. Find papers.','Discover',search=False)
        with st.container(key='discover_entry'):
            page_question(ai_key,enabled,model,provider)
        if 'discovery_plan' in st.session_state:
            st.button('Edit map', key='rail_Direction', type='tertiary', on_click=go, args=('Direction',))
        if st.session_state.get('papers'):
            st.button('View papers', key='rail_Papers', type='tertiary', on_click=go, args=('Papers',))
        searches=st.session_state.get('saved_combos',[])
        if st.session_state.get('last_discovery') or searches:
            with st.container(key='discover_history'):
                with st.expander('Previous research'):
                    if st.session_state.get('last_discovery'):
                        st.button('Resume last unfinished map',on_click=resume_last_discovery)
                    if searches:
                        st.button('My Library',key='saved_searches',on_click=open_library)
    elif step=='Direction' and 'discovery_plan' in st.session_state:
        page_direction(secret('OPENALEX_API_KEY'),ai_key,enabled,model,provider)
    elif step=='Papers' and (st.session_state.get('papers') or st.session_state.get('background_articles')):
        if 'discovery_plan' in st.session_state:
            st.button('Edit map', icon=':material/arrow_back:', key='rail_Direction', type='tertiary', on_click=go,args=('Direction',))
        else:
            st.button('Search topics', icon=':material/search:', type='tertiary', on_click=go, args=('Question',))
        page_papers(ai_key,enabled,model,provider)
    elif step=='Read paper':
        page_reader(ai_key,enabled,model,provider)
    elif step in ('Workspaces', 'Learning Workspace'):
        page_workspaces()
    elif step=='Workspace picker':
        page_workspace_picker()
    elif step=='Knowledge check':
        from screens.knowledge_check import render_knowledge_check
        paper = st.session_state.get('knowledge_check_paper')
        origin = st.session_state.get("knowledge_return")
        if origin:
            st.button("Back to paper" if origin == "Read paper" else "Back", icon=':material/arrow_back:',
                      on_click=go, args=(origin,))
        render_knowledge_check(paper, lessons_only=st.session_state.get('knowledge_lessons_only', False))
    elif step=='Guided reading':
        page_guided_reading(ai_key,enabled,model,provider)
    elif step == "Notes":
        go("Workspaces")
        st.rerun()
    elif step == "Learning Assistant":
        resume_guided_assistant()
        st.rerun()
    elif step=='Combo reading':
        page_combo_reading(ai_key,enabled,model,provider)
    elif step=='Vault':
        page_vault()
    elif step in ('My Library','Saved'):
        with st.container(key="library_page", gap="small"):
            render_library(go, open_guided)
    elif step=='Sources':
        go('Workspaces')
        st.rerun()
    else:
        st.session_state.ui_step='Question'
        st.rerun()


@st.cache_data(ttl=900,show_spinner=False,max_entries=40)
def retrieve_web(query):
    from services.web_discovery import search_web
    try:
        return search_web(query),None
    except Exception:
        return [],'Web results unavailable right now. Paper and background searches remain available.'



def source_settings():
    from urllib.parse import urlparse
    st.caption('Included · no account required')
    for label,url in [('Crossref','https://www.crossref.org/'),('Europe PMC','https://europepmc.org/'),('Wikipedia','https://www.wikipedia.org/')]:
        st.link_button(label+' ↗',url)
    st.caption('Add up to 2 websites · free')
    for index in range(2):
        st.text_input(f'Website {index+1}',placeholder='example.edu',key=f'custom_source_{index}',on_change=persist_vault)
    st.caption('More than 2 websites: planned paid tier. No payments or subscriptions are enabled in this demo.')
    st.caption('Added websites narrow web discovery to those domains. Availability depends on web search access.')



def custom_source_domains():
    from services.source_preferences import valid_domain
    return list(dict.fromkeys(domain for index in range(2)
        if (domain:=valid_domain(st.session_state.get(f'custom_source_{index}','')))))



def web_with_sources(query):
    domains=custom_source_domains()
    if not domains:
        return [],None
    return retrieve_web(query+' ('+' OR '.join('site:'+domain for domain in domains)+')')



def update_exact_search():
    st.session_state.query=st.session_state.exact_search_edit



def update_research_question():
    discard_review()
    plan=st.session_state.discovery_plan
    plan['question_locked']=True
    plan['question_edit_basis']=st.session_state.research_question
    plan['question_edit_topics']=list(st.session_state.get('selected_directions',[]))
    st.session_state.query=query_from_question(st.session_state.research_question)



@st.cache_data(ttl=15,show_spinner=False)
def local_ai_ready():
    from services.local_ai import available
    return available()


def retry_group_summaries():
    st.session_state.retry_topic_summary=True
    st.session_state.pop('grouping_signature',None)
    local_ai_ready.clear()


def search_diagnostics():
    plan=st.session_state.get('grouped_plan',{})
    st.caption(f"Retrieved records: {st.session_state.get('search_record_count',0)}")
    st.caption(plan.get('origin','No search yet.'))
    st.caption(f"Source search: {st.session_state.get('source_search_seconds',0)}s · Last summary batch: {st.session_state.get('summary_seconds',0)}s")
    if plan.get('ai_error'):
        st.caption(f"AI summary: {plan['ai_error']}")
    if st.session_state.get('web_search_notice'):
        st.caption(st.session_state.web_search_notice)
    for direction in plan.get('directions',[]):
        with st.expander(direction['label']):
            for source in direction.get('sources',[])[:5]:
                if url:=safe_url(source.get('url')):
                    st.link_button(source.get('title') or 'Source',url)
                else:
                    st.caption(source.get('title','Source'))


def load_more_summary_groups():
    st.session_state.topic_limit = st.session_state.get('topic_limit',3)+3
