from services.paper_metadata import metadata_rows
from services.scholarly import crossref_record


def test_bibliographic_fields_are_retained_and_zero_is_shown():
    paper=crossref_record({'DOI':'10.1234/test','title':['Fixture'],'type':'book-chapter',
        'publisher':'Fixture Publisher','volume':'2','issue':'3','page':'20-30',
        'language':'en','ISBN':['123'],'is-referenced-by-count':0})
    rows=dict(metadata_rows(paper))
    assert rows['Publisher']=='Fixture Publisher'
    assert rows['Publication type']=='Book chapter'
    assert rows['Citations reported']=='0'
    assert rows['Pages']=='20-30'
    assert 'Abstract' not in rows


def test_unavailable_fields_are_not_invented():
    rows=dict(metadata_rows({'title':'Fixture','publisher':None,'is_oa':False}))
    assert 'Publisher' not in rows
    assert rows['Open access']=='No'
