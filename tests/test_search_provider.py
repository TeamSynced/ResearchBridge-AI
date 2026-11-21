import json
from unittest.mock import patch,MagicMock
import pytest
from services.discovery_ai import guided_plan,generate_team_json,AIUnavailable
from services.ai_explainer import ProviderConfig,GROQ_MODEL


def test_packaging_has_useful_concepts_without_key():
    plan=guided_plan('packaging')
    assert len(plan['directions'])>=4
    assert 'Ventilation' in [d['label'] for d in plan['directions']]
    assert all(d['label']!='Search my wording' for d in plan['directions'])


def test_team_provider_requires_free_confirmation():
    config=ProviderConfig('Groq',GROQ_MODEL,'test',free_plan_confirmed=False)
    with patch('services.discovery_ai.urlopen') as call:
        with pytest.raises(AIUnavailable):generate_team_json('system',{},config)
        call.assert_not_called()


def test_team_provider_reuses_config_and_parses_json():
    config=ProviderConfig('Groq',GROQ_MODEL,'test',free_plan_confirmed=True)
    response=MagicMock()
    response.__enter__.return_value.read.return_value=json.dumps({'choices':[{'message':{'content':'{"topic":"ventilation"}'}}]}).encode()
    with patch('services.discovery_ai.urlopen',return_value=response) as call:
        assert generate_team_json('system',{},config)=={'topic':'ventilation'}
        assert call.call_args.args[0].full_url=='https://api.groq.com/openai/v1/chat/completions'
