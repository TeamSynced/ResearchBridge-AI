"""Keep UI tests offline; live preview retrieval is tested through its signals."""
import pytest


@pytest.fixture(autouse=True)
def offline_topic_preview(monkeypatch,tmp_path):
    monkeypatch.setattr('screens.home.preview_topic_sample',lambda question,plan: [])
    monkeypatch.setattr('screens.home.retrieve_background',lambda query: [])
    monkeypatch.setattr('screens.home.local_ai_ready',lambda:False)
    monkeypatch.setattr('services.discover_session.start_sources',lambda *args: [])
    monkeypatch.setattr('services.discover_session.enhance',lambda *args: [])
    import screens.home as home
    home.retrieve_web.clear()
    original=home.retrieve_web
    monkeypatch.setattr('services.web_discovery.search_web',lambda *args,**kwargs: [])
    monkeypatch.setenv('RB_VAULT_DB',str(tmp_path/'vault.sqlite3'))
    yield
    original.clear()
