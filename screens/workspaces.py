"""Named comparison workspaces with a shared, passage-linked notes board."""
from copy import deepcopy
from time import time
from uuid import uuid4
import streamlit as st
from services.library import catalog
from services.vault_session import persist_vault
from components.reading_workspace import reading_workspace


def create_workspace():
    identity=uuid4().hex
    items=st.session_state.setdefault('workspaces',{})
    items[identity]={'name':'Workspace '+str(len(items)+1),'papers':[],'updated':time()}
    st.session_state.active_workspace=identity
    st.session_state.workspace_choice=identity
    persist_vault(fields=('workspaces',))


def update_workspace(identity):
    item=st.session_state.workspaces[identity]
    papers={paper['id']:paper for paper in item['papers']}
    papers.update(catalog())
    item['papers']=[deepcopy(papers[key]) for key in st.session_state['workspace_papers_'+identity]][:3]
    item['updated']=time()
    persist_vault(fields=('workspaces',))


def rename_workspace(identity):
    name=st.session_state['workspace_name_'+identity].strip()
    if name:
        st.session_state.workspaces[identity]['name']=name[:80]
        persist_vault(fields=('workspaces',))


def render():
    state=st.session_state
    items=state.setdefault('workspaces',{})
    legacy=state.get('paper_tools',{}).get('Notes')
    if legacy and not state.get('legacy_notes_workspace_imported'):
        paper=legacy[0]
        identity='paper-notes:'+paper['id']
        items.setdefault(identity,{'name':paper['title'][:80],'papers':[deepcopy(paper)],
                                  'legacy_notes_id':paper['id'],'updated':time()})
        state.legacy_notes_workspace_imported=True
        state.active_workspace=identity
        persist_vault(fields=('workspaces',))
    st.header('Workspace')
    with st.container(horizontal=True,vertical_alignment='bottom'):
        choices=sorted(items,key=lambda key:items[key].get('updated',0),reverse=True)
        if choices:
            active=state.get('active_workspace')
            state.setdefault('workspace_choice',active if active in items else choices[0])
            if state.workspace_choice not in items: state.workspace_choice=choices[0]
            identity=st.selectbox('Your workspaces',choices,format_func=lambda key:items[key]['name'],
                                  key='workspace_choice',width='stretch')
            state.active_workspace=identity
        st.button('New workspace',icon=':material/add:',key='new_comparison_workspace',on_click=create_workspace)
    if not items:
        st.caption('Create a workspace to compare papers and keep connected notes.')
        return
    item=items[identity]
    with st.container(horizontal=True,vertical_alignment='bottom'):
        state.setdefault('workspace_name_'+identity,item['name'])
        st.text_input('Name',key='workspace_name_'+identity,max_chars=80,
                      on_change=rename_workspace,args=(identity,),width=240)
        papers={paper['id']:paper for paper in item['papers']}
        papers.update(catalog())
        state.setdefault('workspace_papers_'+identity,[p['id'] for p in item['papers']])
        st.multiselect('Papers',sorted(papers,key=lambda key:papers[key]['title'].casefold()),
            key='workspace_papers_'+identity,format_func=lambda key:papers[key]['title'],
            max_selections=3,placeholder='Select up to three saved papers…',
            on_change=update_workspace,args=(identity,),width='stretch')
    if item['papers']:
        from services.pdf_attachments import apply as attached_record
        from components.pdf_attachment import control
        fresh=catalog()
        item['papers']=[attached_record({**paper,**fresh.get(paper['id'],{})}) for paper in item['papers']]
        with st.container(horizontal=True,gap='small'):
            for index,paper in enumerate(item['papers']):
                control(paper,'workspace_'+identity+'_'+paper['id'],inline=True,label='Paper '+str(index+1)+' PDF')
        attempted=state.setdefault('workspace_content_attempts',set())
        changed=False
        for index,paper in enumerate(item['papers']):
            if not paper.get('abstract') and paper['id'] not in attempted:
                attempted.add(paper['id'])
                from services.reading_content import resolve
                with st.spinner('Finding available paper text…'):
                    item['papers'][index]=resolve(paper)
                changed=True
        if changed: persist_vault(fields=('workspaces',))
        reading_workspace(item['papers'][0],{},fixed_document=True,
                          comparison_papers=item['papers'],workspace_id=identity,legacy_notes_id=item.get('legacy_notes_id'))
    else:
        st.caption('Select papers above to open the split view.')
    with st.popover('Earlier paper notes',icon=':material/history:',width='content'):
        available=catalog()
        if not available:
            st.caption('No saved papers yet.')
        for key,paper in sorted(available.items(),key=lambda pair:pair[1]['title'].casefold()):
            def restore_old(paper=paper,key=key):
                old_id='paper-notes:'+key
                items.setdefault(old_id,{'name':paper['title'][:80],'papers':[deepcopy(paper)],
                                         'legacy_notes_id':key,'updated':time()})
                state.active_workspace=old_id
                state.workspace_choice=old_id
                persist_vault(fields=('workspaces',))
            st.button(paper['title'],key='import_paper_notes_'+key,type='tertiary',on_click=restore_old)
    with st.expander('Research matrix'):
        from screens.research_matrix import render as render_matrix
        render_matrix()
