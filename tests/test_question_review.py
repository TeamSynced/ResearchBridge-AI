from concurrent.futures import Future
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services.scholarly import base_record


def test_keep_all_accepts_current_batch_including_cards_beyond_first_three():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    question='How does water affect fruit storage?'
    cards=[dict(anchor='Water',label=f'Addition {i}',reason='A relevant reading',
                record=base_record(str(i),f'Water and fruit storage {i}','Fixture')) for i in range(4)]
    for key,value in dict(ui_step='Direction',topic='fruit',query='fruit',use_local_ai=False,
        research_question=question,selected_directions=['Water','Storage'],concept_edges=[['Water','Storage']],
        discovery_plan={'question_locked':True,'directions':[
            dict(label=label,query=label,sources=[]) for label in ['Water','Storage']]},
        map_review=dict(question=question,jobs=[],seen=set(),records={},cards=cards,decided=set(),broadened=True)).items():
        app.session_state[key]=value
    app.run()
    assert app.button(key='review_keep_all').label=='Keep all (4)'
    assert app.button(key='review_True_0')
    app.button(key='review_keep_all').click().run()
    assert set(app.session_state['discovery_plan']['kept_papers'])=={'0','1','2','3'}
    assert app.session_state['map_review']['cards']==[]
    assert len(app.session_state['concept_edges'])==5
    assert not app.exception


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
        next(b for b in app.button if b.label=='View papers →').click().run()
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


def test_whole_map_question_keeps_all_topics_in_one_question():
    from services.question_review import combined_question, draft_question
    edges=[['Storage','Water'],['Water','Plastic'],['Plastic','Temperature'],['Storage','Temperature']]
    question=combined_question(edges)
    assert question.count('?')==1
    assert all(label in question for label in ('Storage','Water','Plastic','Temperature'))
    with patch('services.question_review.available',return_value=True), patch('services.question_review.generate') as generate:
        generate.return_value={'question':'How might storage relate to water?'}
        assert not draft_question([],edges)


def test_connections_accumulate_and_user_edit_remains_part_of_whole_focus():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    labels=['Storage','Water','Plastic','Temperature','Packaging']
    for key,value in dict(ui_step='Direction',topic='fruit',query='fruit',use_local_ai=False,
        discovery_plan={'directions':[dict(label=label,query=label,sources=[]) for label in labels]}).items():
        app.session_state[key]=value
    edges=[]
    for index,pair in enumerate(([labels[0],label] for label in labels[1:])):
        edges.append(pair)
        app.session_state['concept_canvas']={'edges':list(edges),'nonce':index+1}
        app.run()
        assert not app.exception
        question=app.text_area(key='research_question').value
        assert question.count('?')==1
        assert all(label in question for label in dict.fromkeys(l for edge in edges for l in edge))
    edited='How is fruit contamination tested during storage?'
    app.text_area(key='research_question').input(edited).run()
    app.session_state.discovery_plan['directions'].append(dict(label='Soil',query='Soil',sources=[]))
    app.session_state['concept_canvas']={'edges':[*edges,['Water','Soil']],'nonce':10}
    app.run()
    assert edited in app.text_area(key='research_question').value
    assert 'Soil' in app.text_area(key='research_question').value
    assert len(app.session_state['concept_edges'])==5


def test_edit_can_suggest_new_concept_from_previously_found_paper():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    row=base_record('old','Water testing during fruit storage','Fixture')
    row['keywords']=['Water testing']
    for key,value in dict(ui_step='Direction',topic='fruit',query='fruit',use_local_ai=False,
        discovery_plan={'directions':[dict(label=l,query=l,sources=[]) for l in ['Fruit','Storage']]},
        selected_source_batches={'fruit':[row]},concept_edges=[['Fruit','Storage']],
        selected_directions=['Fruit','Storage']).items():
        app.session_state[key]=value
    app.run()
    job=Future()
    job.set_result([row])
    with patch('services.discover_session.start_sources',return_value=[job]):
        app.text_area(key='research_question').input('Water testing during storage').run()
        app.button(key='expand_map_question').click().run()
        assert app.button(key='review_True_old')
        app.button(key='review_False_old').click().run()
        app.text_area(key='research_question').input('Water testing of fruit surfaces').run()
        app.button(key='expand_map_question').click().run()
        assert app.button(key='review_True_old')
    assert not app.exception


def test_removing_one_connection_keeps_others_and_updates_question():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    labels=['Storage','Water','Plastic']
    for key,value in dict(ui_step='Direction',topic='fruit',query='fruit',use_local_ai=False,
        discovery_plan={'directions':[dict(label=label,query=label,sources=[]) for label in labels]}).items():
        app.session_state[key]=value
    app.session_state['concept_canvas']={'edges':[['Storage','Water'],['Water','Plastic']],'nonce':1}
    app.run()
    app.session_state['concept_canvas']={'edges':[['Storage','Water']],'nonce':2}
    app.run()
    assert not app.exception
    assert app.session_state['concept_edges']==[['Storage','Water']]
    assert app.session_state['selected_directions']==['Storage','Water']
    assert 'Plastic' not in app.text_area(key='research_question').value
