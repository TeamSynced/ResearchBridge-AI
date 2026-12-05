"""Extract traceable concept phrases from any live scholarly search sample."""
import re
from collections import Counter,defaultdict
from services.ranking import STOP,query_from_question

# Language filtering only: no topic-specific suggestion dictionaries.
FILLER=set(STOP)|set('study studies research results conclusion conclusions methods method background objective objectives purpose introduction using used based analysis effects effect approach paper article figure table abstract copyright reserved rights significantly significant investigate investigated investigation different among between within during through these those their which where however therefore also demonstrate demonstrated proposed present presents not all any some such each both other only very more most less many much can could may might should would will must has have had been being into than then there here this that with without'.split())
FILLER.update('from via obtained receiving received potential improve improves improved improving support supports supporting develop develops developed development application applications compared including include includes respectively evaluated examined assessed determined assess evaluate examine determine'.split())


def source_concepts(question,records,limit=12):
    query_words=set(re.findall(r'[a-z]+',question.lower()))
    counts=Counter();support=defaultdict(list);display={}
    for record in records:
        if record.get('is_retracted') is True:continue
        candidates=set()
        for term in (record.get('topics') or [])+(record.get('keywords') or []):
            if isinstance(term,str) and 3<=len(term)<=55:candidates.add(term.strip())
        text=' '.join([record.get('title') or '',(record.get('abstract') or '')[:1600]])
        # Extract short contiguous phrases, separated by punctuation and stopwords.
        runs=re.split(r'[^a-zA-Z -]+',text)
        for run in runs:
            # Keep short words in place so "food in a container" never becomes
            # the invented contiguous phrase "food container".
            words=re.findall(r'[A-Za-z][A-Za-z-]*',run)
            for n in (2,3):
                for i in range(len(words)-n+1):
                    phrase=words[i:i+n]
                    if any(len(w)<3 or w.lower() in FILLER for w in phrase):continue
                    if len(' '.join(phrase))<=50:candidates.add(' '.join(phrase))
        seen=set()
        for term in candidates:
            key=term.casefold()
            tokens=set(re.findall(r'[a-z]+',key))
            if not tokens-query_words or key in seen or any(word in FILLER for word in key.split()):continue
            seen.add(key);display.setdefault(key,term);counts[key]+=1
            support[key].append({'id':record['id'],'title':record.get('title',''),'context':re.sub(r'\s+',' ',record.get('abstract') or '')[:1400],'url':record.get('paper_url') or record.get('oa_url')})
    metadata={term.casefold() for record in records
              for term in [*(record.get('topics') or []),*(record.get('keywords') or [])] if isinstance(term,str)}
    title_support=Counter({key:sum(key in source['title'].casefold() for source in support[key]) for key in counts})
    ordered=sorted(counts,key=lambda k:(k not in metadata,-title_support[k],-counts[k],-len(set(k.split())&query_words),len(k),k))
    chosen=[]
    for key in ordered:
        if any(set(key.split())<=set(other.split()) or set(other.split())<=set(key.split()) for other in chosen):continue
        chosen.append(key)
        if len(chosen)>=limit:break
    return {'understanding':'Concepts found in retrieved source records.',
        'clarifying_question':'Which source topics match your intention?',
        'directions':[{'label':display[key].capitalize(),'query':query_from_question(question)+' '+key,
            'meaning':f'Explore {display[key].lower()}', 'sources':support[key],
            'source_count':counts[key]} for key in chosen],
        'concepts':[],'origin':'Live source-derived concepts'}
