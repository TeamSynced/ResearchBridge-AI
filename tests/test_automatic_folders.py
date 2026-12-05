from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record
from services.vault_store import load_vault

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def test_research_autosaves_updates_same_set_and_rename_keeps_it(submit_topic):
    app=AppTest.from_file(APP).run()
    paper=base_record('fruit','Storage temperatures and fruit freshness','Fixture')
    submit_topic(app,'fruit storage',[paper])
    app.button(key='build_topic_map').click().run()
    assert not any(button.key=='save_combo' for button in app.button)
    assert len(app.session_state['saved_combos'])==1
    original=app.session_state['saved_combos'][0]
    identity=original['id']
    assert original['permanent'] is False
    assert original['created_at']
    app.session_state['research_question']='How do storage temperatures affect fruit?'
    app.session_state['query']='storage temperatures fruit'
    app.run()
    assert len(app.session_state['saved_combos'])==1
    assert app.session_state['saved_combos'][0]['id']==identity
    token=app.query_params['vault']
    assert load_vault(token)['saved_combos'][0]['research_question']=='How do storage temperatures affect fruit?'
    app.sidebar.button(key='rail_My Library').click().run()
    app.button(key='collection_search_sets').click().run()
    assert app.button(key='open_set_0')
    app.text_input(key='set_name_0').input('My fruit project')
    app.button(key='rename_set_0').click().run()
    assert app.session_state['saved_combos'][0]['permanent'] is True
    app.button(key='collection_folders').click().run()
    assert not any(button.key=='open_set_0' for button in app.button)
    app.button(key='collection_search_sets').click().run()
    assert app.button(key='open_set_0').label=='My fruit project'
    assert load_vault(token)['saved_combos'][0]['permanent'] is True
    assert not app.exception
