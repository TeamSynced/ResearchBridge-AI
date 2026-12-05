from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_workspace_selects_three_and_saves_independent_boards():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    app.session_state['saved_papers']={str(i):{'id':str(i),'title':'Paper '+str(i),'abstract':'This study compares storage conditions. Results suggest different rates of freshness loss.'} for i in range(4)}
    app.button(key='rail_workspace').click().run()
    assert not any(b.key in ('rail_notes','rail_Sources') for b in app.button)
    app.button(key='new_comparison_workspace').click().run()
    first=app.session_state['active_workspace']
    selector='workspace_papers_'+first
    app.multiselect(key=selector).select('0').select('1').select('2').run()
    assert not app.exception
    assert [p['id'] for p in app.session_state['workspaces'][first]['papers']]==['0','1','2']
    iframe=app.get('iframe')[0]
    assert 'comparison:'+first in iframe.proto.srcdoc
    assert 'comparison-papers' in iframe.proto.srcdoc
    app.button(key='new_comparison_workspace').click().run()
    second=app.session_state['active_workspace']
    assert second!=first
    assert app.session_state['workspaces'][second]['papers']==[]
    app.multiselect(key='workspace_papers_'+second).select('3').run()
    app.selectbox(key='workspace_choice').select(first).run()
    assert app.multiselect(key=selector).value==['0','1','2']
    token=app.query_params['vault']
    restored=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'))
    restored.query_params['vault']=token
    restored.run()
    assert len(restored.session_state['workspaces'])==2
    assert not app.exception
