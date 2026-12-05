from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record


def test_guided_reading_lists_saved_titles_before_typing():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    paper={**base_record('saved-fixture','A long saved title the reader should not need to remember','Fixture'),
        'abstract':'This example compares two fruit storage conditions over several days. It records temperature and freshness changes while acknowledging a small sample and a limited observation period.'}
    app.session_state['saved_papers']={paper['id']:paper}
    app.session_state['loose_reading_ids']=[paper['id']]
    app.button(key='rail_guided').click().run()
    assert paper['title'] in app.selectbox(key='guided_saved_choice').options
    app.selectbox(key='guided_saved_choice').select(paper['id']).run()
    assert not app.exception
    assert app.session_state['paper_reader']['paper'].id==paper['id']
    assert len([b for b in app.button if (b.key or '').startswith('guided_select_')])==5

def test_missing_abstract_paper_opens_without_forcing_manual_input(monkeypatch):
    monkeypatch.setattr("services.reading_content.resolve",lambda record:record)
    monkeypatch.setattr("services.paper_lookup.start",lambda fields:[])
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    paper=base_record('missing-fixture','Paper with missing abstract','Fixture')
    app.session_state['saved_papers']={paper['id']:paper}
    app.session_state['loose_reading_ids']=[paper['id']]
    app.button(key='rail_guided').click().run()
    app.selectbox(key='guided_saved_choice').select(paper['id']).run()
    assert not app.exception
    assert app.session_state['paper_reader']['paper'].title==paper['title']
    assert app.session_state['paper_reader']['paper'].abstract==''

def test_pasted_abstract_opens_for_reading_without_title(monkeypatch):
    monkeypatch.setattr("services.paper_lookup.start",lambda fields:[])
    text='We compared fruit stored under two different conditions over several days. Temperature and freshness observations were recorded for each sample throughout the experiment.'
    source="from screens.paper_reader import start_reader_lookup\nstart_reader_lookup("+repr(text)+")"
    app=AppTest.from_string(source).run()
    assert not app.exception
    assert app.session_state['paper_reader']['paper'].abstract==text


def test_started_papers_move_to_recent_readings():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    paper={**base_record('history-fixture','A previously opened paper','Fixture'),
        'abstract':'We compared fruit stored under two different conditions over several days. Temperature and freshness observations were recorded for each sample throughout the experiment.'}
    app.session_state['saved_papers']={paper['id']:paper}
    app.session_state['loose_reading_ids']=[paper['id']]
    app.button(key='rail_guided').click().run()
    app.selectbox(key='guided_saved_choice').select(paper['id']).run()
    assert paper['id'] in app.session_state['reading_history']
    assert paper['title'] not in app.selectbox(key='guided_saved_choice').options
    assert app.button(key='recent_guided_'+paper['id'])
    token=app.query_params['vault']
    restored=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'))
    restored.query_params['vault']=token
    restored.run()
    assert paper['id'] in restored.session_state['reading_history']
