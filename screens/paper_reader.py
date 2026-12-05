"""Session-only guided reading of a student-supplied paper abstract."""

import ipaddress
import re
from dataclasses import asdict
from copy import deepcopy
from urllib.parse import urlsplit
from uuid import uuid4
from time import time
from html import escape

import streamlit as st

from models.schemas import Paper
from services.paper_reader import (
    MIN_ABSTRACT_WORDS,
    REFLECTION_PROMPTS,
    excerpt_matches,
    validate_paper_input,
)


def _safe_original_url(value: object) -> bool:
    """Validate a manual link locally without resolving its destination."""
    if not isinstance(value, str) or not value:
        return False
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        return False
    if "\\" in value or re.search(r"%(?![0-9a-fA-F]{2})|%0[ad]", value, re.IGNORECASE):
        return False
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        if parsed.netloc.endswith(":") or (
            parsed.port is not None and not 1 <= parsed.port <= 65535
        ):
            return False

        host = parsed.hostname.rstrip(".")
        if ":" in host or re.fullmatch(r"[0-9.]+", host):
            ipaddress.ip_address(host)
        else:
            host = host.encode("idna").decode("ascii")
            label_pattern = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
            if len(host) > 253 or any(
                not re.fullmatch(label_pattern, label) for label in host.split(".")
            ):
                return False
    except ValueError:
        return False
    return True


def _new_reader_state() -> dict:
    return {
        "paper": None,
        "draft": {
            prompt.id: {"answer": "", "excerpt": "", "not_stated": False}
            for prompt in REFLECTION_PROMPTS
        },
        "saved_reflections": None,
    }


def load_retrieved_paper(record: dict, *, allow_missing=False) -> None:
    """Open a real discovery record in the existing guided reader."""
    from services.pdf_attachments import apply as attached_record
    record=attached_record(record)
    errors = validate_paper_input(record.get("title"), record.get("abstract"))
    if errors and not allow_missing:
        raise ValueError(errors[0])
    current = st.session_state.get("paper_reader")
    current_paper = current["paper"] if current else None
    paper_id = record["id"]
    history=st.session_state.setdefault('reading_history',{})
    from services.papers import doi_url
    identifier=doi_url(record.get('doi'))
    if identifier:
        existing=next((key for key,item in history.items()
                       if doi_url(item.get('record',{}).get('doi'))==identifier),None)
        if existing:
            paper_id=existing
            record={**record,'id':paper_id}
    entry=history.setdefault(paper_id,{})
    previous=entry.get('record',{})
    # Reopening an older Library copy must not erase text already retrieved.
    record={**previous,**record}
    if not record.get('abstract') and previous.get('abstract'):
        record['abstract']=previous['abstract']
        record['content_scope']=previous.get('content_scope')
    entry.update(record=deepcopy(record),opened=time())
    if len(history)>100:
        oldest=min(history,key=lambda key:history[key]['opened'])
        history.pop(oldest)

    if current_paper and current_paper.id == paper_id and current_paper.abstract == (record.get("abstract") or "") and current_paper.content_scope == record.get("content_scope"):
        return

    # Keep inactive retrieved papers separate from the active reader so Reset
    # can discard the open paper without affecting work on other papers.
    inactive = st.session_state.setdefault("paper_reader_inactive", {})
    state = current if current_paper and current_paper.id == paper_id else inactive.pop(paper_id, None)
    if state is None:
        state = _new_reader_state()
    state["paper"] = Paper(
            id=paper_id, title=record["title"], abstract=record.get("abstract") or "",
            authors=record.get("authors"), doi=record.get("doi"),
            publication_date=record.get("publication_date"),
            source_name=record.get("source_name"), paper_url=record.get("paper_url"),
            oa_url=record.get("oa_url"), paper_type=record.get("paper_type"),
            content_scope=record.get("content_scope"),
            is_retracted=record.get("is_retracted"),
            retrieved_at=record.get("retrieved_at"), provenance=record.get("provenance"),
        )
    if current_paper and current_paper.id != paper_id and not current_paper.id.startswith("manual:"):
        inactive[current_paper.id] = current
    elif current_paper and current_paper.id != paper_id:
        st.session_state["paper_reader_manual"] = current
    if entry.get('draft'):
        state['draft']=deepcopy(entry['draft'])
    st.session_state["paper_reader"] = state
    select_tool(entry.get('tool'))
    for key in list(st.session_state):
        if key.startswith("_paper_reader_"):
            st.session_state.pop(key, None)


