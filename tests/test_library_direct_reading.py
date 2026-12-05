from hashlib import sha256
from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record


def test_library_title_opens_reader_and_resume_only_after_start():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    paper={**base_record('direct-fixture','A saved storage study','Fixture'),
           'abstract':'We compared two storage conditions for fruit over several days. Results showed different freshness levels. A small sample limits the conclusions.'}
    identity=paper['id']
    app.session_state['saved_papers']={identity:paper}
    app.session_state['loose_reading_ids']=[identity]
    app.session_state['ui_step']='My Library'
    app.session_state['library_location']='all'
    app.run()
    handle='paper_'+sha256(identity.encode()).hexdigest()
    assert not any((c.key or '').startswith('select_') for c in app.checkbox)
    assert not any(b.label=='Continue guided reading' for b in app.button)
    assert not any(e.label=='Paper preview' for e in app.expander)
    app.button(key=handle).click().run()
    assert not app.exception
    assert app.session_state['ui_step']=='Guided reading'
    assert app.session_state['paper_reader']['paper'].id==identity
    app.session_state['ui_step']='My Library'
    app.run()
    assert app.button(key='resume_'+handle)
    assert not app.exception
