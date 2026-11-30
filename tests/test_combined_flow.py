from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.discovery_ai import guided_plan
from services.demo_map import demo_papers

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def seed(app):
    plan=guided_plan('banana safety')
    for key,value in dict(ui_step='Direction',topic='banana safety',query='banana safety',discovery_plan=plan,
        selected_directions=[],concept_edges=[],papers=demo_papers(),weights={},searched_query='banana safety',searched_year='Any year').items():
        app.session_state[key]=value
    app.run()


def test_connection_edit_survives_organization_and_library_navigation():
    app=AppTest.from_file(APP).run();seed(app)
    edges=[['Food safety','Shelf life']]
    app.session_state['concept_canvas']={'edges':edges,'nonce':1};app.run()
    app.text_input(key='research_question').input('How does refrigeration affect banana spoilage?').run()
    query=app.session_state['query']
    app.session_state['concept_canvas']={'edges':edges,'sections':[{'id':'merged','title':'Combined','labels':[d['label'] for d in app.session_state['discovery_plan']['directions']]}],'nonce':2}
    app.run();assert app.session_state['query']==query
    app.sidebar.button(key='rail_My Library').click().run()
    app.session_state['ui_step']='Direction';app.run()
    assert app.text_input(key='research_question').value=='How does refrigeration affect banana spoilage?'
    assert not app.exception


def test_saved_search_restores_board_links():
    app=AppTest.from_file(APP).run();seed(app)
    edges=[['Food safety','Shelf life']]
    app.session_state['concept_canvas']={'edges':edges,'nonce':1};app.run()
    app.button(key='save_combo').click().run()
    assert app.session_state['saved_combos'][0]['concept_edges']==edges
    token=app.query_params['vault']
    restored=AppTest.from_file(APP);restored.query_params['vault']=token;restored.run()
    assert not restored.exception
    assert restored.session_state['concept_edges']==edges
