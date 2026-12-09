"""Tahap 3: bangun graph sitasi, ko-sitasi, dan kopling bibliografis.

Masukan : data/processed/paper_master.csv
          data/processed/relasi_referensi.csv
Keluaran: data/processed/sitasi/nodes.csv
          data/processed/sitasi/edges.csv
          data/processed/sitasi/graph.graphml
          data/processed/kositasi/nodes.csv
          data/processed/kositasi/edges.csv
          data/processed/kositasi/graph.graphml
          data/processed/kopling/nodes.csv
          data/processed/kopling/edges.csv
          data/processed/kopling/graph.graphml
          data/processed/ringkasan_tahap3.txt
"""

from __future__ import annotations

import csv
import statistics
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any

import networkx as nx

from .paper_fetch import normalisasi_doi


def baca_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as berkas:
        return list(csv.DictReader(berkas))


def id_tujuan(baris: dict[str, str]) -> str:
    doi = normalisasi_doi(baris.get("tujuan_doi"))
    if doi:
        return doi
    openalex = (baris.get("tujuan_openalex") or "").strip()
    return f"W:{openalex}" if openalex else ""


def bangun_graph_sitasi(
    master: list[dict[str, str]],
    relasi: list[dict[str, str]],
) -> nx.DiGraph:
    """Graph berarah: paper pengutip -> paper yang dikutip."""
    graph = nx.DiGraph()

    for baris in master:
        doi = normalisasi_doi(baris.get("doi"))
        if not doi:
            continue
        graph.add_node(
            doi,
            jenis="seed",
            judul=baris.get("judul") or "",
            tahun=baris.get("tahun") or "",
            jurnal=baris.get("jurnal") or "",
            doi=doi,
            openalex_id=baris.get("openalex_id") or "",
            sitasi=int(baris.get("sitasi") or 0),
        )

    for baris in relasi:
        sumber = normalisasi_doi(baris.get("sumber_doi"))
        tujuan = id_tujuan(baris)
        if not sumber or not tujuan or sumber == tujuan:
            continue
        if tujuan not in graph:
            graph.add_node(
                tujuan,
                jenis="referensi",
                judul=baris.get("tujuan_judul") or "",
                tahun=baris.get("tujuan_tahun") or "",
                jurnal="",
                doi=normalisasi_doi(baris.get("tujuan_doi")),
                openalex_id=baris.get("tujuan_openalex") or "",
                sitasi=0,
            )
        graph.add_edge(sumber, tujuan)

    return graph


def hitung_metrik_sitasi(graph: nx.DiGraph, alpha: float = 0.85) -> dict[str, float]:
    skor = nx.pagerank(graph, alpha=alpha, tol=1e-10)
    for simpul in graph.nodes:
        graph.nodes[simpul]["pagerank"] = round(float(skor.get(simpul, 0.0)), 10)
        graph.nodes[simpul]["in_degree"] = int(graph.in_degree(simpul))
        graph.nodes[simpul]["out_degree"] = int(graph.out_degree(simpul))
    return skor


def bangun_graph_kositasi(
    relasi: list[dict[str, str]],
    bobot_min: int = 2,
) -> nx.Graph:
    """Graph tak berarah: dua referensi terhubung kalau dikutip bareng.

    Bobot busur = jumlah paper seed yang mengutip pasangan itu.
    Pasangan dengan bobot 1 dibuang karena graphnya jadi terlalu padat.
    """
    per_paper: dict[str, set[str]] = defaultdict(set)
    info: dict[str, dict[str, str]] = {}

    for baris in relasi:
        sumber = normalisasi_doi(baris.get("sumber_doi"))
        tujuan = id_tujuan(baris)
        if not sumber or not tujuan or sumber == tujuan:
            continue
        per_paper[sumber].add(tujuan)
        info.setdefault(
            tujuan,
            {
                "judul": baris.get("tujuan_judul") or "",
                "tahun": baris.get("tujuan_tahun") or "",
                "doi": normalisasi_doi(baris.get("tujuan_doi")),
                "openalex_id": baris.get("tujuan_openalex") or "",
            },
        )

    pasangan: Counter[tuple[str, str]] = Counter()
    for grup in per_paper.values():
        for a, b in combinations(sorted(grup), 2):
            pasangan[(a, b)] += 1

    graph = nx.Graph()
    for (a, b), bobot in pasangan.items():
        if bobot < bobot_min:
            continue
        graph.add_edge(a, b, weight=int(bobot))

    # Berapa paper seed yang mengutip tiap referensi
    jumlah_dikutip = Counter()
    for grup in per_paper.values():
        jumlah_dikutip.update(grup)

    for simpul in graph.nodes:
        detail = info.get(simpul, {})
        graph.nodes[simpul].update(
            jenis="referensi",
            judul=detail.get("judul") or "",
            tahun=detail.get("tahun") or "",
            doi=detail.get("doi") or "",
            openalex_id=detail.get("openalex_id") or "",
            jumlah_dikutip=int(jumlah_dikutip.get(simpul, 0)),
            derajat=int(graph.degree(simpul)),
            bobot_total=int(sum(d["weight"] for _, _, d in graph.edges(simpul, data=True))),
        )

    if graph.number_of_edges():
        skor = nx.pagerank(graph, alpha=0.85, tol=1e-10)
        for simpul in graph.nodes:
            graph.nodes[simpul]["pagerank"] = round(float(skor.get(simpul, 0.0)), 10)

    return graph


