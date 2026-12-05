"""Free, on-device AI. Only loopback requests; no cloud fallback or API key."""
import json
import threading
from functools import lru_cache
from urllib.request import Request,urlopen
from urllib.error import URLError,HTTPError
from services.discovery_ai import AIUnavailable

MODEL='qwen3:4b'
SUMMARY_MODEL='qwen3:4b'
BASE='http://127.0.0.1:11434'
_INFERENCE_LOCK=threading.Lock()


def available():
    try:
        with urlopen(BASE+'/api/tags',timeout=5) as response:
            data=json.load(response)
        return any(model.get('name')==SUMMARY_MODEL for model in data.get('models',[]))
    except (OSError,ValueError):return False


def generate(system,content):
    minimum=3 if len(content.get('concepts',[]))>=6 else 1
    schema={'type':'object','properties':{'groups':{'type':'array','minItems':minimum,'maxItems':7,
        'items':{'type':'object','properties':{'label':{'type':'string','minLength':3,'maxLength':55},'meaning':{'type':'string','minLength':90,'maxLength':360,'description':'A direct informative summary of 25-40 simple words in one or two connected sentences. Describe the topic and concrete source-supported methods or factors. No questions or introductory phrases. Never say study, studies, research, papers, or findings.'},
        'relevance':{'type':'string','enum':['direct','related','different_meaning','uncertain']},
        'indices':{'type':'array','items':{'type':'integer'}}},'required':['label','meaning','indices','relevance'],'additionalProperties':False}}},
        'required':['groups'],'additionalProperties':False}
    if 'summary_groups' in content:
        count=len(content['summary_groups'])
        schema={'type':'object','properties':{'summaries':{'type':'array','minItems':count,'maxItems':count,
            'items':{'type':'object','properties':{'id':{'type':'integer','enum':list(range(count))},'text':{'type':'string','minLength':120,'maxLength':280,'description':'A direct 25-35 word scope description in simple language. No results or claims.'},
                'relevance':{'type':'string','enum':['direct','related','different_meaning','uncertain']}},
                'required':['id','text','relevance'],'additionalProperties':False}}},'required':['summaries'],'additionalProperties':False}
    if 'draft_links' in content:
        schema={'type':'object','properties':{'question':{'type':'string'}},'required':['question']}
    if 'review_records' in content:
        props={key:{'type':'string'} for key in ('label','reason','anchor')}
        props['index']={'type':'integer'}
        schema={'type':'object','properties':{'picks':{'type':'array','maxItems':3,'items':{
            'type':'object','properties':props,'required':list(props)}}},'required':['picks']}
    if 'folder_recommendations' in content:
        schema={'type':'object','properties':{'indices':{'type':'array','maxItems':5,
                'items':{'type':'integer'}}},'required':['indices'],'additionalProperties':False}
    payload={'model':SUMMARY_MODEL if 'summary_groups' in content else MODEL,'messages':[{'role':'system','content':system},
        {'role':'user','content':json.dumps(content,ensure_ascii=False)}],
        'stream':False,'think':False,'format':schema,
        'options':{'temperature':0,'num_ctx':8192 if len(json.dumps(content))+len(system)>10000 else 6144,
            'num_predict':2000},'keep_alive':'30m'}
    if 'folder_recommendations' in content:
        payload['options'].update(num_predict=192,num_ctx=4096)
    # One in-flight request at a time; identical public-source summaries reuse
    # the bounded in-memory result across tab refreshes, never the filesystem.
    with _INFERENCE_LOCK:
        return json.loads(_request_cached(json.dumps(payload,sort_keys=True)))


@lru_cache(maxsize=16)
def _request_cached(payload_json):
    from services.local_ai_cache import read,write
    if cached:=read(payload_json):
        return cached
    request=Request(BASE+'/api/chat',data=payload_json.encode(),headers={'Content-Type':'application/json'})
    try:
        with urlopen(request,timeout=180) as response:
            data=json.loads(response.read(150000))
        if not data.get('done') or data.get('done_reason')=='length':raise ValueError()
        content=json.loads(data['message']['content'])
        serialized=json.dumps(content)
        write(payload_json,serialized)
        return serialized
    except (OSError,ValueError,KeyError,TypeError):
        raise AIUnavailable('Local AI could not finish. Your source results are preserved.') from None