def open_manual_reader() -> None:
    current = st.session_state.get("paper_reader")
    paper = current.get("paper") if current else None
    if paper and not paper.id.startswith("manual:"):
        st.session_state.setdefault("paper_reader_inactive", {})[paper.id] = current
        _reset_reader()
    if not st.session_state.get("paper_reader") and "paper_reader_manual" in st.session_state:
        st.session_state["paper_reader"] = st.session_state.pop("paper_reader_manual")
    select_tool()
    st.session_state.pop("guided_picker", None)
    st.session_state.pop("manual_picker", None)
    st.session_state.update(ui_step="Guided reading", guided_standalone=True, nav_panel_open=False)


def _reset_reader() -> None:
    """Discard only this reader's state, on an explicit reset action."""
    st.session_state.pop("paper_reader", None)
    st.session_state.pop('reader_lookup',None)
    for key in list(st.session_state):
        if key.startswith("_paper_reader_"):
            st.session_state.pop(key, None)


def _update_reflection(prompt_id: str, field: str, widget_key: str) -> None:
    state=st.session_state["paper_reader"]
    state["draft"][prompt_id][field]=st.session_state[widget_key]
    entry=st.session_state.get('reading_history',{}).get(state['paper'].id)
    if entry is not None:
        entry['draft']=deepcopy(state['draft'])


def _show_source_match(abstract: str, excerpt: str) -> None:
    if excerpt_matches(abstract, excerpt):
        st.caption("Source-matching check: excerpt found in the supplied abstract.")
    else:
        st.caption("Source-matching check: excerpt not found in the supplied abstract.")


def _render_saved_review(paper: Paper, reflections: dict) -> None:
    st.subheader("Saved reflection review")
    for prompt in REFLECTION_PROMPTS:
        reflection = reflections[prompt.id]
        with st.expander(prompt.title, expanded=True):
            if reflection["not_stated"]:
                st.write("Not stated in the abstract")
                continue
            st.write("Your answer")
            st.text(reflection["answer"] or "Not answered yet")
            if reflection["excerpt"].strip():
                st.write("Supporting excerpt")
                st.text(reflection["excerpt"])
                _show_source_match(paper.abstract, reflection["excerpt"])
            else:
                st.caption("No supporting excerpt provided.")


def render_paper_reader() -> None:
    """Render loading, editable reflections, and a persistent saved review."""
    st.title("Guided Research Paper Reading")
    st.caption(
        "Guided, rule-based demo. No AI is used and correctness is not "
        "automatically assessed. Work is kept only in this Streamlit session."
    )
    state = st.session_state.setdefault("paper_reader", _new_reader_state())
    if state["paper"] is None:
        _load_form(state)
        return
    _document(state["paper"])
    _reflections(state)


