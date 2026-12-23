"""TextRank untuk meringkas dokumen hasil crawling.

Node graph = kalimat. Bobot sisi = cosine similarity antar kalimat (TF-IDF).
Sisi dengan similarity di bawah threshold dibuang.

Sumber dokumen bisa berupa URL (crawl), DOI paper (OpenAlex/Crossref),
file PDF yang diunggah, atau teks manual.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any

import networkx as nx
import pandas as pd
import requests
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.paper_fetch import normalisasi_doi

USER_AGENT = (
    "aplikasi-crawler-pagerank/1.0 "
    "(mailto:230411100060@student.trunojoyo.ac.id)"
)
OPENALEX_URL = "https://api.openalex.org"
CROSSREF_URL = "https://api.crossref.org"
EMAIL_KONTAK = "230411100060@student.trunojoyo.ac.id"


@dataclass
class HasilTextRank:
    url: str
    judul: str
    teks: str
    kalimat: list[str]
    matriks_kemiripan: list[list[float]]
    graph: nx.Graph
    peringkat: pd.DataFrame
    ringkasan: list[str]
    threshold: float


def crawl_dokumen(url: str, batas_paragraf: int = 30, timeout: int = 20) -> tuple[str, str]:
    """Ambil judul dan teks paragraf dari halaman web."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
    }
    respon = None
    pesan_galat = ""
    for percobaan in range(3):
        try:
            respon = requests.get(url, headers=headers, timeout=timeout)
            if respon.status_code == 429 or respon.status_code >= 500:
                pesan_galat = f"HTTP {respon.status_code}"
                time.sleep(2 * (percobaan + 1))
                continue
            break
        except requests.RequestException as galat:
            pesan_galat = str(galat)
            if percobaan == 2:
                raise ValueError(f"Gagal mengakses URL: {pesan_galat}") from galat
            time.sleep(2 * (percobaan + 1))

    if respon is None:
        raise ValueError(f"Gagal mengakses URL ({pesan_galat}).")
    if respon.status_code == 429:
        raise ValueError(
            "Situs menolak crawl otomatis (HTTP 429 / robot policy). "
            "Coba sumber lain: DOI paper, unggah PDF, atau tempel teks manual."
        )
    if respon.status_code != 200:
        raise ValueError(f"Halaman mengembalikan HTTP {respon.status_code}.")

    respon.encoding = respon.apparent_encoding or respon.encoding

    soup = BeautifulSoup(respon.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
        tag.decompose()

    judul = soup.title.get_text(" ", strip=True) if soup.title else ""
    paragraf: list[str] = []
    for p in soup.find_all(["p", "li"]):
        teks = " ".join(p.get_text(" ", strip=True).split())
        if len(teks) > 40:
            paragraf.append(teks)
        if len(paragraf) >= batas_paragraf:
            break

    # fallback: kalau paragraf sedikit, ambil teks body
    if len(paragraf) < 3:
        body = " ".join(soup.get_text(" ", strip=True).split())
        if body:
            paragraf = [body]

    return judul, "\n".join(paragraf)


def susun_abstrak_terbalik(inverted_index: dict[str, list[int]]) -> str:
    """Susun kembali abstrak OpenAlex dari indeks terbalik kata -> posisi."""
    if not inverted_index:
        return ""
    posisi: dict[int, str] = {}
    for kata, indeks in inverted_index.items():
        for i in indeks:
            posisi[i] = kata
    return " ".join(posisi[i] for i in sorted(posisi))


def bersihkan_abstrak_html(teks: str) -> str:
    """Bersihkan abstrak Crossref yang kadang masih berisi tag JATS."""
    if not teks:
        return ""
    return " ".join(BeautifulSoup(teks, "html.parser").get_text(" ", strip=True).split())


def ambil_dokumen_doi(doi: str, timeout: int = 30) -> tuple[str, str]:
    """Ambil judul dan abstrak paper lewat OpenAlex, cadangan Crossref."""
    doi_bersih = normalisasi_doi(doi)
    if not doi_bersih:
        raise ValueError("DOI kosong. Contoh: 10.1007/s10479-022-05061-z")
    if "/" not in doi_bersih:
        raise ValueError("Format DOI tidak valid. Contoh: 10.1007/s10479-022-05061-z")

    sesi = requests.Session()
    sesi.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    })
    params = {"mailto": EMAIL_KONTAK}

    judul = ""
    abstrak = ""
    try:
        oa = sesi.get(
            f"{OPENALEX_URL}/works/doi:{doi_bersih}",
            params=params,
            timeout=timeout,
        )
        if oa.status_code == 200:
            work = oa.json()
            judul = work.get("title") or work.get("display_name") or ""
            abstrak = susun_abstrak_terbalik(work.get("abstract_inverted_index") or {})
    except (requests.RequestException, ValueError):
        pass

    if not abstrak:
        try:
            cr = sesi.get(
                f"{CROSSREF_URL}/works/{doi_bersih}",
                params=params,
                timeout=timeout,
            )
            if cr.status_code == 200:
                pesan: dict[str, Any] = cr.json().get("message") or {}
                judul = judul or " ".join(pesan.get("title") or [])
                abstrak = bersihkan_abstrak_html(pesan.get("abstract") or "")
        except (requests.RequestException, ValueError):
            pass

    if not abstrak:
        raise ValueError(
            f"Abstrak untuk DOI {doi_bersih} tidak tersedia di OpenAlex/Crossref. "
            "Coba DOI lain, unggah PDF paper, atau tempel teks manual."
        )

    teks = f"{judul}. {abstrak}" if judul else abstrak
    return judul or "(tanpa judul)", teks


