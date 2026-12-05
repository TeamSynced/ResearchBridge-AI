from concurrent.futures import Future
from pathlib import Path
from unittest.mock import patch
import pytest
from streamlit.testing.v1 import AppTest
from services import paper_lookup
from services.scholarly import base_record

SCREEN=str(Path(__file__).resolve().parents[1]/'screens'/'paper_reader.py')


def test_any_field_can_start_a_lookup_and_doi_is_exact():
    assert paper_lookup.lookup_query(abstract='Fruit storage temperatures reduce food waste')['query']
    assert paper_lookup.lookup_query(authors='Smith',year='2020')['query']=='Smith 2020'
    fields=paper_lookup.lookup_query(url='https://publisher.test/article/10.1234/EXAMPLE')
    assert fields['doi']=='https://doi.org/10.1234/example'
    right={**base_record('one','Correct paper','Fixture'),'doi':'10.1234/example'}
    wrong={**base_record('two','Wrong paper','Fixture'),'doi':'10.1234/other'}
    assert paper_lookup.matches(fields,[right,wrong])==[right]
    with pytest.raises(ValueError):
        paper_lookup.lookup_query()


def test_title_only_lookup_loads_real_record_into_guided_reader():
    row=base_record('source-paper','Fruit storage and packaging','Fixture')
    row['abstract']=' '.join(['We compared fruit storage temperatures and packaging conditions and measured weight loss over fourteen days.']*3)
    row.update(authors=['Example Author'],doi='https://doi.org/10.1234/fruit',publication_date='2024-01-01')
    job=Future();job.set_result([row])
    app=AppTest.from_file(SCREEN).run()
    app.text_input(key='_paper_reader_title').input('Fruit storage')
    with patch('services.paper_lookup.start',return_value=[job]) as lookup:
        next(button for button in app.button if button.label=='Find paper').click().run()
        assert lookup.call_count==1
        app.button(key='lookup_use_source-paper').click().run()
    loaded=app.session_state['paper_reader']['paper']
    assert loaded.id==row['id']
    assert loaded.abstract==row['abstract']
    assert loaded.authors==row['authors']
    assert loaded.provenance['source']=='Fixture'
    assert not app.exception


def test_missing_abstract_populates_identified_metadata_without_invention():
    row={**base_record('source-paper','Identified paper','Fixture'),'doi':'https://doi.org/10.1234/identified'}
    job=Future();job.set_result([row])
    app=AppTest.from_file(SCREEN).run()
    app.text_input(key='_paper_reader_doi').input('10.1234/identified')
    with patch('services.paper_lookup.start',return_value=[job]):
        next(button for button in app.button if button.label=='Find paper').click().run()
    assert app.session_state['paper_reader']['paper'].title=='Identified paper'
    assert app.session_state['paper_reader']['paper'].abstract==''
    assert not app.exception