def _load_form(state):
    with st.form("paper_reader_load"):
        title = st.text_input("Paper title", key="_paper_reader_title")
        abstract = st.text_area(
            "Paste the abstract",
            height=220,
            help=f"Use at least {MIN_ABSTRACT_WORDS} words containing letters. "
            "This is a length check, not a scientific quality check.",
            key="_paper_reader_abstract",
        )
        st.caption("Optional metadata is supplied by you and remains unverified.")
        original_url = st.text_input(
            "Original paper URL (optional)", key="_paper_reader_url"
        )
        doi = st.text_input("DOI (optional)", key="_paper_reader_doi")
        authors = st.text_input(
            "Authors (optional, separate with semicolons)", key="_paper_reader_authors"
        )
        year = st.text_input("Publication year (optional)", key="_paper_reader_year")
        actions=st.columns([1,1],gap='small')
        find=actions[0].form_submit_button('Find paper',icon=':material/search:',help='Look up the fields you entered in public scholarly sources')
        start = actions[1].form_submit_button("Start Reading")
    if find:
        from services import paper_lookup
        try:
            fields=paper_lookup.lookup_query(title,abstract,original_url,doi,authors,year)
        except ValueError as error:
            st.error(str(error))
        else:
            previous=st.session_state.get('reader_lookup',{})
            for job in previous.get('jobs',[]):
                job.cancel()
            st.session_state.reader_lookup=dict(fields=fields,jobs=paper_lookup.start(fields),seen=set(),records={})
    _lookup_matches()
    if start:
        errors = validate_paper_input(title, abstract)
        original_url = original_url.strip()
        year = year.strip()
        if original_url and not _safe_original_url(original_url):
            errors.append("Enter a valid HTTP or HTTPS original paper URL without credentials.")
        if year and not re.fullmatch(r"[1-9][0-9]{3}", year):
            errors.append("Enter a four-digit publication year, or leave it blank.")
        if errors:
            for error in errors:
                st.error(error)
        else:
            st.session_state.pop('reader_lookup',None)
            state["paper"] = Paper(
                id=f"manual:{uuid4()}",
                title=title.strip(),
                abstract=abstract,
                paper_url=original_url or None,
                doi=doi.strip() or None,
                authors=[name.strip() for name in authors.split(";") if name.strip()] or None,
                publication_date=year or None,
                source_name="Manual entry",
                provenance={"origin": "user_provided", "verification": "unverified"},
            )
            st.rerun()


def _use_lookup_match(record):
    load_retrieved_paper(record, allow_missing=True)
    active=st.session_state['paper_reader']['paper']
    st.session_state.reader_id=active.id
    st.session_state.setdefault('reading_catalog',{})[active.id]=st.session_state['reading_history'][active.id]['record']
    st.session_state.guided_standalone=True
    st.session_state.pop('guided_picker',None)
    st.session_state.pop('manual_picker',None)
    st.session_state.pop('reader_lookup',None)


def start_reader_lookup(value):
    from services import paper_lookup
    text=value.strip()
    if not text:
        return
    is_link=text.startswith(('https://','http://')) or text.startswith('10.')
    is_abstract=not is_link and len(text.split())>=20
    fields=paper_lookup.lookup_query(
        title='' if is_link or is_abstract else text,
        url=text if is_link else '', abstract=text if is_abstract else '')
    for job in st.session_state.get('reader_lookup',{}).get('jobs',[]):
        job.cancel()
    st.session_state.reader_lookup=dict(fields=fields,jobs=paper_lookup.start(fields),
        seen=set(),records={},submitted_abstract=text if is_abstract else '')
    if is_abstract:
        load_retrieved_paper({'id':'manual:'+str(uuid4()),'title':'Pasted abstract',
                            'abstract':text,'source_name':'User-provided text'},allow_missing=True)


