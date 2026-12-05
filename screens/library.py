"""The student's folder-based Library workspace."""
from collections import Counter
from hashlib import sha256
from html import escape
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

from screens.journal import journal_header
from screens.discovery_workspace import choose_reader
from screens.paper_reader import load_retrieved_paper, open_manual_reader
from services import library
from services.papers import doi_url, safe_url


def finish(message, location=None, paper_id=None, *, selected=None):
    if location is not None:
        library.open_library(location, paper_id, selected=selected)
    st.session_state.library_notice = message
    st.rerun()


def folder_form(key, ids=(), folder_id=None):
    folder = st.session_state.folders.get(folder_id, {})
    with st.form(key):
        name = st.text_input("Folder name", value=folder.get("name", ""), max_chars=80)
        description = st.text_area("Description (optional)", value=folder.get("description", ""))
        if st.form_submit_button("Save changes" if folder_id else "Create folder"):
            try:
                saved = library.save_folder(name, description, ids, folder_id)
            except ValueError as error:
                st.error(str(error))
            else:
                if saved:
                    if folder_id:
                        finish("Folder updated.")
                    finish("Folder created.", saved, selected=ids)
                st.error(st.session_state.vault_error)


def library_sidebar():
    state = st.session_state
    active = state.get("library_location", "all") if state.ui_step == "My Library" and not state.nav_panel_open else None
    for location, label in [("all", "All Papers"), ("to_read", "To Read")]:
        st.button(label, key="nav_" + location, type="primary" if active == location and state.get('library_display','List')=='List' else "tertiary",
                  on_click=library.open_library, args=(location,), width="stretch")
    st.button('Folders',icon=':material/folder_open:',key='nav_folders',width='stretch',
              type='primary' if active=='folders_home' or active in state.folders else 'tertiary',
              on_click=show_collection,args=('Sets',))


def toggle_selection(paper_id, widget):
    selected = st.session_state.library_selection
    if st.session_state[widget] and paper_id not in selected:
        selected.append(paper_id)
    elif not st.session_state[widget] and paper_id in selected:
        selected.remove(paper_id)


def bulk_toolbar(selected):
    state = st.session_state
    with st.container(horizontal=True, vertical_alignment="center", gap="small", key="library_toolbar"):
        st.write(f"{len(selected)} selected")
        with st.popover("Move to Folder", disabled=not selected or not state.folders):
            names = {key: folder["name"] for key, folder in state.folders.items()}
            target = st.selectbox("Destination folder", list(names), format_func=names.__getitem__)
            if st.button("Move"):
                if library.move_papers(selected, target):
                    finish("Papers moved.", target, selected[0], selected=selected)
                st.error(state.vault_error)
        with st.popover("Organize selection", disabled=not selected):
            st.write("New folder with selection")
            folder_form("bulk_create", selected)
            if st.button("Remove from Folder", disabled=not any(i in state.paper_folders for i in selected)):
                if library.move_papers(selected, None):
                    finish("Papers removed from their folder.", "all")
                st.error(state.vault_error)
            if st.button("Clear selection", disabled=not selected):
                state.library_selection = []
                st.rerun()


