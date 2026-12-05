"""Extractive reading checks whose answer options come from the active abstract."""
import re

UNKNOWN = 'Not stated in the available abstract'
FOCUSES = {
    'Main problem': (
        ('Which excerpt states the aim or main question?', r'\b(aim|objective|purpose|goal|investigat|examin|evaluat)'),
        ('Which excerpt identifies a gap or problem?', r'\b(gap|lack|unknown|unclear|challenge|problem)'),
        ('Which excerpt explains the background or motivation?', r'\b(background|important|need|motivat|burden|concern)'),
    ),
    'Methods': (
        ('Which excerpt describes the approach used?', r'\b(method|compar|test|analy[sz]|experiment|survey|random|measur)'),
        ('Which excerpt describes the samples or data?', r'\b(sample|participant|patient|dataset|data|recruit|cohort)'),
        ('Which excerpt describes a measurement or evaluation?', r'\b(measur|assess|evaluat|metric|record|observ)'),
    ),
    'Results': (
        ('Which excerpt reports an outcome?', r'\b(result|found|finding|observed|showed|demonstrated|revealed)'),
        ('Which excerpt includes a numerical observation?', r'\d'),
        ('Which excerpt states a conclusion?', r'\b(conclu|suggest|indicat|implicat)'),
    ),
    'Limitations': (
        ('Which excerpt explicitly mentions a limitation?', r'\b(limit|restrict|small sample|short observation)'),
        ('Which excerpt mentions uncertainty?', r'\b(uncertain|unclear|unknown|inconclusive|cannot|could not)'),
        ('Which excerpt identifies future work?', r'\b(future|further|remain|additional|follow.up)'),
    ),
}


def paper_questions(abstract, focus):
    sentences=list(dict.fromkeys(s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+', abstract or '') if len(s.strip())>20))
    specs=FOCUSES.get(focus)
    if specs is None:
        specs=tuple(FOCUSES[name][0] for name in ('Main problem','Methods','Results'))
    questions=[]
    for index,(prompt,pattern) in enumerate(specs):
        matching=[s for s in sentences if re.search(pattern,s,re.I)]
        correct=matching[0] if matching else UNKNOWN
        # Other excerpts matching the requested role are never marked wrong.
        alternatives=[s for s in sentences if s not in matching][:2]
        options=list(dict.fromkeys([correct,*alternatives,UNKNOWN]))
        if len(options)<2:
            continue
        # Rotate positions without changing the evidence.
        offset=index%len(options)
        options=options[offset:]+options[:offset]
        questions.append({'prompt':prompt,'options':options,'correct':correct})
    return questions