def _lookup_matches():
    from services import paper_lookup,discover_session
    if notice:=st.session_state.pop('lookup_notice',None):
        st.info(notice)
    lookup=st.session_state.get('reader_lookup')
    if not lookup:
        return
    ready=[job for job in lookup['jobs'] if job.done() and job not in lookup['seen']]
    lookup['seen'].update(ready)
    lookup['records'].update({row['id']:row for row in discover_session.collect(ready)})
    rows=paper_lookup.matches(lookup['fields'],lookup['records'].values())
    pending=[job for job in lookup['jobs'] if job not in lookup['seen']]
    if pending:
        from screens.home import poll_discovery
        poll_discovery(pending,[],not rows)
    if rows and not pending:
        exact=lookup['fields'].get('doi') or (
            lookup['fields'].get('title') and
            re.sub(r'\W+','',rows[0]['title'].casefold()) ==
            re.sub(r'\W+','',lookup['fields']['title'].casefold()))
        if exact and len(rows)==1:
            _use_lookup_match(rows[0])
            st.rerun()
    if not rows and not pending:
        st.info('No matching source found. Try a more complete title or DOI link. Any submitted abstract remains readable.')
    for row in rows:
        with st.container(border=True,gap='xxsmall'):
            st.markdown('**'+row['title']+'**')
            st.caption(' · '.join(filter(None,[row.get('source_name'),row.get('publication_date')])))
            st.button('Use this paper',key='lookup_use_'+row['id'],on_click=_use_lookup_match,args=(row,))


def _document(paper):
    st.subheader(paper.title)
    from services.paper_metadata import metadata_rows
    source=st.session_state.get('reading_history',{}).get(paper.id,{}).get('record') or asdict(paper)
    rows=metadata_rows(source)
    def linked_value(label,value):
        if label=='DOI':
            from services.papers import doi_url
            url=doi_url(value)
            if url:
                return '<a href="'+escape(url,quote=True)+'" target="_blank" rel="noopener noreferrer">'+escape(value.removeprefix('https://doi.org/'))+'</a>'
        parts=[]
        cursor=0
        for match in re.finditer(r'https?://[^\s<>]+',value):
            parts.append(escape(value[cursor:match.start()]))
            url=match.group()
            parts.append('<a href="'+escape(url,quote=True)+'" target="_blank" rel="noopener noreferrer">'+escape(url)+'</a>' if _safe_original_url(url) else escape(url))
            cursor=match.end()
        parts.append(escape(value[cursor:]))
        return ''.join(parts)
    body=''.join('<tr><th scope="row">'+escape(label)+'</th><td>'+linked_value(label,value)+'</td></tr>' for label,value in rows)
    st.html("""<style>
.paper-metadata {width:100%;border-collapse:collapse;margin:8px 0 16px;font:14px/1.45 var(--ui,sans-serif);table-layout:fixed;}
.paper-metadata th {width:190px;color:#78695c;font-weight:500;text-align:left;vertical-align:top;padding:6px 14px 6px 0;}
.paper-metadata td {padding:6px 0;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere;color:#352a22;} .paper-metadata a {color:#795325;text-decoration:underline;}
@media(max-width:600px){.paper-metadata th{width:130px;}}
</style><table class="paper-metadata"><tbody>"""+body+'</tbody></table>')
    if paper.abstract:
        with st.container(border=True):
            st.caption(paper.content_scope or 'Abstract')
            st.text(paper.abstract)


