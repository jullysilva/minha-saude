"""Fixes Streamlit has no option for. Both rely on its page structure, so
tests/test_browser_fixes_browser.py fails if an upgrade breaks them."""

from __future__ import annotations

import streamlit as st

# Touch screens (tablets) get 44px targets; a mouse keeps Streamlit's compact sizes.
TOUCH_TARGETS_CSS = """
@media (pointer: coarse) {
  [data-testid="stSidebarNav"] a,
  [data-testid="stPageLink"] a,
  [data-testid^="stBaseButton"],
  [data-testid="stNumberInputContainer"],
  [data-testid="stTextInputRootElement"] {
    min-height: 44px;
  }
  [data-testid="stNumberInputContainer"] button {
    min-width: 44px;
  }
}
"""

# Streamlit hard-codes lang="en"; screen readers would read Portuguese with English rules.
PAGE_LANGUAGE = "pt-BR"


def apply() -> None:
    """Injects the fixes; call once per run, right after st.set_page_config."""
    st.html(
        f"<style>{TOUCH_TARGETS_CSS}</style>"
        f"<script>document.documentElement.lang = '{PAGE_LANGUAGE}';</script>",
        unsafe_allow_javascript=True,
    )