def bangun_graph_kopling(
    master: list[dict[str, str]],
    relasi: list[dict[str, str]],
    bobot_min: int = 1,
) -> nx.Graph:
    """Graph tak berarah: dua paper seed terhubung kalau berbagi referensi.

    Bobot busur = jumlah referensi yang dipakai bersama. Berbeda dengan
    ko-sitasi yang menghubungkan referensi, di sini simpulnya paper seed,
    jadi jaringan bisa dibentuk tanpa menunggu paper lain mengutipnya.
    """
    info_seed: dict[str, dict[str, str]] = {}
    referensi: dict[str, set[str]] = defaultdict(set)

    for baris in master:
        doi = normalisasi_doi(baris.get("doi"))
        if doi:
            info_seed[doi] = baris

    for baris in relasi:
        sumber = normalisasi_doi(baris.get("sumber_doi"))
        tujuan = id_tujuan(baris)
        if not sumber or not tujuan or sumber == tujuan:
            continue
        referensi[sumber].add(tujuan)

    pemakai: dict[str, set[str]] = defaultdict(set)
    for seed, daftar in referensi.items():
        for acuan in daftar:
            pemakai[acuan].add(seed)

    pasangan: Counter[tuple[str, str]] = Counter()
    for seeds in pemakai.values():
        for a, b in combinations(sorted(seeds), 2):
            pasangan[(a, b)] += 1

    graph = nx.Graph()
    for (a, b), bobot in pasangan.items():
        if bobot < bobot_min:
            continue
        graph.add_edge(a, b, weight=int(bobot))

    for simpul in graph.nodes:
        baris = info_seed.get(simpul) or {}
        graph.nodes[simpul].update(
            jenis="seed",
            judul=baris.get("judul") or "",
            tahun=baris.get("tahun") or "",
            jurnal=baris.get("jurnal") or "",
            doi=simpul,
            openalex_id=baris.get("openalex_id") or "",
            sitasi=int(baris.get("sitasi") or 0),
            jumlah_referensi=len(referensi.get(simpul, ())),
        )

    _lengkapi_metrik(graph)
    return graph


def simpan_graph(
    graph: nx.Graph,
    folder: Path,
    kolom_node: list[str],
    kolom_edge: list[str],
) -> None:
    folder.mkdir(parents=True, exist_ok=True)

    baris_node = []
    for simpul, data in graph.nodes(data=True):
        baris = {"id": simpul}
        baris.update({k: data.get(k, "") for k in kolom_node})
        baris_node.append(baris)
    baris_node.sort(key=lambda x: float(x.get("pagerank") or 0), reverse=True)

    with (folder / "nodes.csv").open("w", encoding="utf-8-sig", newline="") as berkas:
        penulis = csv.DictWriter(berkas, fieldnames=["id"] + kolom_node, extrasaction="ignore")
        penulis.writeheader()
        penulis.writerows(baris_node)

    baris_edge = []
    for a, b, data in graph.edges(data=True):
        baris = {"sumber": a, "tujuan": b}
        baris.update({k: data.get(k, "") for k in kolom_edge})
        baris_edge.append(baris)

    with (folder / "edges.csv").open("w", encoding="utf-8-sig", newline="") as berkas:
        penulis = csv.DictWriter(berkas, fieldnames=["sumber", "tujuan"] + kolom_edge, extrasaction="ignore")
        penulis.writeheader()
        penulis.writerows(baris_edge)

    nx.write_graphml(graph, folder / "graph.graphml", encoding="utf-8")
    print(
        f"  {folder.name}: {graph.number_of_nodes()} simpul, "
        f"{graph.number_of_edges()} busur"
    )