def preview(paper):
    state = st.session_state
    paper_id = paper["id"]
    st.subheader(paper["title"])
    if paper.get("authors"):
        st.text(", ".join(paper["authors"]))
    metadata = [paper.get("source_name"), paper.get("publication_date"),
                (paper.get("provenance") or {}).get("source")]
    if any(metadata):
        st.caption(" · ".join(filter(None, metadata)))
    if paper.get("is_retracted"):
        st.warning("The source marks this paper as retracted.")
    with st.container(horizontal=True):
        if url := doi_url(paper.get("doi")):
            st.link_button("DOI", url, help=paper["doi"])
        if url := safe_url(paper.get("paper_url")):
            st.link_button("Original source", url)

    status = state.reading_status.get(paper_id, "To Read")
    widget = "status_" + paper_id
    def update_status():
        if library.set_status(paper_id, state[widget]):
            state.library_notice = "Reading status updated."
        else:
            state[widget] = state.reading_status.get(paper_id, "To Read")
    st.selectbox("Reading status", library.STATUSES, index=library.STATUSES.index(status),
                 key=widget, on_change=update_status)
    with st.container(horizontal=True):
        st.button("Read paper", icon=":material/menu_book:", key="workspace_open", type="primary",
                  on_click=choose_reader, args=(paper, "My Library"))
        if paper.get("paper_type") not in ("Background article", "Source link") and st.button(
            "Continue reading" if paper_id in state.get("reading_history",{}) else "Guided reading", key="library_guided", icon=":material/school:"
        ):
            try:
                load_retrieved_paper(paper,allow_missing=True)
            except ValueError as error:
                st.info(str(error))
            else:
                choose_reader(paper, "My Library")
                state.pop("guided_picker", None)
                state.pop("manual_picker", None)
                state.guided_standalone = False
                state.guided_return = 'My Library'
                state.ui_step = "Guided reading"
                st.rerun()

    st.markdown("**Abstract**")
    st.text(paper.get("abstract") or "The source did not supply an abstract.")


def feature_cards(papers, open_guided):
    state = st.session_state
    current = state.get("paper_reader", {}).get("paper")
    reading = next((p for p in papers.values() if state.reading_status.get(p["id"]) == "Reading"), None)
    with st.container(key='library_feature_row'):
        first, second, third = st.columns(3, gap="small")
    with first.container(key="feature_continue",border=True):
        st.subheader("Continue Reading")
        meta=current.title if current else reading['title'] if reading else ''
        st.html('<div class="feature-meta">'+escape(meta)+'</div>')
        if current:
            st.button("Continue guided reading", on_click=open_library_paper,
                      args=(state.get("reading_history",{}).get(current.id,{}).get("record") or {"id":current.id,"title":current.title,"abstract":current.abstract},))
        elif reading:
            st.button("Continue guided reading", on_click=open_library_paper, args=(reading,))
        else:
            st.button("To read", on_click=library.open_library, args=("to_read",))
    with second.container(key="feature_saved",border=True):
        st.subheader("Saved Papers")
        count = len(papers)
        st.html('<div class="feature-meta">'+str(count)+' saved paper'+('' if count==1 else 's')+'</div>')
        st.button("All papers", on_click=library.open_library, args=("collection",))
    with third.container(key="feature_guided",border=True):
        st.subheader("Guided Reading")
        st.html('<div class="feature-meta"></div>')
        st.button("Find a paper", key="manual_entry", on_click=open_guided,
                  help='Open a title, link, abstract, or saved paper')


def open_library_paper(paper):
    """One paper entry point for Library titles and resume actions."""
    from screens.paper_reader import _use_lookup_match
    _use_lookup_match(paper)
    st.session_state.guided_return='My Library'
    st.session_state.ui_step='Guided reading'
    library.set_status(st.session_state.reader_id,'Reading')


def paper_menu(paper):
    identity=paper['id']
    with st.popover('⋯',help='Paper actions'):
        status=st.session_state.reading_status.get(identity,'To Read')
        choice=st.selectbox('Reading status',library.STATUSES,
                            index=library.STATUSES.index(status),key='row_status_'+identity)
        if choice!=status:
            library.set_status(identity,choice)
        folders=st.session_state.folders
        if folders:
            destination=st.selectbox('Folder',[None,*folders],
                index=([None,*folders].index(st.session_state.paper_folders.get(identity))
                       if st.session_state.paper_folders.get(identity) in folders else 0),
                format_func=lambda key:folders[key]['name'] if key else 'Not in a folder',
                key='row_folder_'+identity)
            if destination!=st.session_state.paper_folders.get(identity):
                if library.move_papers([identity],destination):
                    st.rerun()
        if url:=safe_url(paper.get('oa_url') or paper.get('paper_url')):
            st.link_button('Original source',url)


