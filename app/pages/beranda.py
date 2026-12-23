"""Halaman beranda aplikasi Web Mining."""

from __future__ import annotations

import streamlit as st

st.title("Aplikasi Web Mining")
st.write(
    "Aplikasi ini menyatukan tiga pekerjaan Web Mining: analisis tautan "
    "antarwebsite dengan PageRank, analisis jaringan paper untuk "
    "systematic literature review, dan ringkasan dokumen dengan TextRank."
)

kiri, tengah, kanan = st.columns(3)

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

with tengah:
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

with kanan:
    st.subheader("TextRank")
    st.write(
        "Meringkas dokumen ekstraktif dari URL, DOI paper, unggahan PDF, atau teks manual. "
        "Kalimat jadi node graph, sisi dibentuk dari cosine similarity, "
        "lalu diperingkat dengan PageRank."
    )
    st.page_link(
        "pages/3_TextRank.py",
        label="Buka TextRank",
        width="stretch",
    )

st.divider()
st.caption(
    "Pilih menu di sidebar untuk berpindah modul. Ketiga modul memakai "
    "NetworkX dan pyvis, tetapi datanya terpisah."
)
