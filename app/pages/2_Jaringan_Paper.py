"""Halaman jaringan paper: sitasi, ko-sitasi, kopling bibliografis, penulis, kata kunci."""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx
import pandas as pd
import streamlit as st

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    import streamlit.components.v1 as components
except Exception:  # pragma: no cover
    components = None

from app.network_viz import html_graph  # noqa: E402

DATA = BASE / "data" / "processed"

JARINGAN = {
    "Sitasi": {"folder": "sitasi", "berarah": True},
    "Ko-sitasi": {"folder": "kositasi", "berarah": False},
    "Kopling bibliografis": {"folder": "kopling", "berarah": False},
    "Penulis": {"folder": "penulis", "berarah": False},
    "Kata kunci": {"folder": "kata_kunci", "berarah": False},
}

KOLOM_CARI = {
    "Sitasi": "judul",
    "Ko-sitasi": "judul",
    "Kopling bibliografis": "judul",
    "Penulis": "nama",
    "Kata kunci": "kata_kunci",
}

LABEL_BUSUR = {
    "Sitasi": ("judul", "Paper pengutip", "Paper yang dikutip", None),
    "Ko-sitasi": ("judul", "Referensi A", "Referensi B", ("weight", "Dikutip bareng")),
    "Kopling bibliografis": (
        "judul",
        "Paper A",
        "Paper B",
        ("weight", "Referensi sama"),
    ),
    "Penulis": ("nama", "Penulis A", "Penulis B", ("weight", "Paper bareng")),
    "Kata kunci": (
        "kata_kunci",
        "Kata kunci A",
        "Kata kunci B",
        ("weight", "Muncul bareng"),
    ),
}

st.title("Jaringan Paper SLR")
st.caption(
    "Lima jaringan dari 112 paper hasil crawl: sitasi, ko-sitasi, kopling "
    "bibliografis, penulis, dan kata kunci. Semua dilengkapi PageRank dan "
    "bisa diunduh."
)


