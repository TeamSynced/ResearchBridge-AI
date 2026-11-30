import json
from unittest.mock import MagicMock,patch
import pytest
from services.local_ai import generate,available,_request_cached


@pytest.fixture(autouse=True)
def clear_local_response_cache(monkeypatch,tmp_path):
    monkeypatch.setenv('RB_LOCAL_AI_CACHE_PATH',str(tmp_path/'ai-cache.sqlite3'))
    _request_cached.cache_clear()
    yield
    _request_cached.cache_clear()
from services.discovery_ai import AIUnavailable


def response(payload):
    result=MagicMock()
    result.__enter__.return_value.read.return_value=json.dumps(payload).encode()
    return result


def test_local_ai_never_uses_cloud_or_credentials():
    with patch('services.local_ai.urlopen',return_value=response({'done':True,'message':{'content':'{"groups":[]}'}})) as call:
        assert generate('system',{'question':'topic'})=={'groups':[]}
        request=call.call_args.args[0]
        assert request.full_url=='http://127.0.0.1:11434/api/chat'
        assert 'Authorization' not in request.headers
        payload=json.loads(request.data)
        assert payload['model']=='qwen3:4b' and payload['stream'] is False
        assert payload['think'] is False
        assert payload['format']['required']==['groups']


def test_incomplete_local_generation_is_not_presented_as_ai_success():
    with patch('services.local_ai.urlopen',return_value=response({'done':True,'done_reason':'length','message':{'content':'{}'}})):
        with pytest.raises(AIUnavailable):generate('system',{})
    with patch('services.local_ai.urlopen',side_effect=OSError):
        assert available() is False


def test_broad_input_requires_multiple_groups_in_generation_schema():
    with patch('services.local_ai.urlopen',return_value=response({'done':True,'message':{'content':'{"groups":[]}'}})) as call:
        generate('system',{'concepts':[{} for _ in range(12)]})
        payload=json.loads(call.call_args.args[0].data)
        assert payload['format']['properties']['groups']['minItems']==3


def test_identical_summary_is_cached_locally_across_memory_cache_resets():
    payload={'done':True,'message':{'content':'{"groups":[]}'}}
    with patch('services.local_ai.urlopen',return_value=response(payload)) as call:
        generate('cache verification',{'concepts':[]})
        _request_cached.cache_clear()
        generate('cache verification',{'concepts':[]})
        assert call.call_count==1


def test_readiness_checks_the_actual_summary_model():
    result=MagicMock()
    result.__enter__.return_value.read.return_value=b''
    with patch('services.local_ai.urlopen',return_value=result),patch('services.local_ai.json.load',return_value={'models':[{'name':'qwen3:4b'}]}):
        assert available()
    with patch('services.local_ai.urlopen',return_value=result),patch('services.local_ai.json.load',return_value={'models':[{'name':'qwen3:1.7b'}]}):
        assert not available()
