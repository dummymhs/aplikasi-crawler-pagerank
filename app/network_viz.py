"""Visualisasi graph paper pakai pyvis, gayanya mengikuti aplikasi crawler.

Simpul oranye = paper seed (hasil crawl), biru = paper referensi.
Ukuran simpul mengikuti PageRank.
"""

from __future__ import annotations

import html
import json
from typing import Any

import networkx as nx
from pyvis.network import Network


def potong_judul(teks: str, maksimal: int = 34) -> str:
    teks = " ".join(str(teks or "").split())
    if len(teks) > maksimal:
        teks = teks[: maksimal - 3].rstrip() + "..."
    return teks or "(tanpa judul)"


def _biru(rasio: float) -> str:
    """Gradasi biru muda ke biru tua sesuai besar PageRank."""
    rasio = 0.0 if rasio <= 0 else max(0.0, min(1.0, rasio)) ** 0.5
    awal = (207, 227, 243)
    akhir = (29, 78, 137)
    r, g, b = (round(a + (z - a) * rasio) for a, z in zip(awal, akhir))
    return f"#{r:02x}{g:02x}{b:02x}"


def judul_simpul(info: dict[str, Any], simpul: str = "") -> str:
    return str(
        info.get("judul")
        or info.get("nama")
        or info.get("kata_kunci")
        or simpul
        or "(tanpa judul)"
    )


def _tooltip(info: dict[str, Any], simpul: str = "") -> str:
    judul = html.escape(judul_simpul(info, simpul))
    baris = [f"<b>{judul}</b>"]

    tahun = info.get("tahun")
    jurnal = info.get("jurnal")
    if tahun or jurnal:
        bagian = " &middot; ".join(
            html.escape(str(x)) for x in (tahun, jurnal) if x not in ("", None)
        )
        baris.append(f"<span style='font-size:11px;color:#8aa0b8'>{bagian}</span>")

    institusi = info.get("institusi")
    negara = info.get("negara")
    if institusi or negara:
        bagian = ", ".join(str(x) for x in (institusi, negara) if x not in ("", None))
        baris.append(f"<span style='font-size:11px;color:#8aa0b8'>{html.escape(bagian)}</span>")

    doi = info.get("doi")
    if doi:
        baris.append(f"<span style='font-size:11px'>DOI: {html.escape(str(doi))}</span>")

    if info.get("jenis") == "seed":
        baris.append("<i>paper seed</i>")

    if info.get("jumlah_paper") not in ("", None):
        baris.append(f"muncul di {int(info['jumlah_paper'])} paper")

    pagerank = info.get("pagerank")
    if pagerank not in ("", None):
        baris.append(f"PageRank <b>{float(pagerank):.6f}</b>")

    if info.get("in_degree") not in ("", None):
        baris.append(
            f"dikutip {int(info['in_degree'])} paper &middot; "
            f"mengutip {int(info.get('out_degree') or 0)} paper"
        )
    if info.get("jumlah_dikutip") not in ("", None):
        baris.append(f"dikutip {int(info['jumlah_dikutip'])} paper seed")
    if info.get("jumlah_referensi") not in ("", None):
        baris.append(f"memakai {int(info['jumlah_referensi'])} referensi")
    if info.get("bobot_total") not in ("", None):
        baris.append(f"bobot hubungan {int(info['bobot_total'])}")

    return "<br>".join(baris)


def html_graph(
    graph: nx.Graph,
    info: dict[str, dict[str, Any]],
    tinggi: int = 640,
    fisika: bool = False,
    label_semua: bool = False,
    batas_label: int = 15,
) -> str:
    """Bikin HTML graph interaktif: zoom, geser, hover, dan drag simpul."""
    if graph.number_of_nodes() == 0:
        return ""

    berarah = graph.is_directed()
    net = Network(
        height=f"{tinggi}px",
        width="100%",
        directed=berarah,
        bgcolor="#ffffff",
        font_color="#243b53",
        cdn_resources="in_line",
    )

    posisi = nx.spring_layout(graph, seed=42, k=0.9, iterations=120)

    skor = {s: float((info.get(s) or {}).get("pagerank") or 0) for s in graph.nodes}
    maks = max(skor.values()) if skor else 0.0
    urutan = sorted(skor, key=skor.get, reverse=True)
    batas = len(graph) if label_semua else min(batas_label, len(graph))
    berlabel = set(urutan[:batas])

    for simpul in graph.nodes:
        data = info.get(simpul) or {}
        nilai = skor.get(simpul, 0.0)
        rasio = 0.0 if maks <= 0 else nilai / maks
        seed = data.get("jenis") == "seed"
        warna = "#e76f51" if seed else _biru(rasio)

        net.add_node(
            simpul,
            label=potong_judul(judul_simpul(data, simpul)) if simpul in berlabel else "",
            title=_tooltip(data, simpul),
            x=float(posisi[simpul][0]) * 1000,
            y=float(posisi[simpul][1]) * 650,
            size=(14 if seed else 9) + 34 * (rasio**0.5),
            color={
                "background": warna,
                "border": "#7f2b17" if seed else "#13355e",
                "highlight": {"background": "#f2a65a", "border": "#7f2b17"},
            },
        )

    for sumber, tujuan, data in graph.edges(data=True):
        bobot_mentah = data.get("weight") or 1
        bobot = float(bobot_mentah)
        bobot_label = (
            str(int(bobot)) if float(bobot).is_integer() else f"{bobot:.3f}"
        )
        net.add_edge(
            sumber,
            tujuan,
            arrows="to" if berarah else "",
            width=0.6 if berarah else 0.5 + 0.45 * bobot,
            title=(
                f"{potong_judul(judul_simpul(info.get(sumber) or {}, sumber), 45)} "
                f"{'mengutip' if berarah else '<->'} "
                f"{potong_judul(judul_simpul(info.get(tujuan) or {}, tujuan), 45)}"
                + ("" if berarah else f" (bobot {bobot_label})")
            ),
        )

    opsi = {
        "autoResize": True,
        "interaction": {
            "hover": True,
            "tooltipDelay": 90,
            "hideEdgesOnDrag": True,
            "navigationButtons": False,
            "keyboard": {"enabled": False},
            "multiselect": True,
            "dragNodes": True,
            "dragView": True,
            "zoomView": True,
        },
        "nodes": {
            "shape": "dot",
            "borderWidth": 1,
            "borderWidthSelected": 2,
            "font": {"size": 12, "face": "Segoe UI, Arial", "color": "#243b53"},
        },
        "edges": {
            "arrows": {"to": {"enabled": berarah, "scaleFactor": 0.45}},
            "color": {
                "color": "rgba(120,144,170,0.45)",
                "highlight": "#e76f51",
                "hover": "#5c7fa3",
            },
            "smooth": False,
            "selectionWidth": 1.2,
        },
        "physics": {
            "enabled": fisika,
            "barnesHut": {
                "gravitationalConstant": -9000,
                "centralGravity": 0.6,
                "springLength": 130,
                "springConstant": 0.03,
                "damping": 0.4,
                "avoidOverlap": 0.2,
            },
            "stabilization": {"enabled": True, "iterations": 150, "fit": True},
        },
        "layout": {"improvedLayout": False},
    }
    net.set_options(json.dumps(opsi))

    hasil = net.generate_html()
    sisipan = (
        "<script>"
        "if (window.network) { network.fit({ animation: false }); }"
        "</script>"
    )
    return hasil.replace("</body>", sisipan + "</body>")
