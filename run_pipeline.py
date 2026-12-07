"""Jalankan pipeline jaringan paper dari terminal.

Contoh:
    python run_pipeline.py --tahap 1
    python run_pipeline.py --tahap 2
    python run_pipeline.py --tahap 12
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from app.network_build import jalankan_tahap3, jalankan_tahap4  # noqa: E402
from app.paper_fetch import jalankan_tahap1  # noqa: E402
from app.relation_build import jalankan_tahap2  # noqa: E402

# ...\Webmining\aplikasi-paper-network -> ...\Pencarian & Penambangan Web
WEBMINING = BASE.parents[1] if len(BASE.parents) > 1 else BASE
CSV_BAWAAN = WEBMINING / "Code" / "1_skrip_python" / "slr_tpl" / "hasil_gabungan.csv"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ambil metadata paper lalu susun tabel relasi."
    )
    parser.add_argument(
        "--tahap",
        default="1234",
        help="tahap yang dijalankan, gabungan angka 1, 2, 3, 4 (default 1234)",
    )
    parser.add_argument(
        "--csv",
        default=str(CSV_BAWAAN),
        help="CSV hasil crawl berisi kolom doi",
    )
    parser.add_argument(
        "--email",
        default="230411100060@student.trunojoyo.ac.id",
        help="email untuk polite pool OpenAlex/Crossref",
    )
    parser.add_argument("--raw", default=str(BASE / "data" / "raw"))
    parser.add_argument("--processed", default=str(BASE / "data" / "processed"))
    parser.add_argument(
        "--ulang",
        action="store_true",
        help="ambil ulang metadata yang sudah tersimpan",
    )
    parser.add_argument("--batas", type=int, default=None, help="batasi jumlah DOI")
    args = parser.parse_args()

    tahap = args.tahap.strip()
    if not tahap or set(tahap) - {"1", "2", "3", "4"}:
        parser.error("--tahap hanya boleh berisi angka 1, 2, 3, dan 4, misalnya 12 atau 1234")

    if "1" in tahap:
        jalankan_tahap1(
            csv_path=args.csv,
            raw_dir=args.raw,
            email=args.email,
            ulang=args.ulang,
            batas=args.batas,
        )

    if "2" in tahap:
        jalankan_tahap2(
            raw_dir=args.raw,
            processed_dir=args.processed,
            email=args.email,
        )

    if "3" in tahap:
        jalankan_tahap3(processed_dir=args.processed)

    if "4" in tahap:
        jalankan_tahap4(processed_dir=args.processed)


if __name__ == "__main__":
    main()
