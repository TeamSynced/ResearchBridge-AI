from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from services.scholarly import crossref_record

APP=str(Path(__file__).resolve().parents[1]/'app.py')


@pytest.mark.parametrize('origin,label,destination',[
    ('Papers','Back to papers','Papers'),
    ('My Library','Back to Library','My Library'),
    ('Workspace','Back to Workspace','Workspaces'),
])
def test_reader_has_one_contextual_return_route(origin,label,destination):
    app=AppTest.from_file(APP).run()
    paper=crossref_record({'DOI':'10.1234/return','title':['Fruit storage']})
    for key,value in dict(ui_step='Read paper',reader_origin=origin,reader_id=paper['id'],
        reading_catalog={paper['id']:paper},saved_papers={paper['id']:paper},papers=[paper],
        searched_query='fruit storage',query='fruit storage',weights={},background_articles=[]).items():
        app.session_state[key]=value
    app.run()
    returns=[button for button in app.button if button.label.startswith('Back to ')]
    assert [button.label for button in returns]==[label]
    returns[0].click().run()
    assert app.session_state['ui_step']==destination
    assert not app.exception


def test_library_guided_reading_returns_directly_to_library():
    app=AppTest.from_file(APP).run()
    paper=crossref_record({'DOI':'10.1234/guided-return','title':['Fruit storage'],
        'abstract':' '.join(['We compared storage temperatures and measured fruit quality over time.']*12)})
    for key,value in dict(ui_step='My Library',saved_papers={paper['id']:paper}).items():
        app.session_state[key]=value
    app.run()
    app.button(key='library_guided').click().run()
    assert app.session_state['ui_step']=='Guided reading'
    back=next(button for button in app.button if button.label=='Back to Library')
    back.click().run()
    assert app.session_state['ui_step']=='My Library'
    assert not app.exception
