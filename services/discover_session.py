"""Progressive source searches. Worker threads never access browser state."""
from concurrent.futures import ThreadPoolExecutor, wait
from time import monotonic
import json
import re

from services.fast_groups import cluster, SUMMARY_BATCH_SIZE
from services.concept_groups import make_direction
from services.live_concepts import source_concepts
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
    raw = source_concepts(question, records, limit=36)
    # Keep each reading in one initial direction; repeated phrases in one
    # abstract should not generate several checkboxes for the very same paper.
    assigned = set()
    directions = []
    for item in raw['directions']:
        sources = [source for source in item['sources'] if source['id'] not in assigned]
        if sources:
            assigned.update(source['id'] for source in sources)
            directions.append({**item,'sources':sources,'source_count':len(sources)})
    words = set(query_from_question(question).casefold().split())
    def match(item):
        return max((len(words & set(re.findall(r'\w+',source['title'].casefold())))
                    for source in item['sources']),default=0)
    directions.sort(key=match,reverse=True)
    raw['directions'] = directions
    groups = cluster(question, directions)
    choices = []
    for members in groups:
        item = make_direction(question, members)
        # A real title gives context immediately, even when its abstract is missing.
        title = next((s['title'].strip().rstrip('.') for s in item['sources'] if s.get('title')), '')
        item['meaning'] = scope_line(item['sources'],title) or item['label']
        choices.append(item)
    return raw, choices


def scope_line(sources, title):
    """Prefer an explicit research aim to presenting a conclusion as fact."""
    for source in sources:
        aim = re.search(r"(?:we aimed to|(?:this|the present) (?:study|review) (?:aims? to|aimed to)) ([^.!?]{20,170})[.!?]",source.get('context',''),re.I)
        if aim and not re.match(r'(?:its|their|these|this|whether it)\b',aim[1],re.I) and not re.search(r'\b[A-Z]{2,}\b',aim[1]):
            phrase = re.sub(r'^(?:investigate|evaluate|determine|examine|assess|explore) ', '', aim[1], flags=re.I)
            return phrase[:1].upper()+phrase[1:].rstrip('.')+'.'
    title = re.sub(r'^.{2,60}\?\s+(?=.{15})','',title)
    if title.isupper():
        title = title.lower()
    title = re.sub(r'^(?:an? )?(?:evaluation|investigation|assessment|review) of (?:the )?', '', title, flags=re.I)
    title = re.sub(r'\bsafety profile of\b','safety of',title,flags=re.I)
    return title[:1].upper()+title[1:]


def source_ids(item):
    return frozenset(s['id'] for s in item.get('sources', []))


def enhance(question, raw, offset):
    from services.local_ai import available
    from services.fast_groups import summarize
    if available():
        return summarize(question, {**raw, 'summary_offset': offset}, partial=True)['directions']
    return []
