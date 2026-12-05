from pathlib import Path
import streamlit as st
from services import library

drag=st.components.v2.component('search_set_drag',js=Path(__file__).with_suffix('.js').read_text())


def enable_set_drag(handles,indices):
    def dropped():
        event=st.session_state.search_set_drag.get('copy')
        if not isinstance(event,dict):
            return
        paper=handles.get(event.get('handle'))
        destination=event.get('destination')
        if paper and destination in indices:
            if library.copy_to_set(paper,destination):
                st.session_state.library_notice='Paper copied to search set.'
    drag(key='search_set_drag',data={'handles':handles,'indices':indices},on_copy_change=dropped)