@st.cache_data(show_spinner=False)
def muat_data(folder: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    simpul = pd.read_csv(DATA / folder / "nodes.csv")
    busur = pd.read_csv(DATA / folder / "edges.csv")
    for kolom in (
        "jenis",
        "judul",
        "tahun",
        "jurnal",
        "doi",
        "openalex_id",
        "nama",
        "institusi",
        "negara",
        "kata_kunci",
        "sumber",
    ):
        if kolom in simpul.columns:
            simpul[kolom] = simpul[kolom].fillna("").astype(str)
    for kolom in ("sumber", "tujuan"):
        busur[kolom] = busur[kolom].fillna("").astype(str)
    return simpul, busur


def saring_sitasi(
    simpul: pd.DataFrame,
    busur: pd.DataFrame,
    min_dikutip: int,
    batas: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    seed = simpul[simpul["jenis"] == "seed"]
    referensi = simpul[
        (simpul["jenis"] != "seed")
        & (simpul["in_degree"].astype(int) >= int(min_dikutip))
    ].sort_values("pagerank", ascending=False)

    sisa = max(batas - len(seed), 0)
    pilih = pd.concat([seed, referensi.head(sisa)])
    id_pilih = set(pilih["id"])

    busur_pilih = busur[
        busur["sumber"].isin(id_pilih) & busur["tujuan"].isin(id_pilih)
    ]
    dipakai = set(busur_pilih["sumber"]) | set(busur_pilih["tujuan"])
    return simpul[simpul["id"].isin(dipakai)], busur_pilih


def saring_busur_berbobot(
    simpul: pd.DataFrame,
    busur: pd.DataFrame,
    bobot_min: int,
    batas: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    busur_pilih = busur[busur["weight"].astype(int) >= int(bobot_min)]
    derajat = pd.concat([busur_pilih["sumber"], busur_pilih["tujuan"]]).value_counts()
    id_pilih = set(derajat.index[:batas])
    busur_pilih = busur_pilih[
        busur_pilih["sumber"].isin(id_pilih) & busur_pilih["tujuan"].isin(id_pilih)
    ]
    dipakai = set(busur_pilih["sumber"]) | set(busur_pilih["tujuan"])
    return simpul[simpul["id"].isin(dipakai)], busur_pilih


def saring_berbobot(
    simpul: pd.DataFrame,
    busur: pd.DataFrame,
    min_paper: int,
    bobot_min: int,
    batas: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    kandidat = simpul[simpul["jumlah_paper"].astype(int) >= int(min_paper)]
    kandidat = kandidat.sort_values(
        ["derajat", "pagerank"], ascending=False
    ).head(int(batas))
    id_pilih = set(kandidat["id"])

    busur_pilih = busur[busur["weight"].astype(int) >= int(bobot_min)]
    busur_pilih = busur_pilih[
        busur_pilih["sumber"].isin(id_pilih) & busur_pilih["tujuan"].isin(id_pilih)
    ]
    dipakai = set(busur_pilih["sumber"]) | set(busur_pilih["tujuan"])
    return simpul[simpul["id"].isin(dipakai)], busur_pilih


def buat_graph(
    simpul: pd.DataFrame,
    busur: pd.DataFrame,
    berarah: bool,
) -> tuple[nx.Graph, dict[str, dict]]:
    graph = nx.DiGraph() if berarah else nx.Graph()
    info: dict[str, dict] = {}
    for baris in simpul.to_dict("records"):
        graph.add_node(baris["id"])
        info[baris["id"]] = baris
    for baris in busur.to_dict("records"):
        if graph.has_node(baris["sumber"]) and graph.has_node(baris["tujuan"]):
            graph.add_edge(
                baris["sumber"],
                baris["tujuan"],
                weight=int(baris.get("weight") or 1),
            )
    return graph, info


def tampilkan_html(isi: str, tinggi: int) -> None:
    if not isi:
        st.warning("Graph kosong. Longgarkan filter di sidebar.")
        return
    try:
        st.iframe(isi, height=tinggi)
    except Exception:
        if components is not None:
            components.html(isi, height=tinggi, scrolling=True)
        else:
            st.error("Tidak bisa menampilkan graph di versi Streamlit ini.")


with st.sidebar:
    st.header("Pengaturan Jaringan")
    jaringan = st.radio(
        "Jenis jaringan",
        list(JARINGAN),
        help=(
            "Sitasi: paper mengutip paper. "
            "Ko-sitasi: dua referensi sering dikutip bareng. "
            "Kopling bibliografis: dua paper memakai referensi yang sama. "
            "Penulis: pernah menulis bareng. "
            "Kata kunci: sering muncul bareng di paper yang sama."
        ),
    )
    folder = JARINGAN[jaringan]["folder"]
    berarah = JARINGAN[jaringan]["berarah"]

    if jaringan == "Sitasi":
        min_dikutip = st.slider(
            "Minimal dikutip paper seed",
            0,
            5,
            2,
            help=(
                "2 artinya hanya referensi yang dikutip minimal dua paper seed. "
                "Kalau 0, semua 3.353 referensi ikut dan graphnya jadi sangat padat."
            ),
        )
        batas_simpul = st.slider("Batas simpul ditampilkan", 50, 800, 300, 50)
        bobot_min = 1
    elif jaringan == "Ko-sitasi":
        min_dikutip = 0
        bobot_min = st.slider(
            "Bobot ko-sitasi minimum",
            2,
            10,
            2,
            help="Bobot 2 artinya pasangan itu dikutip bareng minimal dua paper seed.",
        )
        batas_simpul = st.slider("Batas simpul ditampilkan", 20, 300, 100, 10)
    elif jaringan == "Kopling bibliografis":
        min_dikutip = 0
        bobot_min = st.slider(
            "Minimal referensi yang sama",
            1,
            10,
            1,
            help=(
                "1 artinya semua pasangan paper yang berbagi minimal satu "
                "referensi. Naikkan kalau graph terasa terlalu padat."
            ),
        )
        batas_simpul = st.slider("Batas simpul ditampilkan", 20, 300, 100, 10)
    elif jaringan == "Penulis":
        min_paper = st.slider(
            "Minimal jumlah paper penulis",
            1,
            3,
            1,
            help="1 artinya semua penulis. 2 artinya hanya yang menulis minimal dua paper.",
        )
        min_dikutip = min_paper
        bobot_min = 1
        batas_simpul = st.slider("Batas penulis ditampilkan", 20, 400, 150, 10)
    else:
        min_paper = st.slider(
            "Minimal muncul di paper",
            1,
            5,
            2,
            help="2 artinya kata kunci yang dipakai minimal dua paper.",
        )
        min_dikutip = min_paper
        bobot_min = st.slider(
            "Bobot kemunculan bareng minimum",
            1,
            5,
            2,
            help="2 artinya dua kata kunci muncul bareng minimal di dua paper.",
        )
        batas_simpul = st.slider("Batas kata kunci ditampilkan", 20, 300, 120, 10)

    st.divider()
    st.caption(
        "PageRank alpha 0.85 dihitung saat pipeline, bukan di browser. "
        "Graph yang tampil cuma bagian yang lolos filter."
    )

simpul, busur = muat_data(folder)

if jaringan == "Sitasi":
    simpul_tampil, busur_tampil = saring_sitasi(
        simpul, busur, min_dikutip, batas_simpul
    )
elif jaringan in ("Ko-sitasi", "Kopling bibliografis"):
    simpul_tampil, busur_tampil = saring_busur_berbobot(
        simpul, busur, bobot_min, batas_simpul
    )
else:
    simpul_tampil, busur_tampil = saring_berbobot(
        simpul, busur, min_dikutip, bobot_min, batas_simpul
    )

graph, info = buat_graph(simpul_tampil, busur_tampil, berarah)

if graph.number_of_nodes() == 0:
    st.error("Graph kosong. Coba longgarkan filter di sidebar.")
    st.stop()

jumlah_busur = graph.number_of_edges()
rata_derajat = (
    2 * jumlah_busur / graph.number_of_nodes() if graph.number_of_nodes() else 0
)

seed_count = int((simpul["jenis"] == "seed").sum()) if "jenis" in simpul.columns else 0
label_kelima = {
    "Sitasi": ("Paper seed", seed_count),
    "Ko-sitasi": ("Referensi", len(simpul)),
    "Kopling bibliografis": ("Paper seed", len(simpul)),
    "Penulis": ("Penulis unik", len(simpul)),
    "Kata kunci": ("Kata kunci unik", len(simpul)),
}[jaringan]

kolom = st.columns(5)
kolom[0].metric("Simpul", f"{graph.number_of_nodes():,}")
kolom[1].metric("Busur", f"{jumlah_busur:,}")
kolom[2].metric(
    "Density",
    f"{nx.density(graph) if graph.number_of_nodes() > 1 else 0:.4f}",
)
kolom[3].metric("Rata-rata derajat", f"{rata_derajat:.2f}")
kolom[4].metric(label_kelima[0], f"{label_kelima[1]:,}")

tab_ranking, tab_graph, tab_busur, tab_unduh, tab_catatan = st.tabs(
    ["Ranking PageRank", "Graph", "Daftar Busur", "Unduh Data", "Catatan"]
)

with tab_ranking:
    st.subheader(f"Semua simpul jaringan {jaringan.lower()}, urut PageRank")
    tabel = simpul.sort_values("pagerank", ascending=False).reset_index(drop=True)
    tabel.insert(0, "peringkat", tabel.index + 1)

    kolom_cari = KOLOM_CARI[jaringan]
    cari = st.text_input(
        f"Cari {kolom_cari.replace('_', ' ')}",
        placeholder={
            "judul": "misalnya inventory, label, EOQ",
            "nama": "misalnya Gozali",
            "kata_kunci": "misalnya safety stock",
        }.get(kolom_cari, ""),
    )
    if cari:
        tabel = tabel[
            tabel[kolom_cari].str.contains(cari, case=False, na=False)
        ]

    if jaringan == "Sitasi":
        tabel["tautan"] = tabel["doi"].apply(
            lambda d: f"https://doi.org/{d}" if d else ""
        )
        kolom_tampil = [
            "peringkat",
            "judul",
            "jenis",
            "tahun",
            "pagerank",
            "in_degree",
            "out_degree",
            "tautan",
        ]
        konfigurasi = {
            "peringkat": st.column_config.NumberColumn("Peringkat", width="small"),
            "judul": st.column_config.TextColumn("Judul", width="large"),
            "jenis": st.column_config.TextColumn("Jenis", width="small"),
            "tahun": st.column_config.TextColumn("Tahun", width="small"),
            "pagerank": st.column_config.NumberColumn("PageRank", format="%.6f"),
            "in_degree": st.column_config.NumberColumn("Dikutip", width="small"),
            "out_degree": st.column_config.NumberColumn("Mengutip", width="small"),
            "tautan": st.column_config.LinkColumn("DOI", display_text="buka"),
        }
    elif jaringan == "Ko-sitasi":
        tabel["tautan"] = tabel["doi"].apply(
            lambda d: f"https://doi.org/{d}" if d else ""
        )
        kolom_tampil = [
            "peringkat",
            "judul",
            "tahun",
            "jumlah_dikutip",
            "derajat",
            "bobot_total",
            "pagerank",
            "tautan",
        ]
        konfigurasi = {
            "peringkat": st.column_config.NumberColumn("Peringkat", width="small"),
            "judul": st.column_config.TextColumn("Judul", width="large"),
            "tahun": st.column_config.TextColumn("Tahun", width="small"),
            "jumlah_dikutip": st.column_config.NumberColumn(
                "Dikutip seed", width="small"
            ),
            "derajat": st.column_config.NumberColumn("Derajat", width="small"),
            "bobot_total": st.column_config.NumberColumn("Bobot", width="small"),
            "pagerank": st.column_config.NumberColumn("PageRank", format="%.6f"),
            "tautan": st.column_config.LinkColumn("DOI", display_text="buka"),
        }
    elif jaringan == "Kopling bibliografis":
        tabel["tautan"] = tabel["doi"].apply(
            lambda d: f"https://doi.org/{d}" if d else ""
        )
        kolom_tampil = [
            "peringkat",
            "judul",
            "tahun",
            "jumlah_referensi",
            "derajat",
            "bobot_total",
            "pagerank",
            "tautan",
        ]
        konfigurasi = {
            "peringkat": st.column_config.NumberColumn("Peringkat", width="small"),
            "judul": st.column_config.TextColumn("Judul", width="large"),
            "tahun": st.column_config.TextColumn("Tahun", width="small"),
            "jumlah_referensi": st.column_config.NumberColumn(
                "Referensi", width="small"
            ),
            "derajat": st.column_config.NumberColumn("Terhubung", width="small"),
            "bobot_total": st.column_config.NumberColumn("Total sama", width="small"),
            "pagerank": st.column_config.NumberColumn("PageRank", format="%.6f"),
            "tautan": st.column_config.LinkColumn("DOI", display_text="buka"),
        }
    elif jaringan == "Penulis":
        kolom_tampil = [
            "peringkat",
            "nama",
            "institusi",
            "negara",
            "jumlah_paper",
            "derajat",
            "bobot_total",
            "pagerank",
        ]
        konfigurasi = {
            "peringkat": st.column_config.NumberColumn("Peringkat", width="small"),
            "nama": st.column_config.TextColumn("Penulis", width="medium"),
            "institusi": st.column_config.TextColumn("Institusi", width="large"),
            "negara": st.column_config.TextColumn("Negara", width="small"),
            "jumlah_paper": st.column_config.NumberColumn("Paper", width="small"),
            "derajat": st.column_config.NumberColumn("Rekan", width="small"),
            "bobot_total": st.column_config.NumberColumn("Bobot", width="small"),
            "pagerank": st.column_config.NumberColumn("PageRank", format="%.6f"),
        }
    else:
        kolom_tampil = [
            "peringkat",
            "kata_kunci",
            "sumber",
            "jumlah_paper",
            "derajat",
            "bobot_total",
            "pagerank",
        ]
        konfigurasi = {
            "peringkat": st.column_config.NumberColumn("Peringkat", width="small"),
            "kata_kunci": st.column_config.TextColumn("Kata kunci", width="large"),
            "sumber": st.column_config.TextColumn("Sumber", width="small"),
            "jumlah_paper": st.column_config.NumberColumn("Paper", width="small"),
            "derajat": st.column_config.NumberColumn("Derajat", width="small"),
            "bobot_total": st.column_config.NumberColumn("Bobot", width="small"),
            "pagerank": st.column_config.NumberColumn("PageRank", format="%.6f"),
        }

    st.dataframe(
        tabel[kolom_tampil],
        hide_index=True,
        width="stretch",
        height=520,
        column_config=konfigurasi,
    )
    st.caption(
        f"{len(tabel)} baris. Tabel bisa diurutkan lewat menu di tiap kolom. "
        "PageRank dihitung pada graph penuh, jadi nilainya tetap walau filter digeser."
    )

with tab_graph:
    st.subheader("Graph interaktif")
    kiri, kanan = st.columns(2)
    fisika = kiri.toggle(
        "Animasi fisika",
        value=False,
        help="Nyalakan kalau mau simpul saling tarik-menarik. Graph besar mending dimatikan.",
    )
    label_semua = kanan.toggle(
        "Label semua simpul",
        value=graph.number_of_nodes() <= 40,
        help="Kalau simpul banyak, label bikin tampilan penuh. Default cuma 15 teratas.",
    )

    grafik = html_graph(
        graph,
        info,
        tinggi=640,
        fisika=fisika,
        label_semua=label_semua,
    )
    tampilkan_html(grafik, 640)

    legenda = {
        "Sitasi": "Oranye = paper seed, biru = referensi.",
        "Ko-sitasi": "Biru = referensi yang sering dikutip bareng.",
        "Kopling bibliografis": (
            "Oranye = paper seed, garis makin tebal kalau referensinya makin banyak yang sama."
        ),
        "Penulis": "Biru = penulis, ukuran ikut PageRank.",
        "Kata kunci": "Biru = kata kunci, ukuran ikut PageRank.",
    }[jaringan]
    st.caption(
        f"{legenda} Ukuran simpul dan gelapnya warna mengikuti PageRank. "
        "Scroll untuk zoom, tarik latar untuk geser, hover untuk lihat detail."
    )
    st.download_button(
        "Unduh graph interaktif (HTML)",
        data=grafik.encode("utf-8"),
        file_name=f"graph_{folder}.html",
        mime="text/html",
        width="stretch",
    )

with tab_busur:
    st.subheader("Daftar busur yang sedang ditampilkan")
    kolom_label, judul_a, judul_b, bobot = LABEL_BUSUR[jaringan]

    tampil = busur_tampil.copy()
    tampil[judul_a] = tampil["sumber"].map(
        lambda x: (info.get(x) or {}).get(kolom_label, "")
    )
    tampil[judul_b] = tampil["tujuan"].map(
        lambda x: (info.get(x) or {}).get(kolom_label, "")
    )

    kolom_tampil = [judul_a, judul_b]
    konfigurasi = {
        judul_a: st.column_config.TextColumn(judul_a, width="large"),
        judul_b: st.column_config.TextColumn(judul_b, width="large"),
    }
    if bobot:
        kolom_tampil.append(bobot[0])
        konfigurasi[bobot[0]] = st.column_config.NumberColumn(
            bobot[1], width="small"
        )

    st.dataframe(
        tampil[kolom_tampil],
        hide_index=True,
        width="stretch",
        height=460,
        column_config=konfigurasi,
    )
    st.caption(f"{len(busur_tampil):,} busur pada tampilan sekarang.")

with tab_unduh:
    st.subheader("Unduh data jaringan")
    kiri, kanan = st.columns(2)

    nodes_path = DATA / folder / "nodes.csv"
    edges_path = DATA / folder / "edges.csv"
    graphml_path = DATA / folder / "graph.graphml"

    kiri.download_button(
        "Simpul (CSV)",
        data=nodes_path.read_bytes(),
        file_name=f"nodes_{folder}.csv",
        mime="text/csv",
        width="stretch",
    )
    kanan.download_button(
        "Busur (CSV)",
        data=edges_path.read_bytes(),
        file_name=f"edges_{folder}.csv",
        mime="text/csv",
        width="stretch",
    )
    st.download_button(
        "GraphML (buat Gephi / Cytoscape)",
        data=graphml_path.read_bytes(),
        file_name=f"graph_{folder}.graphml",
        mime="application/xml",
        width="stretch",
    )
    st.caption(
        f"Berkas lengkap berisi {len(simpul):,} simpul dan {len(busur):,} busur, "
        "bukan cuma yang tampil di graph."
    )

    st.divider()
    st.write("Contoh 20 baris simpul:")
    st.dataframe(
        simpul.sort_values("pagerank", ascending=False).head(20),
        hide_index=True,
        width="stretch",
    )

with tab_catatan:
    st.subheader("Cara kerja dan catatan")
    st.markdown(
        "**Sumber data.** 112 paper seed dari Scopus dan WoS. Satu rekaman kembar "
        "dari WoS sudah digabung karena ID OpenAlex-nya sama. Metadata diambil "
        "ulang dari OpenAlex per DOI, dengan Crossref sebagai cadangan. Daftar "
        "referensi kebaca untuk 103 paper, total 3.355 referensi unik; 9 paper "
        "tidak punya daftar referensi."
    )

    if jaringan == "Sitasi":
        st.markdown(
            "**Jaringan sitasi.** Busur berarah dari paper pengutip ke paper yang dikutip. "
            "Dari 112 paper seed terbentuk 3.465 simpul dan 3.479 busur, dengan 3.353 "
            "simpul berupa referensi. Hanya 2 busur yang menghubungkan sesama paper seed, "
            "karena kueri masih lebar. Sisanya mengarah ke referensi di luar seed."
        )
    elif jaringan == "Ko-sitasi":
        st.markdown(
            "**Jaringan ko-sitasi.** Dua referensi dihubungkan kalau dikutip bareng oleh "
            "paper seed yang sama. Bobot busur = jumlah paper yang mengutip pasangan itu. "
            "Dengan bobot minimal 2 terbentuk 70 simpul dan 220 busur. Jaringan ini "
            "melihat ke belakang: butuh paper lain yang sudah mengutip kedua referensi."
        )
    elif jaringan == "Kopling bibliografis":
        st.markdown(
            "**Jaringan kopling bibliografis.** Dua paper seed dihubungkan kalau daftar "
            "referensinya beririsan. Bobot busur = jumlah referensi yang sama. Dengan "
            "minimal satu referensi sama terbentuk 61 simpul dan 76 busur; pasangan "
            "terkuat berbagi 11 referensi. Berbeda dengan ko-sitasi, jaringan ini melihat "
            "ke depan dan bisa dibentuk langsung saat paper terbit, tanpa menunggu sitasi."
        )
    elif jaringan == "Penulis":
        st.markdown(
            "**Jaringan penulis.** Dua penulis dihubungkan kalau pernah menulis bareng. "
            "Bobot busur = jumlah paper yang mereka tulis bersama. Total 407 penulis, "
            "816 busur, tapi hanya 10 penulis yang menulis lebih dari satu paper seed."
        )
    else:
        st.markdown(
            "**Jaringan kata kunci.** Dua kata kunci dihubungkan kalau muncul di paper "
            "yang sama. Bobot busur = jumlah paper tempat keduanya muncul. Total 720 "
            "kata kunci dan 3.805 busur, dengan 95 kata kunci muncul di minimal dua "
            "paper. Kata kunci paling sering: inventory management (39 paper), safety "
            "stock (13), demand forecasting (11)."
        )

    st.markdown(
        "**PageRank.** Dihitung dengan alpha 0.85 pada graph penuh saat pipeline, "
        "lalu disimpan di nodes.csv. Nilai di tabel tidak berubah saat filter digeser."
    )

    for nama, keterangan in (
        ("ringkasan_tahap3.txt", "Laporan tahap 3"),
        ("ringkasan_tahap4.txt", "Laporan tahap 4"),
    ):
        laporan = DATA / nama
        if laporan.exists():
            with st.expander(keterangan):
                st.code(laporan.read_text(encoding="utf-8"), language="text")
