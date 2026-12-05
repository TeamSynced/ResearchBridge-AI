"""Brief action labels for native buttons, including icon-only shortcuts."""
from pathlib import Path

import streamlit as st


action_hints = st.components.v2.component(
    'action_hints', js=Path(__file__).with_suffix('.js').read_text(encoding='utf-8')
)


def render_action_hints():
    action_hints(key='action_hints')