def _reflections(state):
    paper = state["paper"]
    stored = st.session_state.setdefault("paper_reflections", {})
    if state["saved_reflections"] is None and paper.id in stored:
        state["saved_reflections"] = deepcopy(stored[paper.id])
        if not any(r["answer"] or r["excerpt"] or r["not_stated"] for r in state["draft"].values()):
            state["draft"] = deepcopy(stored[paper.id])

    titles = ("Main idea", "How it was done", "What was found", "What is still unclear")
    questions = (
        "In your own words, what problem does this paper try to solve?",
        "How did the authors investigate it? Explain the approach simply.",
        "What does the abstract actually report? Separate the result from the goal.",
        "What limitation or unanswered question does the abstract mention?",
    )
    selected = st.radio("Reflect on", range(len(REFLECTION_PROMPTS)),
                        format_func=lambda i: titles[i], horizontal=True, key="reflection_focus")
    prompt = REFLECTION_PROMPTS[selected]
    reflection = state["draft"][prompt.id]
    for field in ("answer", "excerpt", "not_stated"):
        st.session_state.setdefault(f"_paper_reader_{prompt.id}_{field}", reflection[field])

    st.markdown("**" + questions[selected] + "**")
    answer_key = f"_paper_reader_{prompt.id}_answer"
    st.text_area("Your reflection", key=answer_key, height=120,
                 label_visibility="collapsed",
                 placeholder="Explain it as if you were telling a classmate.",
                 on_change=_update_reflection, args=(prompt.id, "answer", answer_key))
    unknown_key = f"_paper_reader_{prompt.id}_not_stated"
    st.checkbox("Not stated in the abstract", key=unknown_key,
                on_change=_update_reflection, args=(prompt.id, "not_stated", unknown_key))
    with st.expander("Add a supporting quote"):
        st.text(paper.abstract)
        excerpt_key = f"_paper_reader_{prompt.id}_excerpt"
        st.text_area("Quote from the abstract", key=excerpt_key, height=80,
                     on_change=_update_reflection, args=(prompt.id, "excerpt", excerpt_key))
        if reflection["excerpt"].strip():
            matched = excerpt_matches(paper.abstract, reflection["excerpt"])
            st.caption("Quote found in the abstract." if matched else
                       "This quote does not match the abstract. Check the wording.")

    completed = sum(bool(r["answer"].strip()) or r["not_stated"] for r in state["draft"].values())
    with st.container(horizontal=True, vertical_alignment="center"):
        if st.button("Save reflections", type="primary"):
            state["saved_reflections"] = deepcopy(state["draft"])
            stored[paper.id] = deepcopy(state["draft"])
        st.caption(f"{completed} of 4 completed")
    saved = state["saved_reflections"]
    if saved is not None:
        st.caption("Saved." if saved == state["draft"] else "You have unsaved edits.")
        with st.expander("Your saved reflections"):
            for index, item in enumerate(REFLECTION_PROMPTS):
                entry = saved[item.id]
                if entry["answer"].strip() or entry["not_stated"]:
                    st.markdown("**" + titles[index] + "**")
                    st.text("Not stated in the abstract" if entry["not_stated"] else entry["answer"])


TOOLS = (
    ("check", "Knowledge Check", "Try a short check of your background knowledge."),
    ("prereq", "Prerequisite Cards", "Brush up on the ideas behind the paper."),
    ("reflect", "Guided Reflections", "Connect your interpretation to the abstract."),
    ("assistant", "Learning Assistant", "Work through the abstract with a reading guide."),
    ("notes", "Personal Notes", "Collect questions and connect your notes."),
)


def select_tool(key=None):
    st.session_state.guided_tool = key
    paper=st.session_state.get('paper_reader',{}).get('paper')
    entry=st.session_state.get('reading_history',{}).get(paper.id) if paper else None
    if entry is not None:
        entry['tool']=key
    for other, _, _ in TOOLS:
        st.session_state["disclosure_" + other] = other == key


def _toggle_tool(key):
    select_tool(key if st.session_state["disclosure_" + key] else None)


