from io import BytesIO
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from services import pdf_attachments as pdfs


def make_pdf(text='This attached paper compares fruit storage. Results showed improved freshness.'):
    import pymupdf
    document=pymupdf.open();page=document.new_page(width=420,height=595)
    page.insert_text((35,60),'PDF reading fixture',fontsize=18)
    page.insert_textbox((35,95,385,500),text,fontsize=12)
    document.new_page(width=420,height=595).insert_text((35,60),'Second page: methods and limitations.',fontsize=14)
    content=document.tobytes();document.close();return content


def test_private_pdf_validation_render_and_replacement(tmp_path,monkeypatch):
    monkeypatch.setattr(pdfs,'ROOT',tmp_path)
    token='pdf-test-vault-12345678901234';paper={'id':'paper','title':'Fruit storage','doi':'10.1234/fruit'}
    first=pdfs.store(token,paper,make_pdf(),'../../my-paper.pdf')
    assert first['pages']==2 and first['has_text']
    assert first['name']=='my-paper.pdf'
    rendered=pdfs.rendered(token,first['digest'])
    assert len(rendered)==2
    assert 'fruit storage' in rendered[0]['text']
    assert rendered[0]['image'] and rendered[0]['lines']
    assert all(len(line['bbox'])==4 for line in rendered[0]['lines'])
    replacement=pdfs.store(token,paper,make_pdf('A different attachment with updated findings.'),'new.pdf')
    assert replacement['digest']!=first['digest']
    with pytest.raises(ValueError):pdfs.store(token,paper,b'not a PDF','fake.pdf')
    with pytest.raises(ValueError):pdfs.store('../outside',paper,make_pdf(),'paper.pdf')
    assert pdfs.paper_key({**paper,'id':'other-provider'})==pdfs.paper_key(paper)


def test_attachment_updates_learning_text_and_embedded_viewer(tmp_path,monkeypatch):
    monkeypatch.setattr(pdfs,'ROOT',tmp_path)
    app=AppTest.from_string('''
import streamlit as st
from services.vault_session import initialize_vault
from services.pdf_attachments import store,paper_key
from screens.paper_reader import load_retrieved_paper,render_journal_reader
initialize_vault()
paper={'id':'fixture','title':'A PDF paper','abstract':''}
if 'fixture_pdf' in st.session_state:
    meta=store(st.session_state.vault_id,paper,st.session_state.fixture_pdf,'attached.pdf')
    st.session_state.pdf_attachments={paper_key(paper):meta}
    load_retrieved_paper(paper,allow_missing=True)
render_journal_reader(lambda record: st.write(record['title']))
''').run()
    app.session_state['fixture_pdf']=make_pdf()
    app.run()
    app.button(key='guided_select_notes').click().run()
    assert not app.exception
    assert 'fruit storage' in app.session_state['paper_reader']['paper'].abstract
    assert app.session_state['paper_reader']['paper'].content_scope.startswith('Attached PDF')
    iframe=app.get('iframe')[0].proto.srcdoc
    assert 'PDF reading fixture' in iframe
    assert 'data:image/jpeg;base64,' in iframe
    assert 'pdf-note-mark' in iframe
