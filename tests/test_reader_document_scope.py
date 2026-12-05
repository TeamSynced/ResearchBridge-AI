from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.scholarly import crossref_record

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def test_results_reader_switches_unsaved_results_without_unrelated_library_papers():
    app=AppTest.from_file(APP).run()
    records=[crossref_record({'DOI':f'10.1234/scope{i}','title':[f'Reading {i}']}) for i in range(3)]
    for key,value in dict(ui_step='Read paper',reader_origin='Papers',reader_id=records[0]['id'],
        papers=records[:2],saved_papers={records[2]['id']:records[2]},
        reading_catalog={records[0]['id']:records[0]},searched_query='reading',query='reading',weights={}).items():
        app.session_state[key]=value
    app.run()
    assert app.selectbox(key='reader_document').options==[record['title'] for record in records[:2]]
    app.selectbox(key='reader_document').select(records[1]['id']).run()
    assert app.session_state['reader_id']==records[1]['id']
    assert app.button(key='check_'+records[1]['id'])
    next(button for button in app.button if button.label=='Back to papers').click().run()
    assert app.session_state['ui_step']=='Papers'
    assert not app.exception


def test_map_reader_switcher_excludes_papers_outside_map_reading_list():
    app=AppTest.from_file(APP).run()
    records=[crossref_record({'DOI':f'10.1234/map-scope{i}','title':[f'Map reading {i}']}) for i in range(3)]
    for key,value in dict(ui_step='Read paper',reader_origin='Combo reading',reader_id=records[0]['id'],
        active_combo_id=0,saved_papers={record['id']:record for record in records},
        saved_combos=[dict(name='Map',papers=records,reading_ids=[record['id'] for record in records[:2]])]).items():
        app.session_state[key]=value
    app.run()
    assert app.selectbox(key='reader_document').options==[record['title'] for record in records[:2]]
    app.selectbox(key='reader_document').select(records[1]['id']).run()
    assert app.session_state['reader_id']==records[1]['id']
    assert not app.exception
