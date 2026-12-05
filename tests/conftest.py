"""Keep UI tests offline; live preview retrieval is tested through its signals."""
from concurrent.futures import Future

import pytest


@pytest.fixture(autouse=True)
def offline_topic_preview(monkeypatch,tmp_path):
    monkeypatch.setattr('screens.home.preview_topic_sample',lambda question,plan: [])
    monkeypatch.setattr('screens.home.retrieve_background',lambda query: [])
    monkeypatch.setattr('screens.home.local_ai_ready',lambda:False)
    monkeypatch.setattr('services.discover_session.start_sources',lambda *args: [])
    monkeypatch.setattr('services.local_ai.available',lambda:False)
    monkeypatch.setattr('services.discover_session.protected_overview',lambda *args:[])
    import screens.home as home
    home.retrieve_web.clear()
    original=home.retrieve_web
    monkeypatch.setattr('services.web_discovery.search_web',lambda *args,**kwargs: [])
    monkeypatch.setenv('RB_VAULT_DB',str(tmp_path/'vault.sqlite3'))
    yield
    original.clear()


@pytest.fixture
def submit_topic(monkeypatch):
    """Submit the Discover form with deterministic source responses."""
    def submit(app, question, records, directions=None):
        job = Future()
        job.set_result(records)
        with monkeypatch.context() as discovery:
            discovery.setattr('services.discover_session.start_sources', lambda *args: [job])
            if directions is not None:
                discovery.setattr('services.discover_session.initial_choices',
                                   lambda *args: ({'directions': []}, directions))
            app.text_input(key='question').input(question)
            app.button(key='FormSubmitter:topic_query_form-→').click().run()
    return submit
