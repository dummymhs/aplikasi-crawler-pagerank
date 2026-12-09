"""Halaman beranda aplikasi Web Mining."""

from __future__ import annotations

import streamlit as st

st.title("Aplikasi Web Mining")
st.write(
    "Aplikasi ini menyatukan dua pekerjaan Web Mining: analisis tautan "
    "antarwebsite dengan PageRank, dan analisis jaringan paper untuk "
    "systematic literature review."
)

kiri, kanan = st.columns(2)

with kiri:
    st.subheader("Crawler + PageRank")
    st.write(
        "Crawl website kampus, susun graph tautan antarhalaman, lalu hitung "
        "PageRank untuk melihat halaman yang paling banyak dirujuk."
    )
    st.page_link(
        "pages/1_Crawler_PageRank.py",
        label="Buka Crawler + PageRank",
        width="stretch",
    )

with kanan:
    st.subheader("Jaringan Paper")
    st.write(
        "Jaringan sitasi, ko-sitasi, kopling bibliografis, penulis, dan kata "
        "kunci dari 112 paper tentang sistem informasi gudang label. Data bisa "
        "diunduh sebagai CSV atau GraphML."
    )
    st.page_link(
        "pages/2_Jaringan_Paper.py",
        label="Buka Jaringan Paper",
        width="stretch",
    )

st.divider()
st.caption(
    "Pilih menu di sidebar untuk berpindah modul. Kedua modul memakai "
    "NetworkX dan pyvis, tetapi datanya terpisah."
)
