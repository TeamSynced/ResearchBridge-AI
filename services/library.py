"""Organization of saved Vault records by paper ID."""
from uuid import uuid4

import streamlit as st

from services.vault_session import persist_vault


STATUSES = ("To Read", "Reading", "Finished")


def catalog():
    papers = {key:item["record"] for key,item in st.session_state.get("reading_history",{}).items() if item.get("record")}
    for key,record in st.session_state.saved_papers.items():
        previous=papers.get(key,{})
        papers[key]={**previous,**record}
        if not record.get('abstract') and previous.get('abstract'):
            papers[key]['abstract']=previous['abstract']
            papers[key]['content_scope']=previous.get('content_scope')
    for search in st.session_state.saved_combos:
        members = set(search.get("reading_ids", []))
        for paper in [*search.get("papers", []), *search.get("articles", [])]:
            if paper["id"] in members:
                papers.setdefault(paper["id"], paper)
    # Different source providers may assign different IDs to the same DOI.
    from services.papers import doi_url
    candidates=list(st.session_state.get('reading_catalog',{}).values())+[item.get('record',{}) for item in st.session_state.get('reading_history',{}).values()]
    for key,paper in papers.items():
        identifier=doi_url(paper.get('doi'))
        if not identifier:continue
        same=[item for item in candidates if doi_url(item.get('doi'))==identifier and item.get('abstract')]
        if same:
            best=max(same,key=lambda item:len(item['abstract']))
            if len(best['abstract'])>len(paper.get('abstract') or ''):
                papers[key]={**paper,'abstract':best['abstract'],'content_scope':best.get('content_scope')}
    return papers


def copy_to_set(paper_id,index):
    validate_papers([paper_id])
    combos=st.session_state.saved_combos
    if not isinstance(index,int) or not 0<=index<len(combos):
        raise ValueError('Choose an existing search set.')
    paper=catalog()[paper_id]
    st.session_state.saved_papers.setdefault(paper_id,paper)
    ids=combos[index].setdefault('reading_ids',[])
    if paper_id not in ids:
        ids.append(paper_id)
    return persist_vault(fields=('saved_combos','saved_papers'))


def remove_from_set(paper_id,index):
    combos=st.session_state.saved_combos
    if not isinstance(index,int) or not 0<=index<len(combos):
        raise ValueError('Choose an existing search set.')
    # Removing a card from a pile must not delete the Library copy.
    paper=catalog().get(paper_id)
    if paper:
        st.session_state.saved_papers.setdefault(paper_id,paper)
    combos[index]['reading_ids']=[identity for identity in combos[index].get('reading_ids',[]) if identity!=paper_id]
    return persist_vault(fields=('saved_combos','saved_papers'))


def rename_search_set(index):
    name=st.session_state.get(f'set_name_{index}','').strip()[:75]
    if name:
        st.session_state.saved_combos[index].update(name=name,permanent=True)
        if persist_vault(fields=('saved_combos',)):
            st.session_state.set_menu_revision=st.session_state.get('set_menu_revision',0)+1
            st.session_state.library_display='Sets'
            folder_id=st.session_state.saved_combos[index].get('folder_id')
            open_library(folder_id if folder_id in st.session_state.folders else 'folders_home')


def keep_search_set(index):
    st.session_state.saved_combos[index]['permanent']=True
    if persist_vault(fields=('saved_combos',)):
        st.session_state.set_menu_revision=st.session_state.get('set_menu_revision',0)+1
        st.session_state.library_display='Sets'
        open_library('all')


def move_search_set(index,folder_id):
    if folder_id not in st.session_state.folders:
        raise ValueError('Choose an existing folder.')
    st.session_state.saved_combos[index]['folder_id']=folder_id
    if persist_vault(fields=('saved_combos',)):
        open_library(folder_id)


def open_search_set(index):
    if not st.session_state.saved_combos[index].get('reading_ids'):
        from screens.home import edit_combo
        edit_combo(index)
        return
    st.session_state.update(active_combo_id=index,ui_step='Combo reading',nav_panel_open=False)
    persist_vault(fields=('active_combo_id',))


def delete_search_set(index):
    combo=st.session_state.saved_combos[index]
    available=catalog()
    for identity in combo.get('reading_ids',[]):
        if identity in available:
            st.session_state.saved_papers.setdefault(identity,available[identity])
    st.session_state.saved_combos.pop(index)
    active=st.session_state.get('active_combo_id')
    st.session_state.deleted_combo={'index':index,'combo':combo,'was_active':active==index}
    if isinstance(active,int):
        st.session_state.active_combo_id=None if active==index else active-1 if active>index else active
    persist_vault(fields=('saved_combos','active_combo_id','saved_papers'))


def undo_deleted_set():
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
    if persist_vault(fields=('saved_combos','active_combo_id')):
        st.session_state.pop('deleted_combo',None)


def validate_papers(ids):
    if not set(ids).issubset(catalog()):
        raise ValueError("A selected paper is no longer in your folders.")


def save_folder(name, description, ids=(), folder_id=None):
    name = name.strip()
    folders = st.session_state.folders
    if not name or len(name) > 80:
        raise ValueError("Enter a folder name of 1 to 80 characters.")
    if any(key != folder_id and f["name"].casefold() == name.casefold() for key, f in folders.items()):
        raise ValueError("A folder with that name already exists.")
    if folder_id is not None and folder_id not in folders:
        raise ValueError("That folder is no longer available.")
    validate_papers(ids)
    folder_id = folder_id or uuid4().hex
    folders[folder_id] = {"name": name, "description": description.strip()}
    st.session_state.paper_folders.update(dict.fromkeys(ids, folder_id))
    return folder_id if persist_vault(fields=("folders", "paper_folders")) else None


def move_papers(ids, folder_id):
    validate_papers(ids)
    if folder_id is not None and folder_id not in st.session_state.folders:
        raise ValueError("Choose an existing folder.")
    for paper_id in ids:
        if folder_id is None:
            st.session_state.paper_folders.pop(paper_id, None)
        else:
            st.session_state.paper_folders[paper_id] = folder_id
    return persist_vault(fields=("paper_folders",))


def delete_folder(folder_id):
    del st.session_state.folders[folder_id]
    st.session_state.paper_folders = {
        key: value for key, value in st.session_state.paper_folders.items() if value != folder_id
    }
    for combo in st.session_state.saved_combos:
        if combo.get('folder_id')==folder_id:
            combo.pop('folder_id',None)
    return persist_vault(fields=("folders", "paper_folders",'saved_combos'))


def set_status(paper_id, status):
    validate_papers([paper_id])
    if status not in STATUSES:
        raise ValueError("Choose a reading status.")
    st.session_state.reading_status[paper_id] = status
    return persist_vault(fields=("reading_status",))


def open_library(view="all", paper_id=None, *, selected=None):
    if selected is None:
        selected = [paper_id] if paper_id else []
    st.session_state.update(ui_step="My Library", library_location=view,
                            library_selection=list(selected),
                            library_preview=paper_id, nav_panel_open=False)
    st.session_state.pop("library_search", None)
    st.session_state.pop("library_unassigned", None)
