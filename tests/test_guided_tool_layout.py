from streamlit.testing.v1 import AppTest


def test_horizontal_tools_render_one_panel_and_preserve_draft():
    app=AppTest.from_string("""
import streamlit as st
from screens.paper_reader import load_retrieved_paper,render_journal_reader
if 'paper_reader' not in st.session_state:
    load_retrieved_paper({'id':'fixture','title':'Reader example',
        'paper_url':'https://example.org/paper','abstract':'This example compares two storage conditions using observations over several days. It records temperature and freshness changes while acknowledging a small sample and a limited observation period.'})
render_journal_reader(lambda record: st.write('Explanation fixture'))
""").run()
    assert len([b for b in app.button if (b.key or '').startswith('guided_select_')])==5
    assert len([b for b in app.get('link_button') if b.label=='Open paper'])==1
    app.button(key='guided_select_reflect').click().run()
    field=app.text_area(key='_paper_reader_research_problem_answer')
    field.input('My draft').run()
    app.button(key='guided_select_assistant').click().run()
    assert not any(t.key=='_paper_reader_research_problem_answer' for t in app.text_area)
    app.button(key='guided_select_reflect').click().run()
    assert app.text_area(key='_paper_reader_research_problem_answer').value=='My draft'
    assert not app.exception
