"""Source-grounded learning material for the active paper."""
import re
from services.live_concepts import source_concepts


def prerequisite_cards(paper):
    abstract=paper.get('abstract') or ''
    sentences=[s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+',abstract) if s.strip()]
    record={**paper,'topics':list(paper.get('topics') or []),'keywords':list(paper.get('keywords') or [])}
    concepts=source_concepts('',[record],limit=30)['directions']
    cards=[]
    used=set()
    for concept in concepts:
        label=concept['label']
        passage=next((s for s in sentences if label.casefold() in s.casefold()),None)
        if not passage or passage in used:
            continue
        cards.append({'title':label,'passage':passage})
        used.add(passage)
        if len(cards)==5:
            break
    return cards
