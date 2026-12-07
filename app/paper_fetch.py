"""Tahap 1: ambil metadata mentah paper dari OpenAlex, cadangan Crossref.

Hasil mentah disimpan satu file JSON per DOI di data/raw/papers/, lengkap dengan
respons asli OpenAlex. Jadi kalau nanti butuh field lain, tidak perlu ambil ulang
dari internet.
"""

from __future__ import annotations

import csv
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

OPENALEX_URL = "https://api.openalex.org"
CROSSREF_URL = "https://api.crossref.org"


def sekarang() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def normalisasi_doi(doi: Any) -> str:
    """Samakan bentuk DOI: buang awalan URL, huruf kecil, tanpa titik di akhir."""
    if not doi:
        return ""
    teks = str(doi).strip().lower()
    teks = re.sub(r"^(https?://(?:dx\.)?doi\.org/|doi:\s*)", "", teks)
    return teks.strip().rstrip(".")


def normalisasi_id_openalex(nilai: Any) -> str:
    """Ubah https://openalex.org/W123 jadi W123."""
    if not nilai:
        return ""
    return str(nilai).rstrip("/").rsplit("/", 1)[-1]


def nama_file_aman(doi: str, maksimal: int = 110) -> str:
    bersih = re.sub(r"[^a-z0-9]+", "_", doi.lower()).strip("_")
    if len(bersih) > maksimal:
        bersih = bersih[:maksimal].rstrip("_")
    return bersih or "tanpa_doi"


def buat_sesi(email: str) -> requests.Session:
    sesi = requests.Session()
    agen = "aplikasi-paper-network/1.0"
    if email:
        agen = f"{agen} (mailto:{email})"
    sesi.headers.update({"User-Agent": agen, "Accept": "application/json"})
    return sesi


def ambil_json(
    sesi: requests.Session,
    url: str,
    params: dict[str, Any] | None = None,
    label: str = "",
    ulang: int = 4,
    jeda: float = 0.12,
) -> Any:
    """GET JSON dengan pengulangan sederhana. 404 dianggap 'tidak ada'."""
    pesan = ""
    for percobaan in range(ulang):
        time.sleep(jeda)
        try:
            respons = sesi.get(url, params=params, timeout=45)
        except requests.RequestException as galat:
            pesan = f"koneksi: {galat}"
            time.sleep(1.5 * (percobaan + 1))
            continue

        if respons.status_code == 404:
            return None
        if respons.status_code == 429:
            pesan = "HTTP 429 (batas laju)"
            time.sleep(3 * (percobaan + 1))
            continue
        if respons.status_code >= 500:
            pesan = f"HTTP {respons.status_code}"
            time.sleep(2 * (percobaan + 1))
            continue
        if respons.status_code != 200:
            return {
                "_error": f"HTTP {respons.status_code}",
                "_body": respons.text[:300],
            }
        try:
            return respons.json()
        except ValueError:
            return {"_error": "respons bukan JSON", "_body": respons.text[:300]}

    return {"_error": pesan or "gagal setelah beberapa percobaan"}


def ambil_openalex(sesi: requests.Session, doi: str, email: str) -> Any:
    params = {"mailto": email} if email else None
    return ambil_json(
        sesi,
        f"{OPENALEX_URL}/works/doi:{doi}",
        params=params,
        label=f"OpenAlex {doi}",
    )


def ambil_crossref(sesi: requests.Session, doi: str, email: str) -> Any:
    params = {"mailto": email} if email else None
    data = ambil_json(
        sesi,
        f"{CROSSREF_URL}/works/{doi}",
        params=params,
        label=f"Crossref {doi}",
    )
    if isinstance(data, dict) and "message" in data:
        return data["message"]
    return data


