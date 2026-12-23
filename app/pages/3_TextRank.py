"""Halaman TextRank: ringkas dokumen hasil crawling dengan pendekatan ekstraktif."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from app.network_viz import html_graph  # noqa: E402
from app.textrank import jalankan_textrank  # noqa: E402

st.title("TextRank - Ringkasan Dokumen")
st.caption(
    "Crawl dokumen, pecah jadi kalimat, hitung kemiripan antar kalimat, "
    "bangun graph, lalu pilih kalimat paling penting dengan PageRank."
)

CONTOH_URL = "https://id.wikipedia.org/wiki/Pergudangan"
CONTOH_DOI = "10.1007/s10479-022-05061-z"
CONTOH_TEKS = """Pergudangan adalah kegiatan penyimpanan barang sebelum didistribusikan ke tujuan.
Sistem informasi gudang membantu mencatat stok barang secara rapi dan cepat.
Pencatatan stok yang baik dapat mengurangi selisih antara data dan barang fisik.
Label gudang memuat informasi penting seperti berat, diameter, panjang, dan harga barang.
Informasi pada label membantu pekerja menemukan barang sesuai kebutuhan produksi.
Pengelolaan gudang yang buruk dapat menyebabkan keterlambatan pengiriman barang.
Dengan data stok yang akurat, perusahaan dapat merencanakan pembelian bahan lebih tepat.
Stok barang yang terlalu banyak membuat biaya simpan menjadi tinggi.
Stok barang yang terlalu sedikit dapat mengganggu proses produksi.
"""

with st.sidebar:
    st.header("Pengaturan TextRank")
    sumber = st.radio(
        "Sumber dokumen",
        ["URL (crawl)", "DOI paper", "Upload PDF", "Teks manual"],
        index=0,
    )
    url = ""
    doi = ""
    file_pdf = None
    teks_manual = ""
    if sumber == "URL (crawl)":
        url = st.text_input("URL dokumen", value=CONTOH_URL)
        st.caption("Kalau situs menolak crawl (HTTP 429), pakai DOI, PDF, atau teks manual.")
    elif sumber == "DOI paper":
        doi = st.text_input("DOI paper", value=CONTOH_DOI)
        st.caption("Judul + abstrak diambil dari OpenAlex (cadangan Crossref).")
    elif sumber == "Upload PDF":
        file_pdf = st.file_uploader("Unggah file PDF", type=["pdf"])
        st.caption("Teks diekstrak dari maksimal 25 halaman pertama (PDF berbasis teks).")
    else:
        teks_manual = st.text_area("Tempel teks dokumen", value=CONTOH_TEKS, height=220)

    if sumber == "URL (crawl)":
        batas_paragraf = st.slider("Batas paragraf diambil saat crawl", 5, 60, 30, 5)
    else:
        batas_paragraf = 30
    threshold = st.slider(
        "Batas kemiripan (threshold)",
        0.0,
        0.8,
        0.2,
        0.05,
        help="Sisi dengan cosine similarity di bawah nilai ini dibuang dari graph. Contoh 0,2.",
    )
    jumlah_ringkasan = st.slider("Jumlah kalimat ringkasan", 1, 10, 3)
    jalankan = st.button("Proses TextRank", type="primary", width="stretch")

    st.divider()
    st.caption(
        "Node graph = kalimat. Sisi = kemiripan cosine similarity (TF-IDF). "
        "Sisi di bawah threshold dihapus."
    )

if jalankan:
    if sumber == "URL (crawl)":
        if not url.lower().startswith(("http://", "https://")):
            st.error("URL harus diawali http:// atau https://")
            st.stop()
    elif sumber == "DOI paper":
        if "/" not in doi.strip():
            st.error("Masukkan DOI yang valid, misalnya 10.1007/s10479-022-05061-z")
            st.stop()
    elif sumber == "Upload PDF" and file_pdf is None:
        st.error("Unggah file PDF terlebih dahulu.")
        st.stop()
    elif sumber == "Teks manual" and len(teks_manual.strip()) < 50:
        st.error("Teks manual terlalu pendek.")
        st.stop()

    with st.spinner("Mengambil dokumen dan menghitung TextRank..."):
        try:
            hasil = jalankan_textrank(
                url=url if sumber == "URL (crawl)" else "",
                teks_manual=teks_manual if sumber == "Teks manual" else "",
                doi=doi if sumber == "DOI paper" else "",
                file_pdf=file_pdf if sumber == "Upload PDF" else None,
                threshold=threshold,
                jumlah_ringkasan=jumlah_ringkasan,
                batas_paragraf=batas_paragraf,
            )
        except Exception as error:
            st.error(f"Gagal memproses dokumen: {error}")
            st.stop()

    st.session_state["hasil_textrank"] = hasil

hasil = st.session_state.get("hasil_textrank")

if hasil is None:
    st.info(
        "Pilih sumber dokumen (URL, DOI paper, unggah PDF, atau teks manual), "
        "atur threshold, lalu klik **Proses TextRank**."
    )
    st.stop()

kalimat = hasil.kalimat
peringkat = hasil.peringkat
graph = hasil.graph

if not kalimat:
    st.warning("Tidak ada kalimat yang berhasil diekstrak dari dokumen.")
    st.stop()

sisi_terbuang = sum(
    1
    for i in range(len(kalimat))
    for j in range(i + 1, len(kalimat))
    if 0 < hasil.matriks_kemiripan[i][j] < threshold
)

kolom = st.columns(5)
kolom[0].metric("Kalimat", len(kalimat))
kolom[1].metric("Sisi graph", graph.number_of_edges())
kolom[2].metric("Sisi terbuang", sisi_terbuang)
kolom[3].metric("Threshold", f"{threshold:.2f}")
kolom[4].metric("Kalimat ringkasan", len(hasil.ringkasan))

tab_ringkasan, tab_graph, tab_kalimat, tab_matriks, tab_catatan = st.tabs(
    ["Ringkasan", "Graph Kalimat", "Skor Kalimat", "Matriks Kemiripan", "Catatan"]
)

with tab_ringkasan:
    st.subheader("Ringkasan ekstraktif")
    st.write(f"Sumber: {hasil.url}")
    if hasil.judul:
        st.write(f"Judul: {hasil.judul}")

    if hasil.ringkasan:
        for i, kal in enumerate(hasil.ringkasan, start=1):
            st.markdown(f"{i}. {kal}")
    else:
        st.warning("Ringkasan kosong.")

    st.divider()
    st.markdown("**Teks ringkasan (gabungan):**")
    st.success(" ".join(hasil.ringkasan))

with tab_graph:
    st.subheader("Graph antar kalimat")
    kiri, kanan = st.columns(2)
    fisika = kiri.toggle("Animasi fisika", value=False)
    label_semua = kanan.toggle("Label semua node", value=len(kalimat) <= 25)

    info = {}
    for _, baris in peringkat.iterrows():
        idx = int(baris["id"])
        info[idx] = {
            "judul": f"{baris['kalimat']}: {baris['teks']}",
            "jenis": "kalimat",
            "pagerank": float(baris["skor"]),
            "derajat": int(baris["derajat"]),
        }

    grafik = html_graph(
        graph,
        info,
        tinggi=640,
        fisika=fisika,
        label_semua=label_semua,
        batas_label=min(15, len(kalimat)),
    )
    st.components.v1.html(grafik, height=660, scrolling=True)
    st.caption(
        "Node = kalimat. Garis = kemiripan cosine similarity. "
        "Garis di bawah threshold sudah dihapus. Node lebih besar = skor TextRank lebih tinggi."
    )
    st.download_button(
        "Unduh graph interaktif (HTML)",
        data=grafik.encode("utf-8"),
        file_name="graph_textrank.html",
        mime="text/html",
        width="stretch",
    )

with tab_kalimat:
    st.subheader("Skor TextRank per kalimat")
    tampil = peringkat[["peringkat", "kalimat", "skor", "derajat", "teks"]].copy()
    st.dataframe(
        tampil,
        hide_index=True,
        width="stretch",
        height=500,
        column_config={
            "peringkat": st.column_config.NumberColumn("Peringkat", width="small"),
            "kalimat": st.column_config.TextColumn("Node", width="small"),
            "skor": st.column_config.NumberColumn("Skor TextRank", format="%.6f"),
            "derajat": st.column_config.NumberColumn("Derajat", width="small"),
            "teks": st.column_config.TextColumn("Isi kalimat", width="large"),
        },
    )
    st.caption("Kalimat dengan skor tertinggi dipilih sebagai ringkasan ekstraktif.")

with tab_matriks:
    st.subheader("Matriks cosine similarity")
    nama = [f"K{i+1}" for i in range(len(kalimat))]
    df_sim = pd.DataFrame(hasil.matriks_kemiripan, index=nama, columns=nama).round(4)
    st.dataframe(df_sim, width="stretch", height=500)
    st.caption(
        "Nilai 1 berarti kalimat sama persis. Nilai 0 berarti tidak mirip. "
        f"Threshold aktif: {threshold:.2f} (nilai di bawah ini tidak jadi sisi graph)."
    )

    st.subheader("Daftar sisi yang lolos threshold")
    sisi = []
    for u, v, data in graph.edges(data=True):
        sisi.append({
            "Kalimat A": f"K{u+1}",
            "Kalimat B": f"K{v+1}",
            "Cosine similarity": float(data.get("weight", 0)),
        })
    sisi_df = pd.DataFrame(sisi).sort_values("Cosine similarity", ascending=False)
    if sisi_df.empty:
        st.info("Tidak ada sisi yang lolos threshold. Coba turunkan threshold.")
    else:
        st.dataframe(sisi_df, hide_index=True, width="stretch")

with tab_catatan:
    st.subheader("Cara kerja")
    st.markdown(
        "- Dokumen diambil dari URL (crawling), DOI paper (OpenAlex/Crossref), PDF unggahan, atau teks manual.\n"
        "- Dokumen dipecah menjadi kalimat.\n"
        "- Tiap kalimat diubah jadi vektor TF-IDF.\n"
        "- Cosine similarity dihitung antar semua pasangan kalimat.\n"
        "- Graph dibangun: node = kalimat, sisi = similarity.\n"
        f"- Sisi dengan similarity < {threshold:.2f} dihapus (filter threshold).\n"
        "- PageRank dihitung pada graph untuk memberi skor tiap kalimat.\n"
        "- Kalimat skor tertinggi diambil sebagai ringkasan ekstraktif."
    )
    st.markdown("**Teks sumber (hasil crawl/masukan):**")
    st.text_area("Dokumen", value=hasil.teks, height=260, label_visibility="collapsed")