def render_journal_reader(explain):
    from components.reading_workspace import reading_workspace
    from screens.knowledge_check import render_knowledge_check

    state = st.session_state.setdefault("paper_reader", _new_reader_state())
    _lookup_matches()
    state=st.session_state["paper_reader"]
    paper=state["paper"]
    if paper:
        from services.pdf_attachments import apply as attached_record
        updated=attached_record(asdict(paper))
        if updated.get('abstract')!=paper.abstract or updated.get('content_scope')!=paper.content_scope:
            load_retrieved_paper(updated,allow_missing=True)
            state=st.session_state['paper_reader'];paper=state['paper']
    if paper and not paper.abstract and not st.session_state.get('reader_lookup'):
        attempted=st.session_state.setdefault('reading_content_attempted',set())
        if paper.id not in attempted:
            attempted.add(paper.id)
            from services.reading_content import resolve
            source=st.session_state.get('reading_history',{}).get(paper.id,{}).get('record') or asdict(paper)
            with st.spinner('Finding available text for this paper…'):
                enriched=resolve(source)
            load_retrieved_paper(enriched,allow_missing=True)
            st.session_state.setdefault('reading_catalog',{})[paper.id]=enriched
            state=st.session_state['paper_reader']
            paper=state['paper']
    record=asdict(paper) if paper else None
    if paper:
        with st.expander('Paper details',expanded=False):
            _document(paper)
        with st.container(horizontal=True,gap='small'):
            if _safe_original_url(paper.oa_url or paper.paper_url):
                st.link_button('Open paper',paper.oa_url or paper.paper_url)
            from components.pdf_attachment import control
            control(record,'guided_'+paper.id)

    else:
        st.caption('Choose a saved paper or enter a title, link, or abstract above.')

    st.html("""<style>
.st-key-guided_tool_bar [data-testid="stHorizontalBlock"] {flex-wrap:nowrap!important;gap:12px!important;}
.st-key-guided_tool_bar [data-testid="stColumn"] {min-width:0!important;flex:1 1 0!important;}
.st-key-guided_tool_bar button {
 width:100%!important;height:60px!important;min-height:60px!important;
 padding:8px 10px!important;border:1px solid #b4a48e!important;border-radius:16px!important;
 color:#352a22!important;box-shadow:0 2px 2px #745a2812!important;
}
.st-key-guided_tool_bar button p {
 font-family:var(--ui, sans-serif)!important;font-size:14px!important;line-height:1.25!important;
 white-space:normal!important;word-break:normal!important;overflow-wrap:normal!important;
 margin:0!important;
}
.st-key-tool_check button {background:#f9ebbf!important;}
.st-key-tool_prereq button {background:#f2dfe0!important;}
.st-key-tool_reflect button {background:#e4e8d1!important;}
.st-key-tool_assistant button {background:#e9dfeb!important;}
.st-key-tool_notes button {background:#f7e5d1!important;}
.st-key-guided_tool_bar button[kind="primary"] {background:#79583c!important;color:#fffaf0!important;}
</style>""")
    with st.container(key="guided_tool_bar"):
        columns = st.columns(5, gap="small")
        for column, (key, name, description) in zip(columns, TOOLS):
            with column:
                with st.container(key="tool_" + key):
                    st.button(name, key="guided_select_" + key, help=description,
                              type="primary" if st.session_state.get("guided_tool") == key else "secondary",
                              width="stretch", on_click=select_tool, args=(key,))
    key = st.session_state.get("guided_tool")
    if key:
        with st.container(key="guided_tool_panel", border=True):
            if not paper:
                st.info("Open a paper or paste an abstract to use this tool.")
            elif not paper.abstract and key in ('check','prereq','assistant'):
                st.caption('The public sources did not supply reading text for this paper. Your notes and reflections remain available.')
                if st.button('Retry finding text',key='retry_reading_content'):
                    st.session_state.setdefault('reading_content_attempted',set()).discard(paper.id)
                    st.rerun()
            elif key in ("check", "prereq"):
                render_knowledge_check(record, lessons_only=key == "prereq", embedded=True)
            elif key == "reflect":
                _reflections(state)
            elif key == "assistant":
                st.subheader("Learning Assistant")
                st.write("What question do the authors ask? Which passage describes their method or result?")
                if paper.id.startswith("manual:"):
                    st.caption("Live explanations are available for retrieved research records.")
                else:
                    explain(record)
            elif key == "notes":
                reading_workspace(record, {}, fixed_document=True)

    if 'vault_baseline' in st.session_state:
        from services.vault_session import persist_vault
        persist_vault(fields=('reading_history','paper_reflections'))


if __name__ == "__main__":
    render_paper_reader()
