from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.scholarly import crossref_record
from services.vault_store import load_vault

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def test_saved_paper_moves_with_new_map_and_edit_returns_to_map(submit_topic):
    paper=crossref_record({'DOI':'10.1234/storage','title':['Storage temperature for fruit']})
    app=AppTest.from_file(APP).run()
    submit_topic(app,'fruit storage',[paper])
    app.button(key='build_topic_map').click().run()
    app.button(key='view_map_papers').click().run()
    app.button(key='reading_add_0').click().run()
    assert paper['id'] in app.session_state['saved_combos'][0]['reading_ids']
    app.button(key='rail_Direction').click().run()
    app.run()
    assert app.session_state['saved_combos'][0]['reading_ids']==[paper['id']]
    assert paper['id'] not in app.session_state['loose_reading_ids']
    app.button(key='view_map_papers').click().run()
    app.button(key='read_map_papers').click().run()
    assert app.session_state['ui_step']=='Combo reading'
    assert app.radio(key='study_document_0').value==paper['id']
    next(b for b in app.button if b.label=='Edit map').click().run()
    assert app.session_state['ui_step']=='Direction'
    assert not any(b.key=='save_combo' for b in app.button)
    assert load_vault(app.query_params['vault'])['saved_combos'][0]['reading_ids']==[paper['id']]
    assert not app.exception


def test_saved_elsewhere_can_be_added_to_current_map_and_removed_without_deleting(submit_topic):
    paper=crossref_record({'DOI':'10.1234/shared','title':['Shared fruit storage reading']})
    app=AppTest.from_file(APP).run()
    app.session_state['saved_papers']={paper['id']:paper}
    submit_topic(app,'fruit storage',[paper])
    app.button(key='build_topic_map').click().run()
    app.run()
    app.button(key='view_map_papers').click().run()
    assert app.button(key='reading_add_0_membership').label=='Add to map'
    assert app.button(key='read_map_papers').disabled
    app.button(key='reading_add_0_membership').click().run()
    assert not app.button(key='read_map_papers').disabled
    assert app.session_state['saved_combos'][0]['reading_ids']==[paper['id']]
    app.button(key='reading_add_0_membership').click().run()
    assert app.session_state['saved_combos'][0]['reading_ids']==[]
    assert paper['id'] in app.session_state['saved_papers']
    assert not app.exception


def test_map_paper_switch_keeps_notes_and_learning_in_sync():
    app=AppTest.from_file(APP).run()
    records=[crossref_record({'DOI':'10.1234/'+str(i),'title':[title]}) for i,title in
             enumerate(['Fruit storage temperatures','Water testing methods'])]
    for record in records:
        record['abstract']=' '.join(['A learning exercise examining a research question and its evidence.']*8)
    values=dict(ui_step='Combo reading',active_combo_id=0,saved_papers={r['id']:r for r in records},
        saved_combos=[dict(name='Test map',reading_ids=[r['id'] for r in records],papers=records)])
    for key,value in values.items():
        app.session_state[key]=value
    app.run()
    app.radio(key='study_document_0').set_value(records[1]['id']).run()
    assert len(app.tabs)==5
    assert app.session_state['knowledge_check_context']==records[1]['id']
    assert app.button(key='check_'+records[1]['id'])
    frames=[frame.proto.srcdoc for frame in app.get('iframe') if 'paper-data' in frame.proto.srcdoc]
    assert len(frames)==1
    assert 'body class="fixed-document"' in frames[0]
    payload=frames[0].split('<script id="paper-data" type="application/json">')[1].split('</script>')[0]
    import json
    assert [row['id'] for row in json.loads(payload)]==[records[1]['id']]
    app.button(key='check_'+records[1]['id']).click().run()
    next(button for button in app.button if button.label=='Back').click().run()
    assert app.radio(key='study_document_0').value==records[1]['id']
    app.button(key='learn_'+records[1]['id']).click().run()
    next(button for button in app.button if button.label=='Back to map').click().run()
    assert app.radio(key='study_document_0').value==records[1]['id']
    app.session_state['notes_section']='Research Matrix'
    app.sidebar.button(key='rail_notes').click().run()
    assert app.session_state['notes_section']=='My Notes'
    assert app.session_state['paper_tools']['Notes'][0]['id']==records[1]['id']
    assert not app.exception


def test_library_reader_switch_changes_all_learning_controls():
    app=AppTest.from_file(APP).run()
    records=[crossref_record({'DOI':'10.1234/read'+str(i),'title':[title]}) for i,title in
             enumerate(['Fruit storage temperatures','Water testing methods'])]
    for key,value in dict(ui_step='Read paper',reader_id=records[0]['id'],reader_origin='My Library',
        saved_papers={r['id']:r for r in records},reading_catalog={records[0]['id']:records[0]}).items():
        app.session_state[key]=value
    app.run()
    app.selectbox(key='reader_document').select(records[1]['id']).run()
    assert app.session_state['reader_id']==records[1]['id']
    assert app.button(key='check_'+records[1]['id'])
    assert not any(b.key=='check_'+records[0]['id'] for b in app.button)
    assert not app.exception
