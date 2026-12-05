from pathlib import Path
from concurrent.futures import Future
from unittest.mock import patch
import pytest
from streamlit.testing.v1 import AppTest
from services.scholarly import crossref_record


def test_checked_group_keeps_exact_matching_records_until_final_results():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    first=crossref_record({'DOI':'10.1234/food','title':['Food contamination during storage'],'subject':['Food contamination']})
    second=crossref_record({'DOI':'10.1234/other','title':['Satellite orbit tracking'],'subject':['Satellite tracking']})
    choices={'origin':'AI-organized source concepts','directions':[{
        'label':'Food contamination','meaning':'Food contamination during storage and handling, including common ways it can enter food.',
        'query':'food contamination storage','sources':[{'id':first['id'],'title':first['title']}]}]}
    job=Future()
    job.set_result([first,second])
    with patch('services.discover_session.start_sources',return_value=[job]) as retrieve, \
         patch('services.discover_session.initial_choices',return_value=({'directions':[]},choices['directions'])) as group:
        app.text_input(key='question').input('food')
        next(button for button in app.button if button.label=='→' and 'FormSubmitter' in button.key).click().run()
        app.checkbox(key='search_meaning_0').check().run()
        next(b for b in app.button if b.label=='Build map').click().run()
    retained=app.session_state['selected_source_batches']['food']
    assert retained and len(retained)<2
    app.session_state['selected_directions']=[]
    app.session_state['saved_combos']=[{
        'id':app.session_state['working_combo_id'],'name':'Demo backup','query':app.session_state['query'],'topic':app.session_state['topic'],
        'selected':[],'year_filter':'Any year','papers':[],'reading_ids':[]}]
    app.session_state['active_combo_id']=0
    app.run()
    with patch('screens.home.retrieve',side_effect=AssertionError('Must use selected records')):
        next(b for b in app.button if b.label=='View papers →').click().run()
    assert not app.exception
    assert {p['id'] for p in app.session_state['papers']}=={p['id'] for p in retained}
    assert {p['id'] for p in app.session_state['saved_combos'][0]['papers']}=={p['id'] for p in retained}


def test_bubble_connection_filters_within_retrieved_readings():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    rows=[crossref_record({'DOI':'10.1234/'+str(i),'title':[title]}) for i,title in
          enumerate(['Storage temperature','Protective coatings','Export rules'])]
    labels=['Storage','Coatings','Trade']
    directions=[{'label':label,'query':label,'sources':[{'id':row['id']}]} for label,row in zip(labels,rows)]
    for key,value in dict(ui_step='Direction',topic='fruit',query='fruit',
                          discovery_plan={'directions':directions},
                          selected_source_batches={'fruit':rows}).items():
        app.session_state[key]=value
    app.run()
    app.session_state['concept_canvas']={'edges':[labels[:2]],'nonce':1}
    app.run()
    next(b for b in app.button if b.label=='View papers →').click().run()
    assert not app.exception
    assert {r['id'] for r in app.session_state['papers']}=={r['id'] for r in rows[:2]}


@pytest.mark.parametrize('connect_topics', [False, True])
def test_added_topic_uses_earlier_readings_only_when_linked(connect_topics):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py')).run()
    earlier = crossref_record({'DOI': '10.1234/water', 'title': ['Microplastics in drinking water']})
    latest = crossref_record({'DOI': '10.1234/fruit', 'title': ['Storage temperature for fresh fruit']})
    topics = [('Microplastics', earlier), ('Fruit storage', latest)]
    for label, record in topics:
        job = Future()
        job.set_result([record])
        direction = {'label': label, 'query': label, 'meaning': record['title'],
                     'sources': [{'id': record['id'], 'title': record['title']}]}
        with patch('services.discover_session.start_sources', return_value=[job]), \
             patch('services.discover_session.initial_choices', return_value=({'directions': []}, [direction])):
            app.text_input(key='question').input(label)
            app.button(key='FormSubmitter:topic_query_form-→').click().run()
            app.checkbox(key='search_meaning_0').check().run()
            next(button for button in app.button if button.label == 'Build map').click().run()

    labels = [label for label, _ in topics]
    assert [section['title'] for section in app.session_state['discovery_plan']['sections']] == labels
    if connect_topics:
        app.session_state['concept_canvas'] = {'edges': [labels], 'nonce': 1}
        app.run()

    with patch('screens.home.retrieve', side_effect=AssertionError('Must use selected records')):
        next(button for button in app.button if button.label == 'View papers →').click().run()
    assert not app.exception
    assert app.session_state['ui_step'] == 'Papers'
    expected = {latest['id'], earlier['id']} if connect_topics else {latest['id']}
    assert {paper['id'] for paper in app.session_state['papers']} == expected
