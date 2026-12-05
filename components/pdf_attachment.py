"""One consistent PDF control shared by all paper surfaces."""
import streamlit as st
from services import pdf_attachments as pdfs
from services.vault_session import persist_vault


def uploaded(paper,key):
    upload=st.session_state.get(key)
    if upload is None:return
    try:
        metadata=pdfs.store(st.session_state.vault_id,paper,upload.getvalue(),upload.name)
        st.session_state.setdefault('pdf_attachments',{})[pdfs.paper_key(paper)]=metadata
        # Keep even a discovery-only paper in the Library once it has a private PDF.
        st.session_state.setdefault('saved_papers',{})[paper['id']]=paper
        persist_vault(fields=('pdf_attachments','saved_papers'))
    except ValueError as error:
        st.session_state['pdf_error_'+key]=str(error)


def open_pdf(paper):
    from screens.paper_reader import _use_lookup_match,select_tool
    _use_lookup_match(pdfs.apply(paper))
    select_tool('notes')
    st.session_state.ui_step='Guided reading'
    st.session_state.nav_panel_open=False


def control(paper,key,*,inline=False,label=None):
    metadata=pdfs.attachment(paper)
    if metadata and not inline:
        st.button('PDF',icon=':material/picture_as_pdf:',key='open_pdf_'+key,on_click=open_pdf,args=(paper,),help='Open attached PDF')
    with st.popover(label or ('✎' if metadata else 'Attach PDF'),icon=':material/attach_file:',
                    key='attachment_'+key,width='content'):
        if metadata:
            st.caption(metadata['name'])
        upload_key='upload_pdf_'+key
        st.file_uploader('Replace PDF' if metadata else 'Attach downloaded PDF',type=['pdf'],
            accept_multiple_files=False,key=upload_key,max_upload_size=25,
            on_change=uploaded,args=(paper,upload_key))
        if error:=st.session_state.pop('pdf_error_'+upload_key,None):st.error(error)
