"""Progressive source searches. Worker threads never access browser state."""
from concurrent.futures import ThreadPoolExecutor, wait
from time import monotonic
import json
import re
from collections import Counter

from services.fast_groups import cluster, SUMMARY_BATCH_SIZE
from services.concept_groups import make_direction, source_description
from services.live_concepts import source_concepts, FILLER
from services.ranking import query_from_question
from streamlit import cache_data
from services.scholarly import search_crossref, search_europe, merge_records
from services.background_articles import search_background_articles
from services.papers import search_openalex

SOURCES = ThreadPoolExecutor(max_workers=12, thread_name_prefix="discovery-source")
SUMMARIES = ThreadPoolExecutor(max_workers=1, thread_name_prefix="discovery-summary")


@cache_data(ttl=900, max_entries=96, show_spinner=False)
def cached_source(name, query):
    from services.local_ai_cache import read, write
    cache_key = json.dumps(['public-source-records-v1', name, query.casefold()])
    saved = read(cache_key)
    if saved:
        return json.loads(saved)
    fn = {'Crossref': search_crossref, 'Europe PMC': search_europe,
          'Wikipedia': search_background_articles}[name]
    records = fn(query)
    if records:
        write(cache_key,json.dumps(records))
    return records


def start_sources(question, domains, key, web_search):
    query = query_from_question(question)
    jobs = [SOURCES.submit(cached_source, name, query) for name in ("Crossref", "Europe PMC", "Wikipedia")]
    if key:
        jobs.append(SOURCES.submit(search_openalex, query, None, key))
    if domains:
        scoped = query + ' (' + ' OR '.join('site:' + domain for domain in domains) + ')'
        jobs.append(SOURCES.submit(web_search, scoped))
    return jobs


def collect(jobs):
    records = []
    for job in jobs:
        if job.done() and not job.cancelled() and job.exception() is None:
            value = job.result()
            records.extend((value[0] if isinstance(value, tuple) else value) or [])
    return merge_records(records)


def first_sample(jobs, budget=3.5):
    from concurrent.futures import FIRST_COMPLETED
    deadline = monotonic() + budget
    pending = set(jobs)
    while pending and monotonic() < deadline:
        _, pending = wait(pending, timeout=max(0, deadline-monotonic()), return_when=FIRST_COMPLETED)
        records = collect(jobs)
        if records:
            return records
    return collect(jobs)


def initial_choices(question, records):
    records=[record for record in records if record.get('is_retracted') is not True]
    concepts=source_concepts(question,records,limit=80)['directions']
    by_label = {}
    for record in records:
        matches=[item for item in concepts if any(source['id']==record['id'] for source in item['sources'])]
        matches=[item for item in matches if not re.search(r'\bchapter\s+(?:[ivxlcdm]+|[0-9]+)\b', item['label'], re.I)]
        if not matches:
            matches=source_concepts(question,[record],limit=8)['directions']
        matches=[item for item in matches if not re.search(r'\bchapter\s+(?:[ivxlcdm]+|[0-9]+)\b', item['label'], re.I)]
        label=matches[0]['label'] if matches else 'Other material on '+question.strip()
        source=dict(id=record['id'],title=record['title'],context=record.get('abstract') or '',
                    url=record.get('paper_url') or record.get('oa_url'))
        # Multiple providers or papers about the same named topic share a choice.
        direction=by_label.setdefault(label.casefold(),dict(label=label,query=question+' '+label,sources=[]))
        if not any(item['id']==source['id'] for item in direction['sources']):
            direction['sources'].append(source)
        direction['source_count']=len(direction['sources'])
    directions=list(by_label.values())
    words = set(query_from_question(question).casefold().split())
    def match(item):
        return max((len(words & set(re.findall(r'\w+',source['title'].casefold())))
                    for source in item['sources']),default=0)
    directions.sort(key=match,reverse=True)
    raw={'directions':directions,'origin':'Source groups'}
    groups = cluster(question, directions)
    choices = []
    for members in groups:
        item = make_direction(question, members)
        # Short, source-derived scope is available before optional AI wording.
        item['meaning'] = source_description(members)
        choices.append(item)
    # Distinguish isolated name matches without deleting their source records.
    query_terms=set(re.findall(r'[a-z]+',question.lower()))
    def context_words(item):
        text=' '.join(source['title']+' '+source.get('context','')[:500] for source in item['sources'])
        return {word.rstrip('s') for word in re.findall(r'[a-z]{4,}',text.lower()) if word not in query_terms|FILLER}
    contexts=[context_words({'sources':[dict(title=record['title'],context=record.get('abstract') or '')]}) for record in records]
    frequency=Counter(word for context in contexts for word in context)
    recurring={word for word,count in frequency.items() if count>=max(3,len(contexts)*.15)}
    if len(contexts)>=6 and len(recurring)>=3:
        for item in choices:
            item['relevance']='related' if len(context_words(item)&recurring)>=2 else 'uncertain'
    return raw, choices


def source_ids(item):
    return frozenset(s['id'] for s in item.get('sources', []))


def combined_choices(choices):
    """Keep the first checkbox identity as later sources add the same topic."""
    groups={}
    for index,choice in enumerate(choices):
        key=choice['label'].casefold()
        if key not in groups:
            groups[key]=(index,{**choice,'sources':list(choice.get('sources',[])),
                               'members':list(choice.get('members',[choice]))})
            continue
        _,group=groups[key]
        sources={source['id']:source for source in [*group['sources'],*choice.get('sources',[])]}
        group['sources']=list(sources.values())
        group['source_count']=len(sources)
        group['members'].extend(choice.get('members',[choice]))
        if choice.get('relevance','related') in ('direct','related'):
            group['relevance']=choice.get('relevance','related')
    return list(groups.values())


def enhance(question, raw, offset):
    from services.local_ai import available
    from services.fast_groups import summarize
    if available():
        return summarize(question, {**raw, 'summary_offset': offset}, partial=True)['directions']
    return []


def topic_overview(question, records, key, model, provider):
    from services.concept_groups import group_concepts
    from services.local_ai import available
    if provider == 'local' and not available():
        return []
    raw, _ = initial_choices(question, records)
    plan = group_concepts(question, raw, key, model, provider, overview=True)
    return plan['directions'] if plan['origin'] == 'AI-organized source concepts' else []


def protected_overview(visitor, question, records, key, model, provider):
    from services.demo_guard import guarded_overview
    return guarded_overview(visitor, provider, model, question, records,
        lambda: topic_overview(question, records, key, model, provider))
