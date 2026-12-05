from services.paper_learning import prerequisite_cards


def test_prerequisites_only_quote_the_selected_paper():
    paper={'id':'fruit','title':'Fruit storage','abstract':
        'Cold storage preserves fruit during transport. Protective packaging limits bruising during handling.',
        'keywords':['Cold storage','Protective packaging']}
    cards=prerequisite_cards(paper)
    assert cards
    assert all(card['passage'] in paper['abstract'] for card in cards)
    assert all(card['title'].casefold() in card['passage'].casefold() for card in cards)
    other={'id':'other','title':'Ocean sensors','abstract':'Marine sensors record ocean temperatures over time.'}
    assert all('fruit' not in card['passage'].lower() for card in prerequisite_cards(other))
