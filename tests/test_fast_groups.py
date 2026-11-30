from unittest.mock import patch
from services.fast_groups import cluster,summarize,SUMMARY_BATCH_SIZE
from services.discovery_ai import AIUnavailable
import pytest


def plan():
    return {'directions':[{'label':f'Topic {i}','sources':[{'id':str(i),'title':f'Source {i}','context':'Storage temperature fruit coatings' if i<4 else 'Image generation software safety'}]} for i in range(12)]}


def test_source_grouping_preserves_all_concepts_once():
    data=plan();groups=cluster('safety',data['directions'])
    assert 3<=len(groups)<=7
    assert sorted(member['label'] for group in groups for member in group)==sorted(member['label'] for member in data['directions'])


def test_ai_only_describes_preassigned_groups_and_preserves_links():
    data=plan();groups=cluster('safety',data['directions'])
    response={'summaries':[{'id':i,'text':'Storage conditions, temperature changes, and handling methods used to keep fruit and other foods in good condition during transport, storage, and preparation for later use.','relevance':'direct'} for i in range(min(len(groups),SUMMARY_BATCH_SIZE))]}
    with patch('services.local_ai.generate',return_value=response) as model:
        result=summarize('safety',data)
    assert 'summary_groups' in model.call_args.args[1]
    assert 'concepts' not in model.call_args.args[1]
    assert sum(len(group['members']) for group in result['directions'])+sum(len(group) for group in result['pending_groups'])==12
    members=[member for group in result['directions'] for member in group['members']]+[member for group in result['pending_groups'] for member in group]
    assert {source['id'] for member in members for source in member['sources']}=={str(i) for i in range(12)}
    response['summaries'][0]['id']=999
    with patch('services.local_ai.generate',return_value=response):
        with pytest.raises(AIUnavailable):summarize('safety',data)


def test_ai_summary_result_claims_are_rejected_for_an_honest_fallback():
    data=plan()
    groups=cluster('safety',data['directions'])
    response={'summaries':[{'id':i,'text':'Water pipes can release plastic particles as they age, and chlorine may cause some materials to break into smaller pieces during treatment and distribution.','relevance':'direct'} for i in range(min(len(groups),SUMMARY_BATCH_SIZE))]}
    with patch('services.local_ai.generate',return_value=response):
        with pytest.raises(AIUnavailable,match='stated a result'):
            summarize('safety',data)
