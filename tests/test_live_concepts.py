from services.live_concepts import source_concepts


def test_unseen_topic_concepts_are_traceable_to_sources():
    records=[dict(id=str(i),title='Quantum sensors for underground water mapping',
        abstract='Quantum sensors improve groundwater detection and subsurface mapping.',
        paper_url='https://example.org/'+str(i),topics=[],keywords=[]) for i in range(3)]
    plan=source_concepts('water mapping',records)
    assert plan['directions']
    assert any('quantum' in d['label'].lower() for d in plan['directions'])
    assert all(d['sources'] for d in plan['directions'])
    assert all(source['id'] in {'0','1','2'} for d in plan['directions'] for source in d['sources'])


def test_empty_and_retracted_records_do_not_invent_concepts():
    assert not source_concepts('anything',[])['directions']
    assert not source_concepts('anything',[dict(id='1',title='Invented topic words',is_retracted=True)])['directions']
