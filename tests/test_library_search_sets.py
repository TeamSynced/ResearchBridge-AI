from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record
from services.vault_store import save_vault,new_token

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def test_search_sets_copy_remove_and_folder_filter_keep_library_paper():
    paper=base_record('a','Fruit storage','Fixture')
    token=new_token()
    save_vault(token,dict(saved_papers={'a':paper},
        saved_combos=[{'name':'Fruit','reading_ids':['a'],'permanent':False},{'name':'Water','reading_ids':['a'],'permanent':False}],
        folders={'f':{'name':'Course','description':''}},paper_folders={'a':'f'}))
    app=AppTest.from_file(APP)
    app.query_params['vault']=token
    app.run()
    app.sidebar.button(key='rail_My Library').click().run()
    app.button(key='collection_search_sets').click().run()
    assert not app.exception
    assert not any(button.key and button.key.endswith('_copy') for button in app.button)
    remove=next(button for button in app.button if button.key and button.key.startswith('setcard_0_') and button.key.endswith('_remove'))
    remove.click().run()
    assert app.session_state['saved_combos'][0]['reading_ids']==[]
    assert app.session_state['saved_combos'][1]['reading_ids']==['a']
    assert 'a' in app.session_state['saved_papers']
    app.button(key='collection_folders').click().run()
    app.button(key='collection_folder_f').click().run()
    assert app.session_state['library_location']=='f'


def test_move_whole_set_into_folder_removes_it_from_unfiled_sets():
    paper=base_record('a','Fruit storage','Fixture')
    token=new_token()
    save_vault(token,dict(saved_papers={'a':paper},saved_combos=[{'name':'Fruit','reading_ids':['a']}],
        folders={'course':{'name':'Course','description':''}},paper_folders={}))
    app=AppTest.from_file(APP)
    app.query_params['vault']=token
    app.run()
    app.sidebar.button(key='nav_folders').click().run()
    assert app.button(key='open_set_0')
    assert not any(button.label=='New folder' for button in app.sidebar.button)
    app.button(key='move_set_0').click().run()
    assert app.session_state['saved_combos'][0]['folder_id']=='course'
    assert app.session_state['library_location']=='course'
    assert app.button(key='open_set_0')
    app.sidebar.button(key='nav_folders').click().run()
    assert not any(button.key=='open_set_0' for button in app.button)
    app.button(key='collection_folders').click().run()
    app.button(key='collection_folder_course').click().run()
    assert app.button(key='open_set_0')
    assert not app.exception