def _ringkas_graph(graph: nx.Graph, judul: str) -> list[str]:
    simpul = graph.number_of_nodes()
    busur = graph.number_of_edges()
    density = nx.density(graph) if simpul > 1 else 0.0
    derajat = [d for _, d in graph.degree()]
    return [
        f"{judul}",
        f"  simpul        : {simpul}",
        f"  busur         : {busur}",
        f"  density       : {density:.6f}",
        f"  rata-rata derajat: {statistics.mean(derajat):.2f}" if derajat else "  rata-rata derajat: 0",
    ]


def jalankan_tahap3(
    processed_dir: str | Path,
    bobot_min: int = 2,
    bobot_kopling: int = 1,
) -> dict[str, Any]:
    out = Path(processed_dir)
    master = baca_csv(out / "paper_master.csv")
    relasi = baca_csv(out / "relasi_referensi.csv")

    print(f"Tahap 3: {len(master)} paper, {len(relasi)} baris relasi")

    # --- sitasi ---
    sitasi = bangun_graph_sitasi(master, relasi)
    hitung_metrik_sitasi(sitasi)
    simpan_graph(
        sitasi,
        out / "sitasi",
        kolom_node=[
            "jenis",
            "judul",
            "tahun",
            "jurnal",
            "doi",
            "openalex_id",
            "sitasi",
            "pagerank",
            "in_degree",
            "out_degree",
        ],
        kolom_edge=[],
    )

    # --- ko-sitasi ---
    kositasi = bangun_graph_kositasi(relasi, bobot_min=bobot_min)
    simpan_graph(
        kositasi,
        out / "kositasi",
        kolom_node=[
            "jenis",
            "judul",
            "tahun",
            "doi",
            "openalex_id",
            "jumlah_dikutip",
            "derajat",
            "bobot_total",
            "pagerank",
        ],
        kolom_edge=["weight"],
    )

    # --- kopling bibliografis ---
    kopling = bangun_graph_kopling(master, relasi, bobot_min=bobot_kopling)
    simpan_graph(
        kopling,
        out / "kopling",
        kolom_node=[
            "jenis",
            "judul",
            "tahun",
            "jurnal",
            "doi",
            "openalex_id",
            "sitasi",
            "jumlah_referensi",
            "derajat",
            "bobot_total",
            "pagerank",
        ],
        kolom_edge=["weight"],
    )

    # --- ringkasan ---
    seed = [n for n, d in sitasi.nodes(data=True) if d.get("jenis") == "seed"]
    referensi = sitasi.number_of_nodes() - len(seed)
    peringkat = sorted(
        (d for _, d in sitasi.nodes(data=True) if d.get("jenis") == "referensi"),
        key=lambda d: float(d.get("pagerank") or 0),
        reverse=True,
    )
    paling_dikutip = sorted(
        (
            (n, d)
            for n, d in sitasi.nodes(data=True)
            if d.get("jenis") == "referensi"
        ),
        key=lambda x: int(x[1].get("in_degree") or 0),
        reverse=True,
    )[:10]

    baris: list[str] = [
        "LAPORAN TAHAP 3 - PEMBANGUNAN JARINGAN",
        "",
        *_ringkas_graph(sitasi, "Jaringan sitasi (berarah)"),
        f"  paper seed    : {len(seed)}",
        f"  paper referensi: {referensi}",
        f"  busur seed -> seed: {sum(1 for a, b in sitasi.edges if sitasi.nodes[a]['jenis'] == 'seed' and sitasi.nodes[b]['jenis'] == 'seed')}",
        "",
        *_ringkas_graph(kositasi, f"Jaringan ko-sitasi (bobot >= {bobot_min})"),
        "",
        *_ringkas_graph(
            kopling, f"Jaringan kopling bibliografis (bobot >= {bobot_kopling})"
        ),
        "",
        "10 referensi dengan in-degree tertinggi:",
    ]
    for nomor, (simpul, data) in enumerate(paling_dikutip, start=1):
        baris.append(
            f"  {nomor:2d}. {int(data.get('in_degree') or 0):2d}x | "
            f"{(data.get('judul') or '(tanpa judul)')[:90]}"
        )

    baris += ["", "10 simpul ko-sitasi dengan PageRank tertinggi:"]
    kositasi_top = sorted(
        kositasi.nodes(data=True),
        key=lambda x: float(x[1].get("pagerank") or 0),
        reverse=True,
    )[:10]
    for nomor, (simpul, data) in enumerate(kositasi_top, start=1):
        baris.append(
            f"  {nomor:2d}. {float(data.get('pagerank') or 0):.6f} | "
            f"{(data.get('judul') or '(tanpa judul)')[:90]}"
        )

    baris += ["", "10 pasangan paper seed dengan referensi sama terbanyak:"]
    pasangan_teratas = sorted(
        kopling.edges(data=True),
        key=lambda x: int(x[2].get("weight") or 0),
        reverse=True,
    )[:10]
    for a, b, data in pasangan_teratas:
        baris.append(
            f"  {int(data.get('weight') or 0):2d} ref | "
            f"{(kopling.nodes[a].get('judul') or a)[:60]} <> "
            f"{(kopling.nodes[b].get('judul') or b)[:60]}"
        )

    teks = "\n".join(baris)
    (out / "ringkasan_tahap3.txt").write_text(teks, encoding="utf-8")
    print()
    print(teks)

    return {
        "sitasi_simpul": sitasi.number_of_nodes(),
        "sitasi_busur": sitasi.number_of_edges(),
        "kositasi_simpul": kositasi.number_of_nodes(),
        "kositasi_busur": kositasi.number_of_edges(),
        "kopling_simpul": kopling.number_of_nodes(),
        "kopling_busur": kopling.number_of_edges(),
    }


