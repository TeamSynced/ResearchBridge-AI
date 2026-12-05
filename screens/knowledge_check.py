"""Standalone Streamlit preview for a simple demo knowledge assessment."""

import streamlit as st

from services.prerequisites import (
    QUESTIONS_BY_TOPIC,
    Question,
    recommend_prerequisites,
    topic_for_paper,
)


def _calculate_result(
    questions: tuple[Question, ...], answers: list[str | None]
) -> dict:
    """Score the fixed three-question demo, without interpreting ability."""
    score = sum(
        answer == question.correct_answer
        for question, answer in zip(questions, answers, strict=True)
    )
    familiarity = ("Beginner", "Beginner", "Developing", "Familiar")[score]
    return {
        "score": score,
        "familiarity": familiarity,
        "submitted_answers": answers.copy(),
    }


def _reset_assessment(skipped: bool = False) -> None:
    """Clear saved answers, results, and radio widgets before rendering."""
    st.session_state["knowledge_check_skipped"] = skipped
    st.session_state["knowledge_check_answers"] = [None, None, None]
    st.session_state["knowledge_check_result"] = None
    for index in range(3):
        st.session_state.pop(f"knowledge_check_question_{index}", None)


def _render_prerequisites(
    topic: str, submitted_answers: list[str | None] | None = None, *, skipped: bool = False, compact: bool = False
) -> None:
    """Derive current recommendations without storing a second copy of state."""
    answers_by_id = None
    if submitted_answers is not None:
        answers_by_id = {
            question.id: answer
            for question, answer in zip(
                QUESTIONS_BY_TOPIC[topic], submitted_answers, strict=True
            )
        }
    concepts = recommend_prerequisites(topic, answers_by_id, skipped=skipped)

    if not compact:
        st.subheader("Beginner learning cards")
        st.caption("Rule-based demo guidance, not an AI diagnosis or a validated evaluation.")
    if not concepts:
        st.success("This short demo found no immediate foundational gaps.")
        return

    for concept in concepts:
        with st.expander(concept.title):
            st.write(concept.explanation)
            st.write(f"**Real-world example:** {concept.example}")
            st.write(f"**Why it matters for research:** {concept.research_relevance}")
            st.write(f"**Reflection question:** {concept.reflection_question}")



def _paper_reading_check(paper):
    """Keep the check grounded in the selected abstract without invented answers."""
    from hashlib import sha256
    identity=sha256(repr((paper['id'],paper.get('abstract',''))).encode()).hexdigest()[:16]
    st.markdown('**'+paper['title']+'**')
    from services.paper_quiz import paper_questions
    progress=st.session_state.get('reading_history',{}).get(paper['id'],{}).setdefault('quiz',{})
    focus_key='paper_check_focus_'+identity
    st.session_state.setdefault(focus_key,progress.get('focus','Whole paper'))
    focus=st.selectbox('Focus',['Whole paper','Main problem','Methods','Results','Limitations'],
                       key=focus_key)
    progress['focus']=focus
    questions=paper_questions(paper.get('abstract',''),focus)
    if not questions:
        st.info('This abstract has too little text for a multiple-choice check.')
        return
    draft_id=identity+'_'+focus
    answers=st.session_state.setdefault('paper_check_mcq',{}).setdefault(draft_id,{})
    selected=[]
    for index,question in enumerate(questions):
        key=f'paper_mcq_{draft_id}_{index}'
        previous=answers.get(index,progress.get(focus,{}).get(str(index)))
        st.session_state.setdefault(key,previous if previous in question['options'] else None)
        answer=st.radio(question['prompt'],question['options'],index=None,key=key)
        answers[index]=answer
        progress.setdefault(focus,{})[str(index)]=answer
        selected.append(answer)
    if st.button('Check answers',key='review_paper_check',disabled=any(a is None for a in selected)):
        st.session_state['paper_check_review']=(draft_id,tuple(selected))
        progress.setdefault('reviews',{})[focus]={'identity':identity,'answers':selected}
    saved_review=progress.get('reviews',{}).get(focus,{})
    if st.session_state.get('paper_check_review')==(draft_id,tuple(selected)) or (
            saved_review.get('identity')==identity and saved_review.get('answers')==selected):
        score=sum(answer==q['correct'] for answer,q in zip(selected,questions))
        st.write(f'**{score} / {len(questions)} correct**')
        for index,question in enumerate(questions):
            if selected[index]!=question['correct']:
                st.write(f"{index+1}. Supporting answer")
                st.text(question['correct'])


