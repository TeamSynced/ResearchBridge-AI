import streamlit as st
from streamlit.testing.v1 import AppTest

SOURCE="""
import streamlit as st
from screens.home import topic_partition
st.session_state.setdefault('topic','Fruit')
st.session_state.setdefault('use_local_ai',False)
st.session_state.setdefault('discovery_plan',{'directions':[{'label':label,'sources':[]} for label in ['Storage','Nutrition','Packaging']], 'sections':[{'id':'one','title':'Fruit','labels':['Storage','Nutrition','Packaging']}]})
topic_partition(st.session_state.discovery_plan)
"""


def test_independent_selection_and_connections_share_map(monkeypatch):
    import screens.home as home
    monkeypatch.setattr(home,'review_cards',lambda *args:[])
    def canvas(**kwargs):
        return st.session_state.get('test_map_event')
    monkeypatch.setattr('streamlit.components.v1.declare_component',lambda *args,**kwargs:canvas)
    app=AppTest.from_string(SOURCE).run()
    app.session_state['test_map_event']={'nonce':'one','edges':[],'selected':['Storage']}
    app.run()
    assert not app.exception
    assert app.session_state['selected_directions']==['Storage']
    assert 'storage' in app.session_state['query'].lower()
    assert app.session_state['concept_edges']==[]
    app.session_state['test_map_event']={'nonce':'two','edges':[['Nutrition','Packaging']],'selected':['Storage']}
    app.run()
    assert set(app.session_state['selected_directions'])=={'Storage','Nutrition','Packaging'}
    assert 'storage' in app.session_state['query'].lower()
    app.session_state['test_map_event']={'nonce':'three','edges':[['Nutrition','Packaging']],'selected':[]}
    app.run()
    assert set(app.session_state['selected_directions'])=={'Nutrition','Packaging'}
    assert not app.exception