def _lengkapi_metrik(graph: nx.Graph, alpha: float = 0.85) -> None:
    """Isi PageRank, derajat, dan bobot total untuk graph tak berarah."""
    if graph.number_of_edges():
        skor = nx.pagerank(graph, alpha=alpha, tol=1e-10)
    else:
        skor = {simpul: 0.0 for simpul in graph.nodes}

    for simpul in graph.nodes:
        bobot = sum(
            float(data.get("weight") or 1)
            for _, _, data in graph.edges(simpul, data=True)
        )
        graph.nodes[simpul]["pagerank"] = round(float(skor.get(simpul, 0.0)), 10)
        graph.nodes[simpul]["derajat"] = int(graph.degree(simpul))
        graph.nodes[simpul]["bobot_total"] = int(bobot)


def bangun_graph_penulis(relasi: list[dict[str, str]]) -> nx.Graph:
    """Graph tak berarah: dua penulis terhubung kalau pernah menulis bareng."""
    per_paper: dict[str, list[str]] = defaultdict(list)
    info: dict[str, dict[str, Any]] = {}

    for baris in relasi:
        doi = normalisasi_doi(baris.get("doi"))
        nama = " ".join((baris.get("penulis") or "").split())
        if not doi or not nama:
            continue

        penulis_id = (baris.get("penulis_id") or "").strip()
        kunci = f"A:{penulis_id}" if penulis_id else f"N:{nama.lower()}"
        per_paper[doi].append(kunci)

        entri = info.setdefault(
            kunci,
            {"nama": nama, "institusi": "", "negara": "", "paper": set()},
        )
        if not entri["institusi"] and baris.get("institusi"):
            entri["institusi"] = baris["institusi"]
        if not entri["negara"] and baris.get("negara"):
            entri["negara"] = baris["negara"]
        entri["paper"].add(doi)

    graph = nx.Graph()
    for kunci, entri in info.items():
        graph.add_node(
            kunci,
            jenis="penulis",
            nama=entri["nama"],
            institusi=entri["institusi"],
            negara=entri["negara"],
            jumlah_paper=len(entri["paper"]),
        )

    pasangan: Counter[tuple[str, str]] = Counter()
    for daftar in per_paper.values():
        for a, b in combinations(sorted(set(daftar)), 2):
            pasangan[(a, b)] += 1

    for (a, b), bobot in pasangan.items():
        graph.add_edge(a, b, weight=int(bobot))

    _lengkapi_metrik(graph)
    return graph


