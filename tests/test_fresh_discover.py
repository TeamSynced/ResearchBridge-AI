from pathlib import Path
from streamlit.testing.v1 import AppTest

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def test_discover_starts_clean_and_keeps_library_and_saved_map():
    app=AppTest.from_file(APP).run()
    app.session_state['ui_step']='Direction'
    app.session_state['topic']='old topic'
    app.session_state['question']='old topic'
    app.session_state['submitted_topic']='old topic'
    app.session_state['query']='old topic'
    app.session_state['discovery_plan']={'directions':[
        {'label':'Storage','query':'storage'},{'label':'Water','query':'water'}]}
    app.session_state['concept_edges']=[['Storage','Water']]
    app.session_state['selected_directions']=['Storage','Water']
    app.session_state['research_question']='How does storage relate to water?'
    app.session_state['folders']={'folder':{'name':'My research'}}
    app.session_state['saved_papers']={'paper':{'id':'paper','title':'Saved paper'}}
    app.run()
    app.run()
    token=app.query_params['vault']
    saved=app.session_state['saved_combos']
    app.sidebar.button(key='rail_Question').click().run()
    assert not app.exception
    assert app.text_input(key='question').value==''
    assert app.session_state['ui_step']=='Question'
    assert 'discovery_plan' not in app.session_state
    assert app.session_state['saved_combos']==saved
    assert app.session_state['saved_papers']['paper']['title']=='Saved paper'
    assert app.session_state['folders']['folder']['name']=='My research'
    restored=AppTest.from_file(APP)
    restored.query_params['vault']=token
    restored.run()
    assert not restored.exception
    assert restored.session_state['ui_step']=='Question'
    assert restored.session_state['saved_combos']==saved
    next(b for b in app.button if b.label=='Resume last unfinished map').click().run()
    assert not app.exception
    assert app.session_state['concept_edges']==[['Storage','Water']]
    assert app.session_state['active_combo_id']==0
    from services.vault_store import load_vault
    assert load_vault(token)['active_combo_id']==0
    assert app.text_area(key='research_question').value=='How does storage relate to water?'


def test_discover_can_be_clicked_again_without_restoring_old_search():
    app=AppTest.from_file(APP).run()
    app.text_input(key='question').input('unfinished text').run()
    app.sidebar.button(key='rail_Question').click().run()
    app.sidebar.button(key='rail_Question').click().run()
    assert not app.exception
    assert app.text_input(key='question').value==''
