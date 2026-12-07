# Daftar Project yang Akan Di-deploy ke Server LAB

Nama: ................................
NIM: 230411100060
Mata kuliah: Pencarian dan Penambangan Web
Target deploy: Kamis, 10 Desember 2026

## Pembagian port

Port host dibedakan per mahasiswa, mulai 9001. Port di dalam container tetap
8501 karena itu port Streamlit. Project ini memakai port host 9006.

| No | Nama Project | Repository | Port Host | Port Container | Status |
|----|--------------|------------|-----------|----------------|--------|
| 1  | Aplikasi Web Mining (Crawler + PageRank dan Jaringan Paper) | https://github.com/dummymhs/aplikasi-crawler-pagerank | 9006 | 8501 | Siap deploy |

Project lain menyusul di bawahnya dengan port sesuai pembagian. Tiap project
punya folder dan `docker-compose.yml` sendiri supaya tidak bentrok.

## Deploy

```bash
git clone https://github.com/dummymhs/aplikasi-crawler-pagerank.git
cd aplikasi-crawler-pagerank
docker compose up -d --build
```

Akses: `http://IP_SERVER:9006`

Perawatan:

```bash
docker compose ps
docker compose logs -f
docker compose down
```

Port di `docker-compose.yml` sudah diset 9006. Kalau pembagian dari laboratorium
berubah, angka di sisi kiri bagian `ports` diganti lalu container dijalankan
ulang.