def ekstrak_pdf(berkas: Any, batas_halaman: int = 25) -> tuple[str, str]:
    """Ambil teks dari file PDF yang diunggah (maksimal batas_halaman)."""
    try:
        from pypdf import PdfReader
    except ImportError as galat:
        raise ValueError("pypdf belum terpasang; tambahkan ke requirements.txt.") from galat

    try:
        pembaca = PdfReader(berkas)
        halaman = pembaca.pages[:batas_halaman]
        potongan = [" ".join((p.extract_text() or "").split()) for p in halaman]
    except Exception as galat:
        raise ValueError(f"Gagal membaca file PDF: {galat}") from galat

    teks = "\n".join(p for p in potongan if p)
    if len(teks.strip()) < 50:
        raise ValueError(
            "Teks PDF tidak terbaca (kemungkinan PDF scan/gambar). "
            "Coba PDF berbasis teks atau tempel teks manual."
        )

    nama = getattr(berkas, "name", "") or "PDF"
    return nama, teks


def pecah_kalimat(teks: str, min_kata: int = 4, min_karakter: int = 25) -> list[str]:
    """Pecah dokumen jadi daftar kalimat."""
    teks = teks.replace("\n", " ")
    teks = " ".join(teks.split())
    # pisah berdasarkan tanda akhir kalimat diikuti spasi/huruf kapital/angka
    bagian = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'\(])", teks)
    if len(bagian) <= 1:
        bagian = re.split(r"(?<=[.!?])\s+", teks)

    hasil: list[str] = []
    for kalimat in bagian:
        kalimat = kalimat.strip(" -\t")
        if len(kalimat) < min_karakter:
            continue
        if len(kalimat.split()) < min_kata:
            continue
        hasil.append(kalimat)
    return hasil


def hitung_textrank(
    kalimat: list[str],
    threshold: float = 0.2,
    alpha: float = 0.85,
) -> tuple[list[list[float]], nx.Graph, pd.DataFrame]:
    """Bangun matriks similarity, graph kalimat, lalu hitung PageRank."""
    if len(kalimat) < 2:
        kosong = nx.Graph()
        if kalimat:
            kosong.add_node(0)
        tabel = pd.DataFrame([
            {"id": 0, "kalimat": "K1", "teks": kalimat[0] if kalimat else "", "skor": 1.0, "derajat": 0}
        ]) if kalimat else pd.DataFrame(columns=["id", "kalimat", "teks", "skor", "derajat"])
        return [[1.0] * len(kalimat) for _ in kalimat], kosong, tabel

    vectorizer = TfidfVectorizer(lowercase=True)
    matriks_tfidf = vectorizer.fit_transform(kalimat)
    sim = cosine_similarity(matriks_tfidf)

    graph = nx.Graph()
    for i, teks in enumerate(kalimat):
        graph.add_node(i, teks=teks, label=f"K{i + 1}")

    for i in range(len(kalimat)):
        for j in range(i + 1, len(kalimat)):
            bobot = float(sim[i, j])
            if bobot >= threshold:
                graph.add_edge(i, j, weight=bobot)

    # PageRank butuh bobot; kalau node terisolasi, pagerank tetap memberi nilai dasar
    skor = nx.pagerank(graph, alpha=alpha, weight="weight")

    baris = []
    for i, teks in enumerate(kalimat):
        baris.append({
            "id": i,
            "kalimat": f"K{i + 1}",
            "teks": teks,
            "skor": float(skor.get(i, 0.0)),
            "derajat": int(graph.degree(i)),
        })

    tabel = pd.DataFrame(baris).sort_values("skor", ascending=False).reset_index(drop=True)
    tabel.insert(0, "peringkat", range(1, len(tabel) + 1))
    return sim.tolist(), graph, tabel


def buat_ringkasan(kalimat: list[str], peringkat: pd.DataFrame, jumlah: int = 3) -> list[str]:
    """Ambil kalimat skor tertinggi, kembalikan sesuai urutan asli dokumen."""
    if peringkat.empty or not kalimat:
        return []
    jumlah = max(1, min(jumlah, len(kalimat)))
    terpilih = peringkat.head(jumlah)["id"].astype(int).tolist()
    terpilih_urut = sorted(terpilih)
    return [kalimat[i] for i in terpilih_urut]


def jalankan_textrank(
    url: str = "",
    teks_manual: str = "",
    doi: str = "",
    file_pdf: Any = None,
    threshold: float = 0.2,
    jumlah_ringkasan: int = 3,
    batas_paragraf: int = 30,
    batas_halaman: int = 25,
) -> HasilTextRank:
    """Ambil dokumen (URL/DOI/PDF/teks), pecah kalimat, bangun graph, hitung TextRank."""
    judul = ""
    if file_pdf is not None:
        judul, teks = ekstrak_pdf(file_pdf, batas_halaman=batas_halaman)
        url_sumber = f"PDF: {judul}"
    elif doi.strip():
        judul, teks = ambil_dokumen_doi(doi)
        url_sumber = f"DOI: {normalisasi_doi(doi)}"
    elif teks_manual.strip():
        teks = teks_manual.strip()
        url_sumber = url.strip() or "(teks manual)"
        judul = "Teks manual"
    else:
        url_sumber = url.strip()
        judul, teks = crawl_dokumen(url_sumber, batas_paragraf=batas_paragraf)

    kalimat = pecah_kalimat(teks)
    matriks, graph, peringkat = hitung_textrank(kalimat, threshold=threshold)
    ringkasan = buat_ringkasan(kalimat, peringkat, jumlah=jumlah_ringkasan)

    return HasilTextRank(
        url=url_sumber,
        judul=judul,
        teks=teks,
        kalimat=kalimat,
        matriks_kemiripan=matriks,
        graph=graph,
        peringkat=peringkat,
        ringkasan=ringkasan,
        threshold=threshold,
    )
