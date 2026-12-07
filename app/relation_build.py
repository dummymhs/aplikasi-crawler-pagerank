"""Tahap 2: bersihkan metadata, cocokkan referensi, susun tabel relasi.

Masukan : data/raw/papers/*.json  (hasil tahap 1)
Keluaran: data/processed/paper_master.csv
          data/processed/relasi_referensi.csv
          data/processed/relasi_penulis.csv
          data/processed/relasi_kata_kunci.csv
          data/processed/tanpa_referensi.csv
          data/processed/laporan_tahap2.txt
"""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path
from typing import Any

from .paper_fetch import (
    OPENALEX_URL,
    ambil_json,
    buat_sesi,
    normalisasi_doi,
    normalisasi_id_openalex,
    ringkas_crossref,
    ringkas_openalex,
)

KOLOM_REF = "id,doi,title,publication_year,type,primary_location"


def muat_rekaman(raw_dir: str | Path) -> list[dict[str, Any]]:
    folder = Path(raw_dir) / "papers"
    if not folder.exists():
        raise FileNotFoundError(f"Folder hasil tahap 1 tidak ketemu: {folder}")
    hasil: list[dict[str, Any]] = []
    for berkas in sorted(folder.glob("*.json")):
        try:
            hasil.append(json.loads(berkas.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            print(f"  lewati file rusak: {berkas.name}")
    return hasil


def ambil_detail_referensi(
    sesi,
    daftar_id: list[str],
    cache_path: Path,
    email: str,
    ukuran: int = 40,
) -> dict[str, dict[str, Any]]:
    """Ambil judul/DOI paper yang dirujuk, dibatch 40 ID per permintaan."""
    cache: dict[str, dict[str, Any]] = {}
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cache = {}

    belum = [i for i in daftar_id if i and i not in cache]
    print(
        f"Tahap 2: detail referensi {len(daftar_id)} ID, "
        f"{len(belum)} perlu diambil, {len(daftar_id) - len(belum)} dari cache"
    )

    for mulai in range(0, len(belum), ukuran):
        batch = belum[mulai : mulai + ukuran]
        params = {
            "filter": "ids.openalex:" + "|".join(batch),
            "per-page": ukuran,
            "select": KOLOM_REF,
            "mailto": email,
        }
        data = ambil_json(
            sesi,
            f"{OPENALEX_URL}/works",
            params=params,
            label="detail referensi",
            jeda=0.15,
        )
        if isinstance(data, dict) and "results" in data:
            for w in data["results"]:
                wid = normalisasi_id_openalex(w.get("id"))
                if not wid:
                    continue
                lokasi = w.get("primary_location") or {}
                cache[wid] = {
                    "openalex_id": wid,
                    "doi": normalisasi_doi(w.get("doi")),
                    "judul": w.get("title") or "",
                    "tahun": w.get("publication_year"),
                    "jenis": w.get("type") or "",
                    "jurnal": (lokasi.get("source") or {}).get("display_name") or "",
                }
            for wid in batch:
                cache.setdefault(wid, {})
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(
                json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            print(
                f"  batch {mulai // ukuran + 1}: "
                f"{len(data['results'])} ketemu, total cache {len(cache)}"
            )
        else:
            galat = (data or {}).get("_error", "respons kosong")
            print(f"  batch {mulai // ukuran + 1} gagal: {galat}")

    return cache


def pisah_kata_kunci(teks: str) -> list[str]:
    return [k.strip() for k in teks.replace(",", ";").split(";") if k.strip()]


def jalankan_tahap2(
    raw_dir: str | Path,
    processed_dir: str | Path,
    email: str = "",
) -> dict[str, Any]:
    raw = Path(raw_dir)
    out = Path(processed_dir)
    out.mkdir(parents=True, exist_ok=True)

    rekaman = muat_rekaman(raw)
    if not rekaman:
        raise RuntimeError("Tidak ada rekaman di data/raw/papers. Jalankan tahap 1 dulu.")

    # --- kumpulkan ID referensi untuk diambil detailnya ---
    semua_id: set[str] = set()
    for rec in rekaman:
        oa = ringkas_openalex(rec.get("openalex"))
        semua_id.update(oa.get("referensi") or [])

    sesi = buat_sesi(email)
    cache = ambil_detail_referensi(
        sesi,
        sorted(semua_id),
        raw / "referensi_detail.json",
        email,
    )

    # --- peta seed: DOI dan ID OpenAlex paper yang kita punya ---
    seed_doi: set[str] = set()
    seed_oa: set[str] = set()
    for rec in rekaman:
        doi = normalisasi_doi(rec.get("doi"))
        if doi:
            seed_doi.add(doi)
        oa = ringkas_openalex(rec.get("openalex"))
        if oa.get("openalex_id"):
            seed_oa.add(oa["openalex_id"])

    master: list[dict[str, Any]] = []
    ref_rows: list[dict[str, Any]] = []
    penulis_rows: list[dict[str, Any]] = []
    kk_rows: list[dict[str, Any]] = []

    jumlah_ref_mentah = 0
    untuk_laporan: list[str] = []

    for rec in rekaman:
        seed = rec.get("input") or {}
        oa = ringkas_openalex(rec.get("openalex"))
        cr = ringkas_crossref(rec.get("crossref"))
        doi = normalisasi_doi(rec.get("doi")) or normalisasi_doi(seed.get("doi"))

        judul = oa.get("judul") or cr.get("judul") or seed.get("title") or ""
        tahun = oa.get("tahun") or cr.get("tahun") or seed.get("year") or ""
        jurnal = oa.get("jurnal") or cr.get("jurnal") or seed.get("journal") or ""
        jenis = oa.get("jenis") or cr.get("jenis") or seed.get("doc_type") or ""
        sumber_metadata = (
            "OpenAlex" if oa else ("Crossref" if cr else "tidak ketemu")
        )

        # --- referensi: OpenAlex (ID) + Crossref (DOI), digabung tanpa duplikat ---
        target: dict[str, dict[str, Any]] = {}
        for wid in oa.get("referensi") or []:
            detail = cache.get(wid) or {}
            doi_t = normalisasi_doi(detail.get("doi"))
            kunci = f"doi:{doi_t}" if doi_t else f"oa:{wid}"
            target.setdefault(
                kunci,
                {
                    "tujuan_openalex": wid,
                    "tujuan_doi": doi_t,
                    "tujuan_judul": detail.get("judul") or "",
                    "tujuan_tahun": detail.get("tahun") or "",
                },
            )
            if doi_t:
                target[kunci]["tujuan_openalex"] = detail.get("openalex_id") or wid

        for r in cr.get("referensi") or []:
            doi_t = r.get("doi") or ""
            if not doi_t:
                continue
            kunci = f"doi:{doi_t}"
            entri = target.setdefault(
                kunci,
                {
                    "tujuan_openalex": "",
                    "tujuan_doi": doi_t,
                    "tujuan_judul": r.get("judul") or "",
                    "tujuan_tahun": r.get("tahun") or "",
                },
            )
            if not entri["tujuan_judul"] and r.get("judul"):
                entri["tujuan_judul"] = r["judul"]

        jumlah_ref_mentah += len(oa.get("referensi") or []) + len(cr.get("referensi") or [])

        jumlah_ketemu = 0
        for kunci, e in target.items():
            di_seed = kunci in {f"doi:{d}" for d in seed_doi} or (
                e["tujuan_openalex"] and e["tujuan_openalex"] in seed_oa
            )
            if e["tujuan_judul"]:
                jumlah_ketemu += 1
            ref_rows.append(
                {
                    "sumber_doi": doi,
                    "sumber_openalex": oa.get("openalex_id", ""),
                    "tujuan_openalex": e["tujuan_openalex"],
                    "tujuan_doi": e["tujuan_doi"],
                    "tujuan_judul": e["tujuan_judul"],
                    "tujuan_tahun": e["tujuan_tahun"],
                    "di_seed": int(bool(di_seed)),
                }
            )

        # --- penulis: OpenAlex dulu, cadangan teks dari CSV crawl ---
        penulis = oa.get("penulis") or []
        if penulis:
            for p in penulis:
                penulis_rows.append(
                    {
                        "doi": doi,
                        "urutan": p.get("urutan", ""),
                        "penulis": p.get("nama", ""),
                        "penulis_id": p.get("id", ""),
                        "institusi": p.get("institusi", ""),
                        "negara": p.get("negara", ""),
                        "sumber": "OpenAlex",
                    }
                )
        else:
            for urutan, nama in enumerate(
                [x.strip() for x in (seed.get("authors") or "").split(";") if x.strip()],
                start=1,
            ):
                penulis_rows.append(
                    {
                        "doi": doi,
                        "urutan": urutan,
                        "penulis": nama,
                        "penulis_id": "",
                        "institusi": "",
                        "negara": "",
                        "sumber": seed.get("source") or "",
                    }
                )

        # --- kata kunci: OpenAlex dulu, cadangan kolom keywords CSV crawl ---
        kk = oa.get("kata_kunci") or []
        if kk:
            for k in kk:
                kk_rows.append(
                    {
                        "doi": doi,
                        "kata_kunci": k.get("kata", ""),
                        "skor": k.get("skor", ""),
                        "sumber": "OpenAlex",
                    }
                )
        else:
            for kata in pisah_kata_kunci(seed.get("keywords") or ""):
                kk_rows.append(
                    {
                        "doi": doi,
                        "kata_kunci": kata,
                        "skor": "",
                        "sumber": seed.get("source") or "",
                    }
                )

        status_ref = (
            "ada referensi"
            if target
            else ("tanpa referensi" if sumber_metadata != "tidak ketemu" else "paper tidak ketemu")
        )
        if not target:
            untuk_laporan.append(f"{doi} | {sumber_metadata} | {judul[:80]}")

        master.append(
            {
                "doi": doi,
                "judul": judul,
                "tahun": tahun,
                "jurnal": jurnal,
                "jenis": jenis,
                "openalex_id": oa.get("openalex_id", ""),
                "sitasi": oa.get("sitasi", ""),
                "jumlah_penulis": len(penulis) or len(
                    [x for x in (seed.get("authors") or "").split(";") if x.strip()]
                ),
                "jumlah_kata_kunci": len(kk)
                or len(pisah_kata_kunci(seed.get("keywords") or "")),
                "referensi_unik": len(target),
                "referensi_ketemu_judul": jumlah_ketemu,
                "sumber_metadata": sumber_metadata,
                "status_referensi": status_ref,
                "sumber_awal": seed.get("source") or "",
                "abstrak_ada": int(bool(oa.get("abstrak_ada") or seed.get("abstract"))),
                "akses_terbuka": oa.get("akses_terbuka", ""),
            }
        )

    # --- tulis CSV ---
    _tulis_csv(
        out / "paper_master.csv",
        master,
        [
            "doi",
            "judul",
            "tahun",
            "jurnal",
            "jenis",
            "openalex_id",
            "sitasi",
            "jumlah_penulis",
            "jumlah_kata_kunci",
            "referensi_unik",
            "referensi_ketemu_judul",
            "sumber_metadata",
            "status_referensi",
            "sumber_awal",
            "abstrak_ada",
            "akses_terbuka",
        ],
    )
    _tulis_csv(
        out / "relasi_referensi.csv",
        ref_rows,
        [
            "sumber_doi",
            "sumber_openalex",
            "tujuan_openalex",
            "tujuan_doi",
            "tujuan_judul",
            "tujuan_tahun",
            "di_seed",
        ],
    )
    _tulis_csv(
        out / "relasi_penulis.csv",
        penulis_rows,
        ["doi", "urutan", "penulis", "penulis_id", "institusi", "negara", "sumber"],
    )
    _tulis_csv(
        out / "relasi_kata_kunci.csv",
        kk_rows,
        ["doi", "kata_kunci", "skor", "sumber"],
    )
    _tulis_csv(
        out / "tanpa_referensi.csv",
        [
            {
                "doi": baris["doi"],
                "judul": baris["judul"],
                "tahun": baris["tahun"],
                "sumber_metadata": baris["sumber_metadata"],
            }
            for baris in master
            if baris["referensi_unik"] == 0
        ],
        ["doi", "judul", "tahun", "sumber_metadata"],
    )

    # --- ringkasan ---
    jumlah_ref_unik = len({(r["tujuan_doi"] or r["tujuan_openalex"]) for r in ref_rows})
    ref_ketemu = len({(r["tujuan_doi"] or r["tujuan_openalex"]) for r in ref_rows if r["tujuan_judul"]})
    ref_di_seed = len(
        {(r["tujuan_doi"] or r["tujuan_openalex"]) for r in ref_rows if r["di_seed"]}
    )
    per_paper = [b["referensi_unik"] for b in master]
    ada_ref = [b for b in master if b["referensi_unik"] > 0]
    hitung_meta: dict[str, int] = {}
    for b in master:
        hitung_meta[b["sumber_metadata"]] = hitung_meta.get(b["sumber_metadata"], 0) + 1

    ringkasan = {
        "jumlah_paper": len(master),
        "sumber_metadata": hitung_meta,
        "punya_referensi": len(ada_ref),
        "tanpa_referensi": len(master) - len(ada_ref),
        "persen_punya_referensi": round(100 * len(ada_ref) / len(master), 1) if master else 0,
        "referensi_mentah": jumlah_ref_mentah,
        "referensi_unik": jumlah_ref_unik,
        "referensi_ketemu_judul": ref_ketemu,
        "referensi_di_dalam_seed": ref_di_seed,
        "rata_rata_per_paper": round(statistics.mean(per_paper), 1) if per_paper else 0,
        "median_per_paper": statistics.median(per_paper) if per_paper else 0,
        "maks_per_paper": max(per_paper) if per_paper else 0,
        "paper_punya_penulis": len({r["doi"] for r in penulis_rows if r["penulis"]}),
        "paper_punya_kata_kunci": len({r["doi"] for r in kk_rows if r["kata_kunci"]}),
    }

    baris_laporan = [
        "LAPORAN TAHAP 2 - PEMBERSIHAN METADATA DAN RELASI",
        f"Dibuat: {__import__('datetime').datetime.now().isoformat(timespec='seconds')}",
        "",
        f"Paper diproses              : {ringkasan['jumlah_paper']}",
    ]
    for sumber, jumlah in sorted(hitung_meta.items()):
        baris_laporan.append(f"  metadata dari {sumber:<12}: {jumlah}")
    baris_laporan += [
        "",
        f"Punya daftar referensi      : {len(ada_ref)} "
        f"({ringkasan['persen_punya_referensi']}%)",
        f"Tanpa daftar referensi      : {len(master) - len(ada_ref)}",
        f"Referensi mentah (gabungan) : {jumlah_ref_mentah}",
        f"Referensi unik              : {jumlah_ref_unik}",
        f"  ketemu judul/DOI          : {ref_ketemu}",
        f"  ada di dalam 113 seed     : {ref_di_seed}",
        f"Rata-rata per paper         : {ringkasan['rata_rata_per_paper']}",
        f"Median per paper            : {ringkasan['median_per_paper']}",
        f"Terbanyak satu paper        : {ringkasan['maks_per_paper']}",
        "",
        f"Paper dengan penulis        : {ringkasan['paper_punya_penulis']}",
        f"Paper dengan kata kunci     : {ringkasan['paper_punya_kata_kunci']}",
        "",
        "Contoh paper tanpa referensi:",
    ]
    baris_laporan += [f"  {x}" for x in untuk_laporan[:15]] or ["  (tidak ada)"]

    teks = "\n".join(baris_laporan)
    (out / "laporan_tahap2.txt").write_text(teks, encoding="utf-8")
    print()
    print(teks)

    return ringkasan


def _tulis_csv(path: Path, baris: list[dict[str, Any]], kolom: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as berkas:
        penulis = csv.DictWriter(berkas, fieldnames=kolom, extrasaction="ignore")
        penulis.writeheader()
        penulis.writerows(baris)
    print(f"  tulis {path.name}: {len(baris)} baris")