def render_knowledge_check(paper: dict | None = None, *, lessons_only: bool = False, embedded: bool = False) -> None:
    """Render a topic assessment, persistent results, or skip confirmation."""
    if not embedded:
        st.title("Prerequisite Lessons" if lessons_only else "Quick Knowledge Check")
    if not lessons_only and not embedded:
        st.caption("Simple demo assessment: this is not a validated measure of ability.")

    paper_id = paper["id"] if paper is not None else None
    source=repr((paper_id,paper.get('title'),paper.get('abstract'))) if paper else 'general'
    if st.session_state.get("knowledge_check_context") != paper_id or st.session_state.get('knowledge_check_source')!=source:
        _reset_assessment()
        st.session_state["knowledge_check_context"] = paper_id
        st.session_state['knowledge_check_source']=source
        st.session_state['knowledge_check_topic']=topic_for_paper(paper) if paper else 'Reading Research'
    if paper is not None and not embedded:
        st.subheader(paper["title"])
        st.caption('General reading practice' if topic_for_paper(paper)=='Reading Research' else 'Topic-matched practice')
        if paper.get("abstract"):
            with st.popover("Paper abstract"):
                st.text(paper["abstract"])

    st.session_state.setdefault("knowledge_check_skipped", False)
    st.session_state.setdefault("knowledge_check_answers", [None, None, None])
    st.session_state.setdefault("knowledge_check_result", None)
    st.session_state.setdefault('knowledge_check_topic','Reading Research')

    if embedded:
        topic = topic_for_paper(paper) if paper else 'Reading Research'
        if st.session_state.get('knowledge_check_topic') != topic:
            _reset_assessment()
            st.session_state['knowledge_check_topic'] = topic
    else:
        topic = st.selectbox(
            "Topic", options=list(QUESTIONS_BY_TOPIC),
            key="knowledge_check_topic", on_change=_reset_assessment,
        )

    if lessons_only and embedded and paper:
        from services.paper_learning import prerequisite_cards
        st.markdown('**'+paper['title']+'**')
        cards=prerequisite_cards(paper)
        if not cards:
            st.info('This abstract has too little detail to identify background concepts.')
        for card in cards:
            with st.expander(card['title']):
                st.caption('From the selected abstract')
                st.text(card['passage'])
        return

    if lessons_only:
        _render_prerequisites(topic, skipped=True, compact=embedded)
        return

    if embedded and paper:
        _paper_reading_check(paper)
        return

    if st.session_state["knowledge_check_skipped"]:
        st.success("Assessment skipped")
        st.button("Restart assessment", on_click=_reset_assessment)
        _render_prerequisites(topic, skipped=True, compact=embedded)
        return

    questions = QUESTIONS_BY_TOPIC[topic]
    answers = []
    for index, question in enumerate(questions):
        answers.append(
            st.radio(
                f"{index + 1}. {question.prompt}",
                options=question.options,
                index=None,
                key=f"knowledge_check_question_{index}",
            )
        )

    if answers != st.session_state["knowledge_check_answers"]:
        st.session_state["knowledge_check_result"] = None
    st.session_state["knowledge_check_answers"] = answers

    actions=st.container(horizontal=True,gap='small')
    if actions.button("Submit assessment", disabled=any(a is None for a in answers)):
        st.session_state["knowledge_check_result"] = _calculate_result(
            questions, answers
        )

    result = st.session_state["knowledge_check_result"]
    if result is not None:
        if not embedded:
            st.success("Assessment submitted")
        st.write(f"Score: **{result['score']} out of 3**")
        if not embedded:
            st.write(f"Familiarity level: **{result['familiarity']}**")
        _render_prerequisites(topic, result["submitted_answers"], compact=embedded)

    actions.button("Skip assessment", on_click=_reset_assessment, args=(True,))


if __name__ == "__main__":
    render_knowledge_check()
