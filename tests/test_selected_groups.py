from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services.scholarly import crossref_record


def test_checked_group_keeps_exact_matching_records_until_final_results():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    first=crossref_record({'DOI':'10.1234/food','title':['Food contamination during storage'],'subject':['Food contamination']})
    second=crossref_record({'DOI':'10.1234/other','title':['Satellite orbit tracking'],'subject':['Satellite tracking']})
    choices={'origin':'AI-organized source concepts','directions':[{
        'label':'Food contamination','meaning':'Food contamination during storage and handling, including common ways it can enter food.',
        'query':'food contamination storage','sources':[{'id':first['id'],'title':first['title']}]}]}
    with patch('screens.home.preview_topic_sample',return_value=[first,second]), \
         patch('services.concept_groups.group_concepts',return_value=choices):
        app.text_input(key='question').input('food')
        next(button for button in app.button if button.label=='→' and 'FormSubmitter' in button.key).click().run()
        app.checkbox(key='search_meaning_0').check().run()
        next(b for b in app.button if b.label=='Turn into search').click().run()
    retained=app.session_state['selected_source_batches']['food']
    assert retained and len(retained)<2
    app.session_state['selected_directions']=[]
    app.session_state['saved_combos']=[{
        'name':'Demo backup','query':app.session_state['query'],'topic':app.session_state['topic'],
        'selected':[],'year_filter':'Any year','papers':[],'reading_ids':[]}]
    app.session_state['active_combo_id']=0
    app.run()
    with patch('screens.home.retrieve',side_effect=AssertionError('Must use selected records')):
        next(b for b in app.button if b.label=='Find real papers →').click().run()
    assert not app.exception
    assert {p['id'] for p in app.session_state['papers']}=={p['id'] for p in retained}
    assert {p['id'] for p in app.session_state['saved_combos'][0]['papers']}=={p['id'] for p in retained}