def ringkas_openalex(work: Any) -> dict[str, Any]:
    """Ambil field yang dipakai pipeline dari respons OpenAlex."""
    if not isinstance(work, dict) or "_error" in work or not work.get("id"):
        return {}

    lokasi = work.get("primary_location") or {}
    sumber = (lokasi.get("source") or {}).get("display_name")

    penulis: list[dict[str, str]] = []
    for urutan, a in enumerate(work.get("authorships") or [], start=1):
        orang = (a.get("author") or {}).get("display_name") or a.get("raw_author_name")
        if not orang:
            continue
        penulis.append(
            {
                "urutan": urutan,
                "nama": orang,
                "id": normalisasi_id_openalex((a.get("author") or {}).get("id")),
                "institusi": "; ".join(
                    i.get("display_name", "")
                    for i in (a.get("institutions") or [])
                    if i.get("display_name")
                ),
                "negara": "; ".join(
                    sorted(
                        {
                            n
                            for i in (a.get("institutions") or [])
                            for n in (i.get("country_code") or "").split(";")
                            if n
                        }
                    )
                ),
            }
        )

    return {
        "openalex_id": normalisasi_id_openalex(work.get("id")),
        "doi": normalisasi_doi(work.get("doi")),
        "judul": work.get("title") or work.get("display_name") or "",
        "tahun": work.get("publication_year"),
        "jurnal": sumber or "",
        "jenis": work.get("type") or "",
        "sitasi": work.get("cited_by_count"),
        "referensi": [
            normalisasi_id_openalex(x) for x in (work.get("referenced_works") or [])
        ],
        "penulis": penulis,
        "kata_kunci": [
            {"kata": k.get("display_name"), "skor": k.get("score")}
            for k in (work.get("keywords") or [])
            if k.get("display_name")
        ],
        "topik": [
            t.get("display_name") for t in (work.get("topics") or []) if t.get("display_name")
        ][:5],
        "abstrak_ada": bool(work.get("abstract_inverted_index")),
        "akses_terbuka": (work.get("open_access") or {}).get("is_oa"),
        "pdf_url": (work.get("best_oa_location") or {}).get("pdf_url"),
    }


def ringkas_crossref(msg: Any) -> dict[str, Any]:
    """Ambil daftar referensi dan identitas dasar dari respons Crossref."""
    if not isinstance(msg, dict) or "_error" in msg:
        return {}

    judul = " ".join(msg.get("title") or []) or msg.get("title") or ""
    penulis: list[str] = []
    for a in msg.get("author") or []:
        nama = " ".join(filter(None, [a.get("given"), a.get("family")])) or a.get("name")
        if nama:
            penulis.append(nama)

    referensi: list[dict[str, Any]] = []
    for r in msg.get("reference") or []:
        doi = normalisasi_doi(r.get("DOI"))
        if not doi:
            continue
        referensi.append(
            {
                "doi": doi,
                "judul": r.get("article-title") or r.get("volume-title") or "",
                "tahun": r.get("year"),
                "teks": r.get("unstructured") or "",
            }
        )

    return {
        "doi": normalisasi_doi(msg.get("DOI")),
        "judul": judul,
        "tahun": (
            (msg.get("issued") or {}).get("date-parts", [[None]])[0][0]
            if msg.get("issued")
            else None
        ),
        "jurnal": " ".join(msg.get("container-title") or []),
        "jenis": msg.get("type") or "",
        "sitasi": msg.get("is-referenced-by-count"),
        "referensi": referensi,
        "penulis": penulis,
    }


def baca_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as berkas:
        return list(csv.DictReader(berkas))