def bangun_graph_kata_kunci(relasi: list[dict[str, str]]) -> nx.Graph:
    """Graph tak berarah: dua kata kunci terhubung kalau muncul di paper sama."""
    per_paper: dict[str, set[str]] = defaultdict(set)
    info: dict[str, dict[str, Any]] = {}

    for baris in relasi:
        doi = normalisasi_doi(baris.get("doi"))
        kata = " ".join((baris.get("kata_kunci") or "").split())
        if not doi or not kata:
            continue

        kunci = kata.lower()
        per_paper[doi].add(kunci)
        entri = info.setdefault(
            kunci,
            {"kata_kunci": kata, "sumber": baris.get("sumber") or "", "paper": set()},
        )
        entri["paper"].add(doi)
        if not entri["sumber"] and baris.get("sumber"):
            entri["sumber"] = baris["sumber"]

    graph = nx.Graph()
    for kunci, entri in info.items():
        graph.add_node(
            kunci,
            jenis="kata_kunci",
            kata_kunci=entri["kata_kunci"],
            sumber=entri["sumber"],
            jumlah_paper=len(entri["paper"]),
        )

    pasangan: Counter[tuple[str, str]] = Counter()
    for daftar in per_paper.values():
        for a, b in combinations(sorted(daftar), 2):
            pasangan[(a, b)] += 1

    for (a, b), bobot in pasangan.items():
        graph.add_edge(a, b, weight=int(bobot))

    _lengkapi_metrik(graph)
    return graph


def jalankan_tahap4(processed_dir: str | Path) -> dict[str, Any]:
    out = Path(processed_dir)
    relasi_penulis = baca_csv(out / "relasi_penulis.csv")
    relasi_kata_kunci = baca_csv(out / "relasi_kata_kunci.csv")

    print(
        f"Tahap 4: {len(relasi_penulis)} baris penulis, "
        f"{len(relasi_kata_kunci)} baris kata kunci"
    )

    penulis = bangun_graph_penulis(relasi_penulis)
    simpan_graph(
        penulis,
        out / "penulis",
        kolom_node=[
            "jenis",
            "nama",
            "institusi",
            "negara",
            "jumlah_paper",
            "derajat",
            "bobot_total",
            "pagerank",
        ],
        kolom_edge=["weight"],
    )

    kata_kunci = bangun_graph_kata_kunci(relasi_kata_kunci)
    simpan_graph(
        kata_kunci,
        out / "kata_kunci",
        kolom_node=[
            "jenis",
            "kata_kunci",
            "sumber",
            "jumlah_paper",
            "derajat",
            "bobot_total",
            "pagerank",
        ],
        kolom_edge=["weight"],
    )

    penulis_top = sorted(
        penulis.nodes(data=True),
        key=lambda x: (int(x[1].get("jumlah_paper") or 0), float(x[1].get("pagerank") or 0)),
        reverse=True,
    )[:10]
    kata_top = sorted(
        kata_kunci.nodes(data=True),
        key=lambda x: (int(x[1].get("jumlah_paper") or 0), float(x[1].get("pagerank") or 0)),
        reverse=True,
    )[:10]

    baris: list[str] = [
        "LAPORAN TAHAP 4 - JARINGAN PENULIS DAN KATA KUNCI",
        "",
        *_ringkas_graph(penulis, "Jaringan penulis (tak berarah)"),
        f"  penulis dengan >=2 paper: {sum(1 for _, d in penulis.nodes(data=True) if int(d.get('jumlah_paper') or 0) >= 2)}",
        "",
        *_ringkas_graph(kata_kunci, "Jaringan kata kunci (tak berarah)"),
        f"  kata kunci muncul di >=2 paper: {sum(1 for _, d in kata_kunci.nodes(data=True) if int(d.get('jumlah_paper') or 0) >= 2)}",
        "",
        "10 penulis dengan paper terbanyak:",
    ]
    for nomor, (_, data) in enumerate(penulis_top, start=1):
        baris.append(
            f"  {nomor:2d}. {int(data.get('jumlah_paper') or 0):2d} paper | "
            f"{data.get('nama') or '(tanpa nama)'}"
            + (f" | {data.get('negara')}" if data.get("negara") else "")
        )

    baris += ["", "10 kata kunci yang paling sering muncul:"]
    for nomor, (_, data) in enumerate(kata_top, start=1):
        baris.append(
            f"  {nomor:2d}. {int(data.get('jumlah_paper') or 0):2d} paper | "
            f"{data.get('kata_kunci') or '(tanpa kata kunci)'}"
        )

    teks = "\n".join(baris)
    (out / "ringkasan_tahap4.txt").write_text(teks, encoding="utf-8")
    print()
    print(teks)

    return {
        "penulis_simpul": penulis.number_of_nodes(),
        "penulis_busur": penulis.number_of_edges(),
        "kata_kunci_simpul": kata_kunci.number_of_nodes(),
        "kata_kunci_busur": kata_kunci.number_of_edges(),
    }
