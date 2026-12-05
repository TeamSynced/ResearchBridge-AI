from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_no_duplicate_assistant_navigation():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    assert not any(button.key=='rail_assistant' for button in app.button)
    assert app.button(key='rail_guided')


def test_old_assistant_route_preserves_paper_and_opens_guided_panel():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    paper={'id':'legacy-assistant','title':'A storage study','abstract':'We compared fruit under different storage conditions. The results showed differences in freshness over time.'}
    app.session_state['paper_tools']={'Learning Assistant':(paper,'My Library')}
    app.session_state['ui_step']='Learning Assistant'
    app.run()
    assert not app.exception
    assert app.session_state['ui_step']=='Guided reading'
    assert app.session_state['paper_reader']['paper'].id==paper['id']
    assert app.session_state['guided_tool']=='assistant'
    assert app.button(key='guided_select_assistant')
