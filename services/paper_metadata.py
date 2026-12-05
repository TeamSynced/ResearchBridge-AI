"""Readable rows from available bibliographic fields, without inferred metadata."""
from datetime import datetime
from zoneinfo import ZoneInfo

LABELS = {
    'authors':'Authors', 'publication_date':'Published', 'source_name':'Journal / publication',
    'publisher':'Publisher', 'paper_type':'Publication type', 'doi':'DOI',
    'volume':'Volume', 'issue':'Issue', 'pages':'Pages', 'language':'Language',
    'issn':'ISSN', 'isbn':'ISBN', 'license':'License', 'cited_by_count':'Citations reported',
    'is_oa':'Open access', 'oa_url':'Open-access link', 'paper_url':'Original link',
    'topics':'Topics', 'keywords':'Keywords', 'author_details':'Author identifiers / affiliations',
    'identifiers':'Other identifiers', 'is_retracted':'Retracted',
    'retrieved_at':'Retrieved', 'content_scope':'Available text',
}


def metadata_rows(record):
    rows=[]
    for key in [*LABELS,*sorted(set(record)-set(LABELS)-{'id','title','abstract','provenance'})]:
        value=record.get(key)
        if value is None or value=='' or value==[] or value=={}:
            continue
        if isinstance(value,bool):
            text='Yes' if value else 'No'
        elif isinstance(value,list) and all(isinstance(v,str) for v in value):
            text=' · '.join(value)
        elif key=='author_details':
            entries=[]
            for author in value:
                details=[author['id']] if author.get('id') else []
                for institution in author.get('institutions') or []:
                    if institution.get('name'):
                        details.append(institution['name'])
                if details:
                    entries.append((author.get('name') or 'Author')+' — '+' · '.join(details))
            if not entries:
                continue
            text='\n'.join(entries)
        elif isinstance(value,(list,dict)):
            continue
        else:
            text=str(value)
        if key=='paper_url' and str(value).rstrip('/').casefold()==str(record.get('doi','')).rstrip('/').casefold():
            continue
        if key=='retrieved_at':
            try:
                text=datetime.fromisoformat(text).astimezone(ZoneInfo('Asia/Kuala_Lumpur')).strftime('%d %b %Y, %H:%M MYT')
            except ValueError:
                pass
        if key=='paper_type':
            text=text.replace('-',' ').capitalize()
        rows.append((LABELS.get(key,key.replace('_',' ').capitalize()),text))
    provenance=record.get('provenance') or {}
    providers=provenance.get('sources') or [provenance.get('source')]
    if any(providers):
        rows.append(('Metadata provider',' · '.join(str(p) for p in providers if p)))
    return rows
