from copy import deepcopy

from screens import home


class State(dict):
    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


def state_for_map(monkeypatch):
    state=State(topic='fruit storage',query='fruit storage',selected_directions=['Cooling'],
                discovery_plan={'directions':[{'label':'Cooling'}]},
                selected_source_batches={'Cooling':[{'id':'paper','title':'Original title'}]},
                concept_edges=[['Cooling','Packaging']],research_question='How does cooling preserve fruit?',
                year_filter='Any year',saved_combos=[])
    monkeypatch.setattr(home.st,'session_state',state)
    monkeypatch.setattr(home,'persist_vault',lambda:True)
    return state


def test_saving_takes_an_independent_snapshot(monkeypatch):
    state=state_for_map(monkeypatch)
    home.save_current_combo()
    saved=deepcopy(state.saved_combos[0])
    state.discovery_plan['directions'][0]['label']='Changed draft'
    state.selected_source_batches['Cooling'][0]['title']='Changed draft'
    state.concept_edges[0].append('Another topic')
    assert state.saved_combos[0]==saved


def test_reopening_keeps_edits_separate_until_saved(monkeypatch):
    state=state_for_map(monkeypatch)
    home.save_current_combo()
    saved=deepcopy(state.saved_combos[0])
    home.open_combo(0)
    state.discovery_plan['directions'][0]['label']='Changed draft'
    state.selected_source_batches['Cooling'][0]['title']='Changed draft'
    state.concept_edges[0].append('Another topic')
    assert state.saved_combos[0]==saved
    home.open_combo(0)
    assert state.discovery_plan==saved['plan']
    assert state.concept_edges==saved['concept_edges']


def test_saving_again_preserves_custom_name_and_reading_list(monkeypatch):
    state=state_for_map(monkeypatch)
    home.save_current_combo()
    state.saved_combos[0].update(name='My fruit project',reading_ids=['paper'])
    state.research_question='How does cooling compare with packaging?'
    home.save_current_combo()
    assert len(state.saved_combos)==1
    assert state.saved_combos[0]['name']=='My fruit project'
    assert state.saved_combos[0]['reading_ids']==['paper']
    assert state.saved_combos[0]['research_question']==state.research_question
