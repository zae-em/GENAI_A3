"""Streamlit entry point for human-operated dataset review forms."""
import streamlit as st

from app.review.form import main as legacy_main
from app.review.mobile_form import main as team_main

if __name__ == "__main__":
    if st.query_params.get("review") == "team":
        team_main()
    else:
        legacy_main()
