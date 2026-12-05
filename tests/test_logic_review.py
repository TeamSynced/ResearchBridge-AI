from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record
from services.research_map import map_data
from services.prerequisites import topic_for_paper

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def test_available_author_names_and_citation_topic_fallback_are_used():
    row=base_record('a','Fruit storage temperatures','Fixture')
    row.update(authors=['A Researcher'],author_details=[],cited_by_count=7)
    assert map_data([row],'Authors')['groups']['unverified-name:a researcher']['value']==1
    assert map_data([row],'Citation attention')['groups']['Storage']['value']==7
    assert map_data([row],'Countries')['groups']=={}


def test_about_preview_and_reader_share_loaded_text_without_cross_item_leak(monkeypatch):
    from screens import discovery_workspace as workspace
    monkeypatch.setattr(workspace,'full_article',lambda title:'Full source content A. A second sentence. More detail.')
    first=base_record('article-a','Fruit storage','Wikipedia')
    first.update(paper_type='Background article',source_name='Wikipedia',abstract='Introduction A.')
    second={**first,'id':'article-b','title':'Other fruit','abstract':'Introduction B.'}
    app=AppTest.from_file(APP).run()
    for key,value in dict(ui_step='Papers',papers=[],background_articles=[first,second],query='fruit',
        searched_query='fruit',weights={}).items():
        app.session_state[key]=value
    app.run()
    app.button(key='reading_about_0').click().run()
    assert any(item.value=='Introduction A.' for item in app.markdown)
    app.button(key='reading_preview_0').click().run()
    app.button(key='preview_full_text').click().run()
    app.button(key='preview_read').click().run()
    assert app.session_state['reader_id']=='article-a'
    assert any('Full source content A.' in item.value for item in app.markdown)
    next(button for button in app.button if button.label=='Back to papers').click().run()
    assert any('Full source content A. A second sentence.'==item.value for item in app.markdown)
    app.button(key='reading_about_1').click().run()
    assert any(item.value=='Introduction B.' for item in app.markdown)
    assert not any(item.value=='Full source content A. A second sentence.' for item in app.markdown)
    assert not app.exception


def test_changed_source_text_invalidates_cached_full_text(monkeypatch):
    from screens import discovery_workspace as workspace
    monkeypatch.setattr(workspace.st,'session_state',{'reading_full_text':{}})
    first=base_record('a','Fruit','Fixture');first['abstract']='First introduction.'
    workspace.st.session_state['reading_full_text'][workspace.content_key(first)]='Full text for old source.'
    changed={**first,'abstract':'Updated introduction.'}
    assert workspace.reading_text(first)=='Full text for old source.'
    assert workspace.reading_text(changed)=='Updated introduction.'


def test_unknown_subject_uses_general_reading_and_supported_subjects_match():
    assert topic_for_paper({'title':'Banana safety','abstract':'Fruit storage research'})=='Reading Research'
    assert topic_for_paper({'title':'Supervised machine learning','abstract':''})=='Supervised Machine Learning'
    assert topic_for_paper({'title':'Internet of things','abstract':''})=='Internet of Things (IoT)'


def test_unavailable_grouping_keeps_the_reading_list():
    app=AppTest.from_file(APP).run()
    row=base_record('a','Fruit storage','Fixture')
    for key,value in dict(ui_step='Papers',papers=[row],background_articles=[],query='fruit',searched_query='fruit',weights={}).items():
        app.session_state[key]=value
    app.run()
    assert 'Countries · unavailable' in app.selectbox(key='bubble_lens').options
    app.selectbox(key='bubble_lens').select('Countries').run()
    assert app.button(key='reading_preview_0')
    assert any('do not supply author countries' in item.value for item in app.info)
    assert not app.exception
    app.button(key='reading_preview_0').click().run()
    app.button(key='preview_read').click().run()
    app.button(key='check_a').click().run()
    assert app.selectbox(key='knowledge_check_topic').value=='Reading Research'
    assert not app.exception
