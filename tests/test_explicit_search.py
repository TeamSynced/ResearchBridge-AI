from pathlib import Path
from concurrent.futures import Future
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record
from screens.home import web_with_sources


def test_web_retrieval_is_optional_and_limited_to_user_added_domains():
    with patch('screens.home.custom_source_domains',return_value=[]), \
         patch('screens.home.retrieve_web') as retrieve:
        assert web_with_sources('food safety')==([],None)
        retrieve.assert_not_called()
    with patch('screens.home.custom_source_domains',return_value=['example.edu']), \
         patch('screens.home.retrieve_web',return_value=([],None)) as retrieve:
        assert web_with_sources('food safety')==([],None)
        retrieve.assert_called_once_with('food safety (site:example.edu)')


def test_enter_submission_is_required_and_checkboxes_do_not_restart_search():
    records=[{**base_record(str(i),'Food storage and protective coatings','Fixture'),
        'abstract':'Food storage depends on temperature and protective coatings.'} for i in range(3)]
    choices={'origin':'AI-organized source concepts','directions':[
        {'label':'Storage','meaning':'Storage temperature and handling conditions for fruit.',
        'query':'fruit storage','sources':[{'id':'0','title':'Storage'}]},
        {'label':'Coatings','meaning':'Protective coatings and their use on fruit.',
        'query':'fruit coatings','sources':[{'id':'1','title':'Coatings'}]}]}
    job=Future()
    job.set_result(records)
    with patch('services.discover_session.start_sources',return_value=[job]) as retrieve, \
         patch('services.discover_session.initial_choices',return_value=({'directions':[]},choices['directions'])) as group:
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
        app.text_input(key='question').input('fruit storage').run()
        retrieve.assert_not_called();group.assert_not_called()
        app.text_input(key='question').input('fruit storage')
        next(b for b in app.button if b.label=='→' and b.key and 'FormSubmitter' in b.key).click().run()
        assert not app.exception
        assert retrieve.call_count==group.call_count==1
        app.checkbox(key='search_meaning_0').check().run()
        assert retrieve.call_count==group.call_count==1
        next(b for b in app.button if b.label=='Turn into search').click().run()
        assert not app.exception
        assert retrieve.call_count==group.call_count==1
        assert app.session_state['selected_source_batches']['fruit storage']


def test_late_source_and_slow_ai_keep_first_choice_usable():
    early, late, writer = Future(), Future(), Future()
    first = base_record('first','Protective coatings for fresh fruit','Fixture')
    second = base_record('second','Fungal growth during transport','Fixture')
    early.set_result([first])
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    with patch('services.discover_session.start_sources',return_value=[early,late]), \
         patch('services.discover_session.SUMMARIES.submit',return_value=writer):
        app.text_input(key='question').input('fruit')
        next(b for b in app.button if b.label=='→').click().run()
        app.checkbox(key='search_meaning_0').check().run()
        late.set_result([second])
        app.run()
        assert app.checkbox(key='search_meaning_0').value
        assert len(app.session_state['topic_search_sample'])==2
        next(b for b in app.button if b.label=='Turn into search').click().run()
        assert not app.exception
        assert [r['id'] for r in app.session_state['selected_source_batches']['fruit']]==['first']
