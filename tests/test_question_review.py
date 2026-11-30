from concurrent.futures import Future
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record


def test_edited_question_keeps_only_focused_originals_and_kept_papers():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    labels=['Fruit storage','Water']
    original=base_record('old','Cold fruit storage','Fixture')
    earlier=base_record('earlier','Microplastics in drinking water','Fixture')
    results=[base_record(str(i),title,'Fixture') for i,title in enumerate(
        ['Water testing on fruit surfaces','Water samples from fruit washing'])]
    job=Future()
    job.set_result(results)
    for key,value in dict(ui_step='Direction',topic='fruit',query='fruit',use_local_ai=False,
        discovery_plan={'directions':[
            dict(label=labels[0],query=labels[0],sources=[{'id':original['id'],'title':original['title']}]),
            dict(label=labels[1],query=labels[1],sources=[])]},
        selected_source_batches={'fruit':[original],'earlier question':[earlier]},
        concept_edges=[labels],selected_directions=labels).items():
        app.session_state[key]=value
    app.run(timeout=10)
    question='How is water tested on fruit surfaces?'
    app.text_area(key='research_question').input(question).run()
    with patch('services.discover_session.start_sources',return_value=[job]) as fetch:
        app.button(key='expand_map_question').click().run()
        assert fetch.call_args.args[0]==question
        assert not app.exception
        app.button(key='review_True_0').click().run()
        app.button(key='review_False_1').click().run()
        assert app.text_area(key='research_question').value==question
        next(b for b in app.button if b.label=='Find real papers →').click().run()
        assert fetch.call_count==1
    assert not app.exception
    assert {r['id'] for r in app.session_state['papers']}=={'old','0'}
    assert app.session_state['result_order']=='Best match'


def test_question_draft_does_not_add_a_new_population():
    from services.question_review import draft_question
    with patch('services.question_review.available',return_value=True), patch('services.question_review.generate') as generate:
        generate.return_value={'question':'How do banana peels affect people with skin sensitivities?'}
        assert not draft_question(['banana safety'],[['banana peels','food safety']])
        generate.return_value={'question':'How might banana peels relate to food safety?'}
        assert draft_question(['banana safety'],[['banana peels','food safety']])==generate.return_value['question']
