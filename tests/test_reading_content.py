from services import reading_content
from streamlit.testing.v1 import AppTest


def test_resolver_only_accepts_same_paper_and_keeps_identity(monkeypatch):
    record={'id':'saved','title':'Storage study','doi':'10.1234/storage','abstract':''}
    monkeypatch.setattr('services.paper_lookup.exact_europe',lambda doi:[
        {'id':'different-provider','title':'Storage study','doi':doi,'abstract':'Retrieved source text.'},
        {'id':'unrelated','title':'Other paper','doi':'10.1234/other','abstract':'Wrong text.'}])
    monkeypatch.setattr('services.paper_lookup.exact_doi',lambda doi:[])
    resolved=reading_content.resolve(record)
    assert resolved['id']=='saved'
    assert resolved['abstract']=='Retrieved source text.'
    assert record['abstract']==''


def test_hydration_preserves_work_and_reopening_stale_copy_keeps_text():
    app=AppTest.from_string("""
import streamlit as st
from screens.paper_reader import load_retrieved_paper
record={'id':'saved','title':'Storage study','doi':'10.1234/storage','abstract':''}
load_retrieved_paper(record,allow_missing=True)
st.session_state.paper_reader['draft']['research_problem']['answer']='My saved work'
st.session_state.reading_history['saved']['draft']=st.session_state.paper_reader['draft']
load_retrieved_paper({**record,'abstract':'Retrieved source text.'},allow_missing=True)
load_retrieved_paper(record,allow_missing=True)
assert st.session_state.paper_reader['paper'].abstract=='Retrieved source text.'
assert st.session_state.paper_reader['draft']['research_problem']['answer']=='My saved work'
load_retrieved_paper({**record,'id':'other-provider'},allow_missing=True)
assert st.session_state.paper_reader['paper'].id=='saved'
""").run()
    assert not app.exception


def test_all_reader_entries_resolve_missing_text_once(monkeypatch):
    calls=[]
    def resolve(record):
        calls.append(record['id'])
        return {**record,'abstract':'We compared storage conditions over several days. The results showed differences in freshness. A small sample limits these conclusions.'}
    monkeypatch.setattr(reading_content,'resolve',resolve)
    app=AppTest.from_string("""
import streamlit as st
from screens.paper_reader import load_retrieved_paper,render_journal_reader
if 'paper_reader' not in st.session_state:
    load_retrieved_paper({'id':'saved','title':'Storage study','abstract':''},allow_missing=True)
render_journal_reader(lambda record: st.write(record['title']))
""").run()
    app.button(key='guided_select_check').click().run()
    assert not app.exception
    assert calls==['saved']
    assert app.radio
    assert not any('too little' in item.value for item in app.info)
