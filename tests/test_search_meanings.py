from streamlit.testing.v1 import AppTest

from services.scholarly import crossref_record


def _sources():
    records = [crossref_record({'DOI': f'10.1234/{i}', 'title': [title]})
               for i, title in enumerate(('Contamination in fruit', 'Cold storage', 'Protective coatings'))]
    directions = [{'label': record['title'], 'query': record['title'].lower(),
                   'meaning': record['title'], 'sources': [{'id': record['id'], 'title': record['title']}]}
                  for record in records]
    return records, directions


def _open_board(app):
    next(button for button in app.button if button.label == 'Turn into search').click().run()
    assert not app.exception


def test_optional_meanings_focus_bubbles_and_reset_when_question_changes(submit_topic):
    records, directions = _sources()
    app = AppTest.from_file('../app.py').run()
    submit_topic(app, 'banana safety', records, directions)
    app.checkbox(key='search_meaning_0').check().run()
    app.checkbox(key='search_meaning_1').check().run()
    _open_board(app)
    assert app.session_state['discovery_plan']['origin'] == 'User-selected search meanings'
    retained = app.session_state['selected_source_batches']['banana safety']
    assert [record['id'] for record in retained] == [record['id'] for record in records[:2]]
    submit_topic(app, 'plant health', records, directions)
    assert len(app.checkbox) == len(directions)
    assert not any(c.value for c in app.checkbox if c.key.startswith('search_meaning_'))


def test_no_meaning_selected_still_searches(submit_topic):
    records, directions = _sources()
    app = AppTest.from_file('../app.py').run()
    submit_topic(app, 'banana safety', records, directions)
    _open_board(app)
    next(button for button in app.button if button.label == 'Find real papers →').click().run()
    assert {paper['id'] for paper in app.session_state['papers']} == {record['id'] for record in records}
    assert not app.exception


def test_submit_closes_panel_and_keeps_choices_for_revision(submit_topic):
    records, directions = _sources()
    app = AppTest.from_file('../app.py').run()
    submit_topic(app, 'banana safety', records, directions)
    app.checkbox(key='search_meaning_0').check().run()
    _open_board(app)
    assert app.session_state['search_panel_revision'] == 1
    assert app.text_input(key='question').value == 'banana safety'
    assert app.checkbox(key='search_meaning_0').value
    app.checkbox(key='search_meaning_1').check().run()
    _open_board(app)
    assert app.session_state['search_panel_revision'] == 2
    retained = app.session_state['selected_source_batches']['banana safety']
    assert [record['id'] for record in retained] == [record['id'] for record in records[:2]]


def test_refining_checkboxes_keeps_combination_even_if_meaning_is_unchecked(submit_topic):
    records, directions = _sources()
    app = AppTest.from_file('../app.py').run()
    app.session_state['use_local_ai'] = False
    submit_topic(app, 'banana safety', records, directions)
    app.checkbox(key='search_meaning_0').check().run()
    app.checkbox(key='search_meaning_1').check().run()
    _open_board(app)
    selected = [direction['label'] for direction in directions[:2]]
    app.session_state['concept_canvas'] = {'edges': [selected], 'nonce': 1}
    app.run()
    app.checkbox(key='search_meaning_1').uncheck().run()
    app.checkbox(key='search_meaning_2').check().run()
    _open_board(app)
    assert app.session_state['concept_edges'] == [selected]
    assert app.session_state['selected_directions'] == selected
    assert selected[1] in [direction['label'] for direction in app.session_state['discovery_plan']['directions']]
    retained = app.session_state['selected_source_batches']['banana safety']
    assert [record['id'] for record in retained] == [records[0]['id'], records[2]['id']]
