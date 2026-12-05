from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record
from services.vault_store import save_vault,new_token,load_vault
from services import folder_recommendations as rec

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def test_recommendations_exclude_saved_duplicate_dois_retractions_and_web_articles():
    saved={**base_record('saved','Fruit storage','Fixture'),'doi':'10.1234/fruit'}
    duplicate={**saved,'id':'duplicate'}
    fresh=base_record('fresh','Fruit storage temperatures','Fixture')
    bad={**fresh,'id':'retracted','is_retracted':True}
    web={**fresh,'id':'web','paper_type':'Background article'}
    ranked=rec.rank(rec.context({'name':'Fruit','description':''},[saved]),[duplicate,fresh,bad,web],[saved])
    assert [item['record']['id'] for item in ranked]==['fresh']


def test_local_ai_can_only_choose_real_candidate_ids():
    choices=[dict(record=base_record(str(i),'Fruit storage','Fixture')) for i in range(3)]
    with patch('services.local_ai.available',return_value=True),patch('services.local_ai.generate',
        return_value={'indices':[2,2,-1,100,True,'0',0]}):
        assert rec.ai_order({'name':'Fruit'},choices)==['2','0']


def test_recommendations_only_in_created_folders_and_add_requires_click(monkeypatch):
    monkeypatch.setattr(rec,'ai_order',lambda *args:[])
    saved=base_record('saved','Fruit storage conditions','Fixture')
    fresh=base_record('fresh','Fruit storage and packaging temperatures','Fixture')
    token=new_token()
    save_vault(token,dict(saved_papers={'saved':saved},paper_folders={'saved':'course'},
        folders={'course':{'name':'Fruit','description':''}},
        saved_combos=[{'name':'Trial','reading_ids':[],'papers':[fresh]}]))
    app=AppTest.from_file(APP);app.query_params['vault']=token;app.run()
    app.sidebar.button(key='nav_folders').click().run()
    assert not any(button.key and button.key.startswith('folder_recommend_') for button in app.button)
    app.button(key='collection_folders').click().run()
    app.button(key='collection_folder_course').click().run()
    app.button(key='folder_recommend_course').click().run()
    assert 'fresh' not in load_vault(token)['saved_papers']
    assert app.button(key='folder_rec_course_fresh_add')
    app.button(key='folder_rec_course_fresh_add').click().run()
    stored=load_vault(token)
    assert stored['saved_papers']['fresh']['id']=='fresh'
    assert stored['paper_folders']['fresh']=='course'
    assert stored['saved_combos'][0]['reading_ids']==[]
    assert not app.exception
