from services.source_preferences import valid_domain
from unittest.mock import patch


def test_source_domain_validation():
    assert valid_domain('https://www.example.edu/path')=='www.example.edu'
    assert valid_domain('example.gov.uk')=='example.gov.uk'
    for value in ['localhost','127.0.0.1','https://10.0.0.2','bad domain','example.com OR other']:
        assert valid_domain(value) is None


def test_app_web_path_never_passes_paid_api_credentials():
    from screens.home import retrieve_web
    retrieve_web.clear()
    with patch('services.web_discovery.search_web',return_value=[]) as search:
        retrieve_web('free verification')
        search.assert_called_once_with('free verification')