def jalankan_tahap1(
    csv_path: str | Path,
    raw_dir: str | Path,
    email: str = "",
    ulang: bool = False,
    batas: int | None = None,
) -> dict[str, Any]:
    """Ambil metadata untuk setiap DOI unik di CSV hasil crawl."""
    path_csv = Path(csv_path)
    if not path_csv.exists():
        raise FileNotFoundError(f"CSV tidak ketemu: {path_csv}")

    baris = baca_csv(path_csv)
    unik: dict[str, dict[str, str]] = {}
    duplikat = 0
    tanpa_doi = 0
    for b in baris:
        doi = normalisasi_doi(b.get("doi"))
        if not doi:
            tanpa_doi += 1
            continue
        if doi in unik:
            duplikat += 1
            continue
        unik[doi] = b

    daftar_doi = list(unik)
    if batas:
        daftar_doi = daftar_doi[:batas]

    folder = Path(raw_dir) / "papers"
    folder.mkdir(parents=True, exist_ok=True)
    log_path = Path(raw_dir).parent / "processed" / "log_fetch.csv"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    sesi = buat_sesi(email)
    log: list[dict[str, Any]] = []

    print(f"Tahap 1: {len(daftar_doi)} DOI unik dari {len(baris)} baris")
    if duplikat or tanpa_doi:
        print(f"  ({duplikat} duplikat dan {tanpa_doi} tanpa DOI dilewati)")

    for nomor, doi in enumerate(daftar_doi, start=1):
        tujuan = folder / f"{nama_file_aman(doi)}.json"

        if tujuan.exists() and not ulang:
            try:
                rekaman = json.loads(tujuan.read_text(encoding="utf-8"))
                status = rekaman.get("status", "tersimpan")
                sumber_hasil = "cache"
            except (OSError, json.JSONDecodeError):
                status = "gagal_baca_cache"
                sumber_hasil = "cache rusak"
                rekaman = None
        else:
            rekaman = None
            sumber_hasil = "baru"

        if rekaman is None:
            oa = ambil_openalex(sesi, doi, email)
            oa_valid = isinstance(oa, dict) and "_error" not in oa and oa.get("id")

            # Crossref dipakai kalau OpenAlex tidak punya papernya atau tidak
            # punya daftar referensi sama sekali.
            cr = None
            if not oa_valid or not (oa.get("referenced_works") or []):
                cr = ambil_crossref(sesi, doi, email)
            cr_valid = isinstance(cr, dict) and "_error" not in cr and cr.get("DOI")

            status = "openalex" if oa_valid else ("crossref" if cr_valid else "tidak_ketemu")
            rekaman = {
                "doi": doi,
                "status": status,
                "input": unik[doi],
                "openalex": oa,
                "crossref": cr,
                "diambil_pada": sekarang(),
            }
            try:
                tujuan.write_text(
                    json.dumps(rekaman, ensure_ascii=False, indent=1),
                    encoding="utf-8",
                )
            except OSError as galat:
                print(f"  gagal menulis {tujuan.name}: {galat}")

        oa_r = ringkas_openalex(rekaman.get("openalex")) if rekaman else {}
        cr_r = ringkas_crossref(rekaman.get("crossref")) if rekaman else {}
        judul = oa_r.get("judul") or cr_r.get("judul") or (unik[doi].get("title") or "")

        log.append(
            {
                "doi": doi,
                "judul": judul,
                "status": status,
                "referensi_openalex": len(oa_r.get("referensi") or []),
                "referensi_crossref": len(cr_r.get("referensi") or []),
                "sumber": sumber_hasil,
            }
        )

        if nomor % 10 == 0 or nomor == len(daftar_doi):
            _tulis_log(log_path, log)
            print(
                f"  [{nomor}/{len(daftar_doi)}] "
                f"{status:12s} ref={len(oa_r.get('referensi') or [])} "
                f"| {judul[:60]}"
            )

    _tulis_log(log_path, log)

    hitung: dict[str, int] = {}
    for entri in log:
        hitung[entri["status"]] = hitung.get(entri["status"], 0) + 1

    ringkasan = {
        "baris_csv": len(baris),
        "doi_unik": len(daftar_doi),
        "duplikat": duplikat,
        "tanpa_doi": tanpa_doi,
        "status": hitung,
        "log": str(log_path),
    }

    print("Ringkasan tahap 1")
    print(f"  DOI unik      : {len(daftar_doi)}")
    for status, jumlah in sorted(hitung.items()):
        print(f"  {status:14s}: {jumlah}")
    print(f"  Log           : {log_path}")

    return ringkasan


def _tulis_log(path: Path, log: list[dict[str, Any]]) -> None:
    kolom = ["doi", "judul", "status", "referensi_openalex", "referensi_crossref", "sumber"]
    with path.open("w", encoding="utf-8-sig", newline="") as berkas:
        penulis = csv.DictWriter(berkas, fieldnames=kolom)
        penulis.writeheader()
        penulis.writerows(log)
