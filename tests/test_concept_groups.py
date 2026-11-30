from unittest.mock import patch
from services.concept_groups import group_concepts


def concepts():
    return {'directions':[{'label':label,'query':label,'sources':[{'id':str(i),'title':label}]} for i,label in enumerate(['Food packaging','Active packaging','Heat stress','Thermal stress'])]}


def test_grouping_is_generic_and_keeps_every_member():
    plan=group_concepts('banana safety',concepts())
    assert len(plan['directions'])<4
    assert len([m for d in plan['directions'] for m in d['members']])==4
    assert 'AI not active' in plan['origin']


def test_ai_categories_are_validated_and_traceable():
    result={'groups':[{'label':'Packaging','meaning':'Packaging materials and their protective properties during fruit storage.','indices':[0,1]},
        {'label':'Temperature','meaning':'Temperature conditions and stress responses in stored fruit.','indices':[2,3]}]}
    with patch('services.concept_groups.provider_json',return_value=result):
        plan=group_concepts('banana safety',concepts(),'key','model','provider')
    assert plan['origin']=='AI-organized source concepts'
    assert len(plan['directions'][0]['sources'])==2
    result['groups'][1]['indices']=[99]
    with patch('services.concept_groups.provider_json',return_value=result):
        repaired=group_concepts('question',concepts(),'key','model','provider')
        assert sum(len(group['members']) for group in repaired['directions'])==4
        assert repaired['directions'][-1]['label']=='Other source topics'


def test_source_description_uses_context_instead_of_explore_label():
    plan={'directions':[{'label':'Food safety','sources':[{'id':'1','title':'Food safety in fruit',
        'context':'Food safety research examines contamination during fruit handling and storage.'}]}]}
    grouped=group_concepts('banana safety',plan)
    meaning=grouped['directions'][0]['meaning']
    assert meaning=='Food safety.'
    assert not meaning.startswith('Explore')


def test_ai_omissions_do_not_discard_source_concepts():
    result={'groups':[{'label':'Packaging','meaning':'How packaging relates to storage.','indices':[0,1]}]}
    with patch('services.concept_groups.provider_json',return_value=result):
        grouped=group_concepts('banana safety',concepts(),'key','model','provider')
    assert grouped['origin']=='AI-organized source concepts'
    assert sum(len(group['members']) for group in grouped['directions'])==4
    assert grouped['directions'][-1]['label']=='Other source topics'


def test_style_cleanup_does_not_discard_an_entire_valid_ai_response():
    result={'groups':[{'label':'A long descriptive category name that exceeds fifty five characters in total',
        'meaning':'Safety research in animal studies, covering handling conditions and laboratory testing.', 'indices':[0,1,2,3]}]}
    with patch('services.concept_groups.provider_json',return_value=result):
        grouped=group_concepts('topic',concepts(),'key','model','provider')
    assert grouped['origin']=='AI-organized source concepts'
    assert len(grouped['directions'][0]['label'])<=55
    assert 'studies' not in grouped['directions'][0]['meaning']


def test_invalid_ai_response_has_explicit_retry_error():
    with patch('services.concept_groups.provider_json',return_value={'groups':[]}):
        grouped=group_concepts('topic',concepts(),'key','model','provider')
    assert grouped['ai_error'] and 'Retry' in grouped['ai_error']


def test_broad_input_is_not_accepted_as_one_umbrella_group():
    plan=concepts()
    plan['directions']+=concepts()['directions'][:2]
    result={'groups':[{'label':'Everything','meaning':'One broad combined topic.', 'indices':list(range(6))}]}
    with patch('services.concept_groups.provider_json',return_value=result):
        grouped=group_concepts('topic',plan,'key','model','provider')
    assert grouped['origin']!='AI-organized source concepts'
    assert grouped['ai_error']
