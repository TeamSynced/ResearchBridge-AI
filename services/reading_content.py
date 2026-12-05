"""Resolve publicly available reading text without changing a paper's identity."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import re
from urllib.parse import quote
from services import paper_lookup, scholarly
from services.papers import doi_url


def resolve(record):
    result=deepcopy(record)
    identifier=doi_url(record.get('doi'))
    fields=paper_lookup.lookup_query(title=record.get('title',''),doi=identifier or '')
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(paper_lookup.exact_europe,identifier),
              pool.submit(paper_lookup.exact_doi,identifier)] if identifier else [
              pool.submit(scholarly.search_europe,fields['query']),
              pool.submit(scholarly.search_crossref,fields['query'])]
        rows=[]
        for job in jobs:
            try:
                rows.extend(job.result())
            except Exception:
                continue
    normalize=lambda value: re.sub(r'\W+','',value.casefold())
    for row in rows:
        same=(doi_url(row.get('doi'))==identifier) if identifier else (
            normalize(row.get('title',''))==normalize(record.get('title','')))
        if not same:
            continue
        for key,value in row.items():
            if value and not result.get(key):
                result[key]=value
        text=row.get('abstract') or ''
        if len(text)>len(result.get('abstract') or ''):
            result['abstract']=text
            result['content_scope']='Retrieved abstract'
    # OpenAlex sometimes holds the abstract omitted by Crossref.
    if identifier and not result.get('abstract'):
        try:
            data=scholarly.get_json('https://api.openalex.org/works/'+quote(identifier,safe=''))
            index=data.get('abstract_inverted_index') or {}
            words={position:word for word,positions in index.items() for position in positions}
            if words:
                result['abstract']=' '.join(words[p] for p in sorted(words))
                result['content_scope']='Retrieved abstract (OpenAlex)'
        except Exception:
            pass
    result['id']=record['id']
    return result
