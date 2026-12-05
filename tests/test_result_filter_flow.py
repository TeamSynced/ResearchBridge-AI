from pathlib import Path
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record

APP=str(Path(__file__).resolve().parents[1]/'app.py')


def app_with_results():
    app=AppTest.from_file(APP).run()
    papers=[]
    for i in range(6):
        paper=base_record(str(i),'Storage paper '+str(i),'Fixture')
        paper.update(authors=['Alice' if i<5 else 'Bob'],
                     author_details=[{'name':'Alice' if i<5 else 'Bob','institutions':[]}],paper_type='journal-article',
                     publication_date=str(2020+i),paper_url='https://example.org/'+str(i),
                     oa_url='https://example.org/pdf/'+str(i))
        papers.append(paper)
    article={**base_record('intro','Fruit storage introduction','Wikipedia'),'paper_type':'Background article'}
    values=dict(ui_step='Papers',papers=papers,background_articles=[article],query='storage',
                searched_query='storage',weights={},saved_papers={'0':papers[0]},loose_reading_ids=['0'])
    for key,value in values.items():
        app.session_state[key]=value
    app.run()
    return app,papers


def test_type_change_clears_author_filter_and_pagination():
    app,_=app_with_results()
    app.selectbox(key='bubble_lens').select('Authors').run()
    app.button(key='metric_unverified-name:alice').click().run()
    assert app.button(key='clear_map_selection')
    assert len([b for b in app.button if b.key and b.key.startswith('reading_preview_')])==5
    app.multiselect(key='reading_type').select('Background articles').run()
    assert 'map_selected' not in app.session_state
    assert app.session_state['reading_page']==0
    assert any(item.value=='1 results' for item in app.caption)
    assert not any(button.key and button.key.startswith('metric_') for button in app.button)
    assert not app.exception


def test_saved_type_counts_only_saved_papers():
    app,_=app_with_results()
    app.selectbox(key='bubble_lens').select('Authors').run()
    app.multiselect(key='reading_type').select('My reading list').run()
    assert app.button(key='metric_unverified-name:alice').label.endswith('(1)')
    assert not any(button.key=='metric_unverified-name:bob' for button in app.button)
    assert any(item.value=='1 results' for item in app.caption)
    assert not app.exception


def test_multiple_types_union_results_without_duplicate_saved_papers():
    app,_=app_with_results()
    app.multiselect(key='reading_type').set_value(['Papers & reports','Background articles','My reading list']).run()
    assert any(item.value=='7 results' for item in app.caption)
    app.multiselect(key='reading_type').set_value(['Background articles']).run()
    assert any(item.value=='1 results' for item in app.caption)
    app.multiselect(key='reading_type').set_value([]).run()
    assert any(item.value=='7 results' for item in app.caption)
    assert not app.exception


def test_clear_filter_and_sort_restart_at_first_page():
    app,_=app_with_results()
    app.selectbox(key='bubble_lens').select('Authors').run()
    app.button(key='metric_unverified-name:alice').click().run()
    assert app.button(key='reading_preview_4')
    app.button(key='clear_map_selection').click().run()
    assert 'map_selected' not in app.session_state
    assert app.session_state['reading_page']==0
    assert app.button(key='reading_preview_6')
    app.selectbox(key='result_order').select('Newest').run()
    assert app.session_state['reading_page']==0
    assert not app.exception


def test_source_link_filter_keeps_both_links_of_the_selected_paper():
    app,_=app_with_results()
    app.multiselect(key='reading_type').select('Source links').run()
    app.selectbox(key='bubble_lens').select('Authors').run()
    app.button(key='metric_unverified-name:bob').click().run()
    assert any(item.value=='2 results' for item in app.caption)
    assert app.button(key='reading_preview_1')
    assert not app.exception
