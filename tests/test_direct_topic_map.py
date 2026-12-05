from pathlib import Path
from concurrent.futures import Future
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record
from services.question_review import rank_connected_records


def test_search_opens_bubbles_without_checklist():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    record={**base_record('fixture','Fruit packaging and cooling','Fixture'),
            'keywords':['Fruit packaging','Cold storage']}
    job=Future()
    job.set_result([record])
    with patch('services.discover_session.start_sources',return_value=[job]):
        app.text_input(key='question').input('fruit')
        app.button(key='FormSubmitter:topic_query_form-→').click().run()
    assert not app.exception
    assert app.session_state['ui_step']=='Direction'
    assert app.session_state['discovery_plan']['directions']
    assert not any((box.key or '').startswith('search_meaning_') for box in app.checkbox)
    assert not any(button.label=='Build map' for button in app.button)


def test_connected_topics_rank_shared_coverage_first():
    one={**base_record('one','Banana packaging materials','Fixture')}
    both={**base_record('both','Packaging and cooling bananas during storage','Fixture')}
    unrelated={**base_record('other','Satellite observation','Fixture')}
    ranked=rank_connected_records([one,unrelated,both],[['packaging','cooling']],'banana')
    assert ranked[0]['id']=='both'
    assert ranked[-1]['id']=='other'
