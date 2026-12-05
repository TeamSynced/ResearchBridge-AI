from services.paper_quiz import UNKNOWN,paper_questions


def test_options_are_source_excerpts_and_missing_detail_is_unknown():
    abstract='The aim was to compare storage temperatures. We tested fruit over several days. Results showed a difference in freshness.'
    questions=paper_questions(abstract,'Whole paper')
    assert len(questions)==3
    for question in questions:
        assert question['correct'] in question['options']
        assert all(option==UNKNOWN or option in abstract for option in question['options'])
    assert all(q['correct']==UNKNOWN for q in paper_questions(abstract,'Limitations'))


def test_alternative_matching_passages_are_not_wrong_options():
    abstract='We tested two fruit types under cold conditions. We tested a third fruit under warm conditions. Results showed different changes.'
    question=paper_questions(abstract,'Methods')[0]
    assert 'We tested a third fruit under warm conditions.' not in question['options']
