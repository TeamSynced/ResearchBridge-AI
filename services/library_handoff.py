"""Portable discovery-to-library handoff; independent of either interface."""
from dataclasses import asdict, fields
from models.schemas import Paper


def collection_handoff(collection, saved_papers):
    catalog={p['id']:p for p in [*collection.get('papers',[]),*collection.get('articles',[])]}
    catalog.update(saved_papers)
    allowed={field.name for field in fields(Paper)}
    items=[]
    for identity in dict.fromkeys(collection.get('reading_ids',[])):
        record=catalog.get(identity)
        if record:
            items.append(asdict(Paper(**{key:value for key,value in record.items() if key in allowed})))
    return {'schema_version':'researchbridge.library-handoff.v1',
        'collection':{'name':collection['name'],'question':collection.get('topic',''),
            'search_query':collection.get('query',''),'topics':collection.get('selected',[]),
            'publication_window':collection.get('year_filter','Any year')},'papers':items}
