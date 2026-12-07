"""Aplikasi Web Mining: crawler PageRank dan jaringan paper."""

from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="Web Mining", layout="wide")

halaman = st.navigation(
    [
        st.Page("pages/beranda.py", title="Beranda"),
        st.Page("pages/1_Crawler_PageRank.py", title="Crawler + PageRank"),
        st.Page("pages/2_Jaringan_Paper.py", title="Jaringan Paper"),
    ]
)

halaman.run()