def select_preview(paper_id):
    st.session_state.library_preview = paper_id
    if st.session_state.get("library_location", "all") == "all":
        st.session_state.library_location = "collection"


def folder_heading(location, folder, count):
    with st.container(key="folder_heading", horizontal=True, vertical_alignment="center"):
        with st.container(width="stretch", gap=None):
            st.header(folder["name"], anchor=False)
            description = escape(folder.get("description") or "")
            st.html(f'<div class="folder-summary"><span class="paper-count">{count}</span>'
                    f'<span>{description}</span></div>')
        with st.popover('Add papers',icon=':material/add:',key='folder_add_'+location):
            available={key:paper for key,paper in library.catalog().items()
                       if st.session_state.paper_folders.get(key)!=location}
            if available:
                choices=sorted(available,key=lambda key:available[key]['title'].casefold())
                def paper_label(key):
                    assigned=st.session_state.paper_folders.get(key)
                    name=st.session_state.folders.get(assigned,{}).get('name')
                    return available[key]['title']+(' · '+name if name else '')
                selected=st.multiselect('Saved papers',choices,format_func=paper_label,
                    placeholder='Search your saved papers…',key='folder_add_choices_'+location)
                moved=any(st.session_state.paper_folders.get(key) for key in selected)
                if moved:
                    st.caption('Papers already in another folder will move here.')
                if st.button('Add',key='folder_add_submit_'+location,type='primary',disabled=not selected):
                    if library.move_papers(selected,location):
                        st.session_state.pop('folder_add_choices_'+location,None)
                        finish('Papers added.',location)
                    st.error(st.session_state.vault_error)
            else:
                st.caption('All saved papers are already here.' if library.catalog() else 'Save a paper to your Library first.')
        with st.popover("Folder actions"):
            folder_form("edit_" + location, folder_id=location)
            st.caption("Deleting this folder keeps its papers in All Papers.")
            confirmed = st.checkbox("Confirm folder deletion", key="confirm_" + location)
            if st.button("Delete folder", disabled=not confirmed):
                if library.delete_folder(location):
                    finish("Folder deleted. Its papers are in All Papers.", "all")
                st.error(st.session_state.vault_error)


