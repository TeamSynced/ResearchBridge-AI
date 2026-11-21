from unittest.mock import patch
from streamlit.testing.v1 import AppTest


def test_optional_meanings_focus_bubbles_and_reset_when_question_changes():
    app=AppTest.from_file('../app.py').run()
    app.text_input(key='question').input('banana safety').run()
    assert len(app.checkbox)>=2
    app.checkbox(key='search_meaning_0').check().run()
    app.checkbox(key='search_meaning_1').check().run()
    with patch('screens.home.preview_topic_sample',return_value=[]):
        next(b for b in app.button if b.label=='Turn into search').click().run()
    assert not app.exception
    assert len(app.session_state['discovery_plan']['directions'])==2
    assert app.session_state['discovery_plan']['origin']=='User-selected search meanings'
    app.text_input(key='question').input('plant health').run()
    assert not any(c.value for c in app.checkbox if c.key.startswith('search_meaning_'))


def test_no_meaning_selected_still_searches():
    app=AppTest.from_file('../app.py').run()
    app.text_input(key='question').input('banana safety').run()
    with patch('screens.home.preview_topic_sample',return_value=[]):
        next(b for b in app.button if b.label=='Turn into search').click().run()
    assert not app.exception
    assert len(app.session_state['discovery_plan']['directions'])>2


def test_submit_closes_panel_and_keeps_choices_for_revision():
    app=AppTest.from_file('../app.py').run()
    app.text_input(key='question').input('banana safety').run()
    app.checkbox(key='search_meaning_0').check().run()
    with patch('screens.home.preview_topic_sample',return_value=[]):
        next(b for b in app.button if b.label=='Turn into search').click().run()
    assert app.session_state['search_panel_revision']==1
    assert app.text_input(key='question').value=='banana safety'
    assert app.checkbox(key='search_meaning_0').value
    app.checkbox(key='search_meaning_1').check().run()
    with patch('screens.home.preview_topic_sample',return_value=[]):
        next(b for b in app.button if b.label=='Turn into search').click().run()
    assert app.session_state['search_panel_revision']==2
    assert len(app.session_state['discovery_plan']['directions'])==2
    assert not app.exception


def test_refining_checkboxes_keeps_combination_even_if_meaning_is_unchecked():
    app=AppTest.from_file('../app.py').run()
    app.text_input(key='question').input('banana safety').run()
    app.checkbox(key='search_meaning_0').check().run()
    with patch('screens.home.preview_topic_sample',return_value=[]):
        next(b for b in app.button if b.label=='Turn into search').click().run()
    app.button(key='topic_bubble_0').click().run()
    selected=list(app.session_state['selected_directions'])
    app.checkbox(key='search_meaning_0').uncheck().run()
    app.checkbox(key='search_meaning_1').check().run()
    with patch('screens.home.preview_topic_sample',return_value=[]):
        next(b for b in app.button if b.label=='Turn into search').click().run()
    assert app.session_state['selected_directions']==selected
    assert selected[0] in [d['label'] for d in app.session_state['discovery_plan']['directions']]
    assert not app.exception
