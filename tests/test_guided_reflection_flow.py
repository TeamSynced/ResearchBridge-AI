from streamlit.testing.v1 import AppTest

SOURCE = """
import streamlit as st
from services.vault_session import initialize_vault,persist_vault
from screens.paper_reader import load_retrieved_paper,render_journal_reader
initialize_vault()
if 'paper_reader' not in st.session_state:
    load_retrieved_paper({'id':'reflection-fixture','title':'Storage example',
       'abstract':'This example compares two fruit storage conditions over several days. It records temperature and freshness changes while acknowledging a small sample and a limited observation period.'})
render_journal_reader(lambda record: None)
persist_vault()
"""


def test_save_reopen_reflections_and_keep_each_step_draft():
    app=AppTest.from_string(SOURCE).run()
    app.button(key='guided_select_reflect').click().run()
    app.text_area(key='_paper_reader_research_problem_answer').input('Compare storage conditions.').run()
    app.radio(key='reflection_focus').set_value(1).run()
    app.radio(key='reflection_focus').set_value(0).run()
    assert app.text_area(key='_paper_reader_research_problem_answer').value=='Compare storage conditions.'
    next(b for b in app.button if b.label=='Save reflections').click().run()
    token=app.query_params['vault']
    restored=AppTest.from_string(SOURCE)
    restored.query_params['vault']=token
    restored.run()
    restored.button(key='guided_select_reflect').click().run()
    assert not restored.exception
    assert restored.text_area(key='_paper_reader_research_problem_answer').value=='Compare storage conditions.'