def render_library(navigate, open_guided):
    state = st.session_state
    papers = library.catalog()
    location = state.get("library_location", "all")
    folder = state.folders.get(location)
    overview = location == "all"
    members = [
        key for key in papers
        if (not folder or state.paper_folders.get(key) == location)
        and (location != "to_read" or state.reading_status.get(key, "To Read") == "To Read")
    ]
    count = f"{len(members)} paper" + ("" if len(members) == 1 else "s")
    if folder:
        folder_heading(location, folder, count)
        from components.folder_recommendations import render as render_recommendations
        render_recommendations(location)
    else:
        title = {"all": "My Library", "new": "New Folder",'folders_home':'Folders',
                "to_read": "To Read"}.get(location, "Saved Papers")
        journal_header(title, '', title, search=location != "new", collection_heading=not overview)
    if location == "new":
        folder_form("sidebar_create")
        return
    if overview:
        feature_cards(papers, open_guided)
    elif not folder and location!='folders_home':
        st.button("Find a paper", key="manual_entry", on_click=open_guided)
    if notice := state.pop("library_notice", None):
        st.toast(notice)
    if state.get('deleted_combo'):
        st.button('Undo',icon=':material/undo:',key='undo_folder',on_click=library.undo_deleted_set)
    mode=state.get('library_display','Sets') if location=='folders_home' else 'List'
    with st.container(horizontal=True,gap='xxsmall',key='library_collection_tabs'):
        choices=[('My sets','Sets','collection_search_sets'),('My folders','Folders','collection_folders')] if location=='folders_home' else [('All','List','collection_all'),('Folders','Sets','collection_search_sets')]
        for text,value,key in choices:
            st.button(text,key=key,type='primary' if mode==value else 'tertiary',
                      on_click=show_collection,args=(value,))
    if location=='folders_home':
        if mode=='Folders':
            with st.container(key='library_folder_capsules',horizontal=True,gap='small'):
                if not state.folders:
                    st.caption('No folder')
                for identity,entry in sorted(state.folders.items(),key=lambda item:item[1]['name'].casefold()):
                    amount=sum(value==identity for value in state.paper_folders.values())+sum(combo.get('folder_id')==identity for combo in state.saved_combos)
                    st.button(f"{entry['name']} ({amount})",key='collection_folder_'+identity,type='tertiary',
                              on_click=library.open_library,args=(identity,))
                st.button('+',key='collection_add_folder',type='tertiary',help='New folder',
                          on_click=library.open_library,args=('new',))
            return
        if mode in ('Recent','Search sets','Sets'):
            render_search_sets(papers,set(members),unfiled=True)
            return
    if folder and any(combo.get('folder_id')==location for combo in state.saved_combos):
        render_search_sets(papers,set(papers),folder_id=location)
        if not members:
            return
    selected = [key for key in state.get("library_selection", []) if key in papers]
    state.library_selection = selected
    if overview:
        body = st.container(key="saved_collection", border=True)
    else:
        body = st.container(key="folder_collection")
    with body:
        if overview:
            with st.container(horizontal=True, vertical_alignment="center", key="collection_title"):
                st.header("All Papers")
                st.html(f'<span class="paper-count">{count}</span>')
        elif not folder:
            st.caption(count)
        if not members:
            st.info("Add papers using the button above." if folder else
                    "Papers marked To Read appear here." if location == "to_read" else
                    "Save papers from Discover to start your folders.")
            if folder or location == "to_read":
                st.button("All papers", on_click=library.open_library)
            else:
                st.button("Search topics", key="library_discover", on_click=navigate, args=("Question",))
            return
        listing = st.container()
        with listing.container(key="library_list", border=not overview):
            with st.container(horizontal=True, vertical_alignment="center", key="list_options"):
                if folder:
                    st.text_input("Search folder", key="library_search", placeholder="Search this folder…",
                                  icon=":material/search:", label_visibility="collapsed")
                order = st.selectbox("Sort papers", ["Added order", "Title A–Z", "Newest publication"],
                                     key="library_sort", width=176, label_visibility="collapsed")
                unassigned = (overview or location == "collection") and st.checkbox(
                    "Not in a folder", key="library_unassigned")
            search = state.get("library_search", "").strip().casefold()
            visible = [key for key in members if (not unassigned or key not in state.paper_folders)
                       and search in " ".join([papers[key]["title"], *(papers[key].get("authors") or []),
                           papers[key].get("source_name") or ""]).casefold()]
            if order == "Title A–Z":
                visible.sort(key=lambda key: papers[key]["title"].casefold())
            elif order == "Newest publication":
                visible.sort(key=lambda key: papers[key].get("publication_date") or "", reverse=True)
            handles = {}
            if not visible:
                st.info("No matching papers.")
            focus = state.get("library_preview")
            if focus not in visible:
                focus = visible[0] if visible else None
            for key in visible:
                paper = papers[key]
                handle = "paper_" + sha256(key.encode()).hexdigest()
                handles[handle] = key
                with st.container(key="librow_" + handle, horizontal=True, gap="small", vertical_alignment="center"):
                    with st.container(width="stretch", gap=None):
                        st.button(paper["title"], key=handle, width="stretch",
                                  type="tertiary",on_click=open_library_paper,args=(paper,))
                        status = state.reading_status.get(key, "To Read")
                        byline = " · ".join(filter(None, [", ".join(paper.get("authors") or []),
                                             paper.get("source_name"), paper.get("publication_date")]))
                        st.html(f'<div class="paper-byline"><span class="reading-status" '
                                f'data-status="{escape(status, quote=True)}">{escape(status)}</span>'
                                f'{escape(byline)}</div>')
                        if key in state.get('reading_history',{}):
                            st.button('Continue guided reading',key='resume_'+handle,type='tertiary',
                                      on_click=open_library_paper,args=(paper,))
                    from components.pdf_attachment import control
                    control(paper,'library_'+key)
                    paper_menu(paper)
    from components.library_drag import enable_drag
    enable_drag(handles, [])


