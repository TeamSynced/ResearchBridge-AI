from unittest.mock import MagicMock,patch
from services.web_discovery import search_web,category


def test_parse_source_links_and_label_snippets():
    html='<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.edu%2Fstorage">Storage research</a><a class="result__snippet">Food storage <b>guidance</b>.</a>'
    response=MagicMock();response.__enter__.return_value.read.return_value=html.encode()
    with patch('services.web_discovery.urlopen',return_value=response):records=search_web('storage')
    assert records[0]['paper_url']=='https://example.edu/storage'
    assert records[0]['paper_type']=='University article'
    assert records[0]['abstract']=='Food storage guidance.'
    assert 'snippet' in records[0]['content_scope']


def test_domain_category_is_not_based_on_substring():
    assert category('https://food.gov.uk/page')=='Official guidance'
    assert category('https://fake.edu.evil.com/page')=='Web article'
