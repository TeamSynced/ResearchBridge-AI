"""Identify papers from explicitly submitted reader fields using scholarly sources."""
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
import re
from urllib.parse import quote,unquote,urlencode
from services import scholarly
from services.papers import doi_url,is_retracted_or_notice

POOL=ThreadPoolExecutor(max_workers=4,thread_name_prefix='paper-lookup')


def lookup_query(title='',abstract='',url='',doi='',authors='',year=''):
    # Links are identifiers only: never fetch arbitrary user-supplied destinations.
    combined=unquote(' '.join([doi,url]))
    match=re.search(r'10\.\d{4,9}/[^\s?#]+',combined,re.I)
    if match and (identifier:=doi_url(match.group(0).rstrip('.,;'))):
        return {'doi':identifier,'query':identifier.removeprefix('https://doi.org/'),'title':title.strip()}
    pmc=re.search(r'\bPMC[0-9]+\b',combined,re.I)
    if pmc:
        return {'doi':None,'query':'EXT_ID:'+pmc.group(0).upper(),'title':title.strip()}
    pubmed=re.search(r'pubmed\.ncbi\.nlm\.nih\.gov/([0-9]+)',combined,re.I)
    if pubmed:
        return {'doi':None,'query':'EXT_ID:'+pubmed.group(1),'title':title.strip()}
    text=' '.join([title.strip(),authors.strip(),year.strip()]).strip() if title.strip() else ' '.join(abstract.split()[:28])
    if not text:
        text=' '.join([authors.strip(),year.strip(),url.strip()]).strip()
    if not text.strip():
        raise ValueError('Enter a title, abstract excerpt, DOI, link, or author first.')
    return {'doi':None,'query':text[:400],'title':title.strip()}


def exact_doi(identifier):
    suffix=identifier.removeprefix('https://doi.org/')
    try:
        data=scholarly.get_json('https://api.crossref.org/works/'+quote(suffix,safe=''))
        row=scholarly.crossref_record(data.get('message',{}))
        return [row] if row else []
    except Exception:
        return []


def exact_europe(identifier):
    try:
        suffix=identifier.removeprefix('https://doi.org/')
        data=scholarly.get_json('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urlencode(
            {'query':'DOI:"'+suffix+'"','format':'json','resultType':'core','pageSize':5}))
        return scholarly.provider_records(data,scholarly.europe_record,'resultList','result')
    except Exception:
        return []


def start(fields):
    jobs=[POOL.submit(exact_europe,fields['doi']) if fields['doi'] else POOL.submit(scholarly.search_europe,fields['query'])]
    jobs.append(POOL.submit(exact_doi,fields['doi']) if fields['doi']
                else POOL.submit(scholarly.search_crossref,fields['query']))
    jobs.append(POOL.submit(web_matches,fields['query']))
    return jobs


def matches(fields,records):
    records=[row for row in records if not is_retracted_or_notice(row)]
    if fields['doi']:
        return [row for row in records if (doi_url(row.get('doi')) or '').casefold()==fields['doi'].casefold()]
    title=fields['title'] or fields['query']
    def score(row):
        normalized=lambda value:re.sub(r'\W+',' ',value.casefold()).strip()
        return SequenceMatcher(None,normalized(title),normalized(row['title'])).ratio()
    return sorted(records,key=score,reverse=True)[:5]


def web_matches(query):
    from services.web_discovery import search_web
    try:
        return search_web(query,limit=5)
    except (OSError,ValueError):
        return []
