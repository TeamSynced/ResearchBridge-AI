from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_add_papers_to_empty_folder_and_keep_library_records():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    papers={key:{'id':key,'title':title,'abstract':'A source abstract.'} for key,title in [('a','Storage research'),('b','Nutrition research')]}
    app.session_state['saved_papers']=papers
    app.session_state['folders']={'folder':{'name':'My research','description':''}}
    app.session_state['ui_step']='My Library'
    app.session_state['library_location']='folder'
    app.run()
    assert not app.exception
    assert app.multiselect(key='folder_add_choices_folder')
    app.multiselect(key='folder_add_choices_folder').select('a').select('b').run()
    app.button(key='folder_add_submit_folder').click().run()
    assert not app.exception
    assert app.session_state['paper_folders']=={'a':'folder','b':'folder'}
    assert set(app.session_state['saved_papers'])=={'a','b'}
    assert any(b.label=='Storage research' for b in app.button)
    assert any(b.label=='Nutrition research' for b in app.button)
    assert not app.multiselect
