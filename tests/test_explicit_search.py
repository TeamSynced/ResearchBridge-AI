from pathlib import Path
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
    with patch('screens.home.preview_topic_sample',return_value=records) as retrieve, \
         patch('screens.home.web_with_sources',return_value=([],None)) as web, \
         patch('services.concept_groups.group_concepts',return_value=choices) as group:
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
        app.text_input(key='question').input('fruit storage').run()
        retrieve.assert_not_called();web.assert_not_called();group.assert_not_called()
        app.text_input(key='question').input('fruit storage')
        next(b for b in app.button if b.label=='→' and b.key and 'FormSubmitter' in b.key).click().run()
        assert not app.exception
        assert retrieve.call_count==web.call_count==group.call_count==1
        app.checkbox(key='search_meaning_0').check().run()
        assert retrieve.call_count==web.call_count==group.call_count==1
        next(b for b in app.button if b.label=='Turn into search').click().run()
        assert not app.exception
        assert retrieve.call_count==web.call_count==group.call_count==1
        assert app.session_state['selected_source_batches']['fruit storage']
