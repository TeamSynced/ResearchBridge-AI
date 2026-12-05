"""Private per-vault PDF attachments, rendered locally with selectable text layers."""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from io import BytesIO
import streamlit as st
from services.papers import doi_url
from services.vault_store import valid_token

ROOT=Path(__file__).resolve().parents[1]/'.researchbridge'/'attachments'
MAX_BYTES=25*1024*1024
MAX_PAGES=120


def paper_key(paper):
    return doi_url(paper.get('doi')) or paper['id']


def _folder(vault,digest):
    if not valid_token(vault) or not re.fullmatch(r'[0-9a-f]{64}',digest):
        raise ValueError('Invalid attachment reference.')
    return ROOT/vault/digest


def store(vault,paper,data,filename):
    import pymupdf
    if not data or len(data)>MAX_BYTES or not data.lstrip().startswith(b'%PDF-'):
        raise ValueError('Choose a PDF smaller than 25 MB.')
    digest=sha256(data).hexdigest()
    folder=_folder(vault,digest)
    try:
        with pymupdf.open(stream=data,filetype='pdf') as document:
            if document.needs_pass:
                raise ValueError('Unlock this PDF before attaching it.')
            if not 1<=len(document)<=MAX_PAGES:
                raise ValueError('Choose a PDF with 1–120 pages.')
            pages=[]
            for page in document:
                lines=[]
                for block in page.get_text('dict',flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES).get('blocks',[]):
                    for line in block.get('lines',[]):
                        spans=line.get('spans',[])
                        text=''.join(span.get('text','') for span in spans)
                        if text.strip():
                            lines.append({'text':text,'bbox':list(line['bbox']),
                                'size':max((span.get('size',10) for span in spans),default=10)})
                pages.append({'width':page.rect.width,'height':page.rect.height,'lines':lines,
                              'text':page.get_text('text')})
            metadata={'digest':digest,'name':Path(filename.replace('\\','/')).name[:150] or 'paper.pdf',
                      'size':len(data),'pages':len(pages),'has_text':any(p['text'].strip() for p in pages)}
        folder=_folder(vault,digest);folder.mkdir(parents=True,exist_ok=True,mode=0o700)
        for name,content in [('paper.pdf',data),('pages.json',json.dumps(pages).encode())]:
            target=folder/name
            with target.open('wb') as handle: handle.write(content)
            os.chmod(target,0o600)
        return metadata
    except ValueError:
        raise
    except Exception as error:
        raise ValueError('This PDF could not be opened. Try downloading it again.') from error


def attachment(paper):
    return st.session_state.get('pdf_attachments',{}).get(paper_key(paper))


def apply(paper):
    metadata=attachment(paper)
    if not metadata: return paper
    try:
        pages=json.loads((_folder(st.session_state.vault_id,metadata['digest'])/'pages.json').read_text())
        text='\n\n'.join(page['text'] for page in pages)
    except (OSError,ValueError,KeyError):
        return paper
    return {**paper,**({'abstract':text,'content_scope':'Attached PDF · full document text'} if text.strip() else {}),
            'pdf_attachment':metadata}


@st.cache_data(show_spinner=False,max_entries=4,ttl=3600)
def rendered(vault,digest):
    import pymupdf
    folder=_folder(vault,digest)
    pages=json.loads((folder/'pages.json').read_text())
    output=[]
    with pymupdf.open(folder/'paper.pdf') as document:
        for index,page in enumerate(document):
            target=folder/('page-'+str(index)+'.jpg')
            if not target.exists():
                scale=min(1100/max(page.rect.width,1),1600/max(page.rect.height,1),2)
                pixmap=page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False)
                target.write_bytes(pixmap.tobytes('jpg',jpg_quality=85))
                os.chmod(target,0o600)
            output.append({**pages[index],'image':base64.b64encode(target.read_bytes()).decode()})
    return output


def viewer_data(paper):
    metadata=attachment(paper)
    if not metadata:return None
    try:
        return {**metadata,'pages':rendered(st.session_state.vault_id,metadata['digest'])}
    except (OSError,ValueError,KeyError):
        return None
