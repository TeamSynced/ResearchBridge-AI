from services.demo_guard import EXPIRY, guarded_overview


def test_cache_limits_and_expiry(tmp_path, monkeypatch):
    monkeypatch.setenv('RB_DEMO_DB', str(tmp_path / 'demo.sqlite3'))
    monkeypatch.setattr('services.demo_guard.time.time', lambda: EXPIRY - 3600)
    calls = []
    def generate():
        calls.append(1)
        return [{'meaning': 'Fixture', 'sources': []}]
    def request(visitor, query):
        return guarded_overview(visitor, 'fixture', 'test', query, [], generate)
    assert request('one', 'same')
    assert request('two', 'same')
    assert len(calls) == 1
    for i in range(9):
        assert request('one', str(i))
    assert request('one', 'blocked') == []
    assert request('one', 'same')
    monkeypatch.setattr('services.demo_guard.time.time', lambda: EXPIRY)
    assert request('one', 'same') == []
    assert len(calls) == 10


def test_app_allowance_survives_new_visitors(tmp_path, monkeypatch):
    monkeypatch.setenv('RB_DEMO_DB', str(tmp_path / 'demo.sqlite3'))
    monkeypatch.setattr('services.demo_guard.time.time', lambda: EXPIRY - 3600)
    for i in range(50):
        assert guarded_overview(str(i), 'fixture', 'test', str(i), [], lambda: [1])
    assert guarded_overview('new', 'fixture', 'test', 'new', [], lambda: [1]) == []