def show_collection(mode):
    st.session_state.library_display=mode
    if mode=='List':
        st.session_state.library_sort='Title A–Z'
    library.open_library('all' if mode=='List' else 'folders_home')


def render_search_sets(papers,allowed,permanent=None,unfiled=False,folder_id=None):
    from components.search_set_drag import enable_set_drag
    state=st.session_state
    combos=state.saved_combos
    indices=[i for i,combo in enumerate(combos) if permanent is None or combo.get('permanent',True)==permanent]
    if unfiled:
        indices=[i for i in indices if combos[i].get('folder_id') not in state.folders]
    if folder_id is not None:
        indices=[i for i in indices if combos[i].get('folder_id')==folder_id]
    indices.sort(key=lambda i:combos[i].get('created_at',''),reverse=True)
    if not indices:
        if permanent is not True:
            st.caption('No sets yet')
        return
    handles={}
    search=state.get('library_search','').strip().casefold()
    with st.container(horizontal=True,gap='small',key='search_sets_board'):
        for index in indices:
            combo=combos[index]
            with st.container(width=290,border=True,key=f'setlane_{index}'):
                ids=[identity for identity in dict.fromkeys(combo.get('reading_ids',[])) if identity in papers and identity in allowed
                     and search in papers[identity]['title'].casefold()]
                with st.container(horizontal=True,gap='xxsmall',key=f'set_heading_{index}'):
                    st.button(combo['name'],key=f'open_set_{index}',type='tertiary',on_click=library.open_search_set,args=(index,))
                    with st.popover('⋯',key=f"set_menu_{index}_{state.get('set_menu_revision',0)}",width='content'):
                        st.text_input('Set name',value=combo['name'],key=f'set_name_{index}',max_chars=75)
                        st.button('Rename',key=f'rename_set_{index}',on_click=library.rename_search_set,args=(index,))
                        if state.folders:
                            names={identity:folder['name'] for identity,folder in state.folders.items()}
                            destination=st.selectbox('Move to folder',list(names),format_func=names.__getitem__,key=f'set_destination_{index}')
                            st.button('Move',key=f'move_set_{index}',on_click=library.move_search_set,args=(index,destination))
                        else:
                            st.button('New folder',key=f'new_folder_for_set_{index}',on_click=library.open_library,args=('new',))
                        st.button('Delete set',key=f'delete_set_{index}',on_click=library.delete_search_set,args=(index,))
                if combo.get('created_at'):
                    try:
                        moment=datetime.fromisoformat(combo['created_at']).astimezone(ZoneInfo('Asia/Kuala_Lumpur'))
                        st.caption(moment.strftime('%d %b · %H:%M'))
                    except (ValueError,TypeError):
                        pass
                st.caption(f'{len(ids)} paper'+('' if len(ids)==1 else 's'))
                for identity in ids:
                    paper=papers[identity]
                    handle=f'setcard_{index}_'+sha256(identity.encode()).hexdigest()
                    handles[handle]=identity
                    with st.container(border=True,key=handle,gap='xxsmall'):
                        st.button('×',type='tertiary',key=handle+'_remove',width='content',
                                  on_click=library.remove_from_set,args=(identity,index),help='Remove from this set')
                        st.button(paper['title'],key=handle+'_open',type='tertiary',on_click=open_library_paper,args=(paper,))
                        from components.pdf_attachment import control
                        control(paper,'set_'+str(index)+'_'+identity)
                if not ids:
                    st.caption('No saved papers')
    enable_set_drag(handles,list(range(len(combos))))
