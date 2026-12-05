from services.discover_session import initial_choices
from services.live_concepts import source_concepts
from services.scholarly import base_record


def record(identity,title,abstract='',keywords=()):
    return {**base_record(identity,title,'Fixture'),'abstract':abstract,'keywords':list(keywords)}


def test_concepts_do_not_join_across_short_words_or_keep_verb_fragments():
    rows=[record('one','Natural preservatives in a fruit container',
                 'Preservatives improve food storage. Extracts obtained from fruit skins.')]
    labels={item['label'].lower() for item in source_concepts('food',rows,limit=40)['directions']}
    assert 'natural preservatives' in labels
    assert 'preservatives fruit' not in labels
    assert all(not label.startswith(('obtained','improve')) for label in labels)


def test_every_eligible_paper_belongs_to_a_group_even_without_new_phrases():
    rows=[record('one','Quantum'),record('two','Sensor calibration'),record('three','Water mapping')]
    raw,choices=initial_choices('quantum water',rows)
    assert {source['id'] for item in choices for source in item['sources']}=={'one','two','three'}
    assert len(raw['directions'])==3


def test_keyword_context_is_shown_instead_of_a_full_technical_title():
    title='Ultra high performance liquid chromatography workflow for multiple fruit residues'
    _,choices=initial_choices('fruit safety',[record('one',title,keywords=['Pesticide testing'])])
    assert choices[0]['meaning']=='Pesticide testing.'
    assert title not in choices[0]['meaning']


def test_shared_topic_is_one_choice_with_all_its_papers():
    rows=[record(str(i),'Pesticide testing on fruit '+str(i),keywords=['Pesticide testing']) for i in range(4)]
    _,choices=initial_choices('fruit safety',rows)
    assert len(choices)==1
    assert {source['id'] for source in choices[0]['sources']}=={'0','1','2','3'}


def test_later_sources_keep_one_checkbox_and_preserve_all_matching_records():
    from services.discover_session import combined_choices
    choices=[{'label':'Fruit storage','meaning':'Storage temperatures.','sources':[{'id':'one'}]},
             {'label':'Fruit storage','meaning':'Storage conditions.','sources':[{'id':'two'}]}]
    displayed=combined_choices(choices)
    assert len(displayed)==1 and displayed[0][0]==0
    assert {source['id'] for source in displayed[0][1]['sources']}=={'one','two'}
    assert choices[0]['sources']==[{'id':'one'}]


def test_isolated_name_match_is_available_as_a_broader_direction():
    rows=[record(str(i),'Fruit storage temperature and pesticide testing '+str(i),
                 'Fresh fruit storage uses protective coatings and temperature controls.',keywords=['Fruit storage']) for i in range(6)]
    rows.append(record('software','Orchard image software adversarial testing',
                       'Neural image generation prompts and pixels.',keywords=['Image generation']))
    _,choices=initial_choices('orchard safety',rows)
    software=next(item for item in choices if any(s['id']=='software' for s in item['sources']))
    assert software['relevance']=='uncertain'
    assert any(item['relevance']=='related' for item in choices)

def test_single_word_overview_groups_sources_and_retains_their_ids(monkeypatch):
    from services.discover_session import topic_overview
    rows = [record('a', 'Cooling fruit during transport', keywords=['Cold storage']),
            record('b', 'Fruit packing for transport', keywords=['Fruit packaging'])]
    def reply(system, payload, key, model, provider):
        assert provider == 'gemini' and payload['question'] == 'fruit'
        return {'groups': [{'label': 'Keeping fruit fresh', 'indices': list(range(len(payload['concepts']))),
            'meaning': 'Cooling and packing fruit are two ways people try to keep it fresh on its journey from a farm to a shop.'}]}
    monkeypatch.setattr('services.concept_groups.provider_json', reply)
    groups = topic_overview('fruit', rows, 'test', 'test', 'gemini')
    assert len(groups) == 1
    assert {source['id'] for source in groups[0]['sources']} == {'a', 'b'}


def test_overview_rejects_chopped_sentences_and_missing_sources(monkeypatch):
    from services.concept_groups import group_concepts
    members=[{'label':'Cooling','sources':[{'id':'a','title':'Cooling fruit'}]},
             {'label':'Packaging','sources':[{'id':'b','title':'Packing fruit'}]}]
    for meaning, indices in [
        ('How fruit travels from farms with protective packing to keep', [0,1]),
        ('Cooling and packing fruit are two ways people try to keep it fresh on its journey from a farm to a shop.', [0]),
        ('Chapter 4 describes cooling and packing fruit during the journey from a farm to a shop and on to customers.', [0,1]),
    ]:
        monkeypatch.setattr('services.concept_groups.provider_json',
            lambda *args, text=meaning, ids=indices: {'groups':[{'label':'Storage','meaning':text,'indices':ids}]})
        result=group_concepts('fruit',{'directions':members},'fixture','test','fixture',overview=True)
        assert result['origin'] != 'AI-organized source concepts'
        assert {s['id'] for g in result['directions'] for s in g['sources']} == {'a','b'}
