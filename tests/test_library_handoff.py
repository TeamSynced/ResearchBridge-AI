from services.library_handoff import collection_handoff
from streamlit.testing.v1 import AppTest
from services.demo_map import demo_papers
from services.discovery_ai import guided_plan


def test_handoff_exports_only_selected_items_and_shared_fields():
    papers=demo_papers()
    combo=dict(name='Memory',topic='Why forget?',query='memory',selected=['Recall'],
        papers=papers,reading_ids=[papers[0]['id'],papers[0]['id']])
    result=collection_handoff(combo,{})
    assert result['collection']['question']=='Why forget?'
    assert result['collection']['topics']==['Recall']
    assert len(result['papers'])==1
    assert result['papers'][0]['id']==papers[0]['id']
    assert 'cited_by_count' not in result['papers'][0]


def test_saving_result_creates_collection_and_opens_study_set():
    app=AppTest.from_file('../app.py').run()
    papers=demo_papers()
    values=dict(papers=papers,weights={},topic='memory',query='memory',
        searched_query='memory',searched_year='Any year',year_filter='Any year',
        discovery_plan=guided_plan('memory'),selected_directions=[],ui_step='Papers',
        saved_combos=[],saved_papers={},active_combo_id=None)
    for key,value in values.items():app.session_state[key]=value
    app.run()
    app.button(key='reading_add_0').click().run()
    assert not app.exception
    assert app.session_state['active_combo_id']==0
    assert len(app.session_state['saved_combos'][0]['reading_ids'])==1
    app.session_state['ui_step']='Combo reading'
    app.run()
    assert not app.exception
    assert any(tab.label=='Read' for tab in app.tabs)
    assert any(tab.label=='Learning tools' for tab in app.tabs)
