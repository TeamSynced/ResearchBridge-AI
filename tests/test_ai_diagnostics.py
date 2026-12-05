from services.ai_diagnostics import report


def test_diagnostics_only_emit_allowlisted_codes(caplog):
    report('quota_reached')
    report('secret-token-and-private-prompt')
    assert 'quota_reached' in caplog.text
    assert 'invalid_output' in caplog.text
    assert 'secret-token' not in caplog.text
    assert 'private-prompt' not in caplog.text
