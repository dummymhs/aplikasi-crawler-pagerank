# Laporan Proyek Aplikasi Web Mining

Mata kuliah: Pencarian dan Penambangan Web
NIM: 230411100060

## 1. Ringkasan

Aplikasi ini menggabungkan dua modul Web Mining dalam satu antarmuka
Streamlit. Modul pertama adalah crawler website dengan analisis tautan
menggunakan PageRank. Modul kedua adalah analisis jaringan paper untuk
systematic literature review.

Kedua modul bisa dibuka lewat menu di sidebar. Modul crawler mengambil halaman
dari satu website, membentuk graph tautan antarhalaman, lalu menghitung skor
PageRank. Modul jaringan paper memakai 113 paper tentang sistem informasi gudang
label dan membangun jaringan sitasi, ko-sitasi, penulis, serta kata kunci.

Aplikasi disiapkan untuk server kampus dengan Docker pada port 9006.

## 2. Latar Belakang dan Tujuan

Web Mining tidak hanya soal mengambil halaman dari internet. Ada dua analisis
yang biasa dipakai. Analisis tautan melihat hubungan antarhalaman atau
antardokumen untuk mencari simpul yang penting. Analisis bibliografi melihat
hubungan antarpaper lewat daftar referensi untuk memetakan tema dan rujukan
utama.

Proyek ini menyatukan keduanya supaya tidak perlu membuka dua aplikasi
terpisah.

Tujuan proyek:

1. Membuat crawler yang bisa mengambil halaman, mengekstrak tautan, dan
   menghitung PageRank.
2. Menyediakan versi terminal untuk crawl dalam jumlah besar.
3. Membangun empat jaringan paper dari metadata dan daftar referensi.
4. Menyediakan visualisasi interaktif serta unduhan CSV dan GraphML.
5. Menyiapkan deployment Docker untuk server laboratorium.

## 3. Batasan

- Crawler bekerja pada HTML yang dikirim server. Halaman yang isinya baru muncul
  lewat JavaScript tidak ikut terbaca.
- Secara default crawler hanya mengikuti tautan dalam domain yang sama. Opsi
  lintas domain tersedia di `run_crawl.py`.
- Antarmuka web membatasi crawl sampai 300 halaman. Untuk jumlah besar dipakai
  `run_crawl.py`.
- Data paper yang dipakai terbit 2021 sampai 2026. Ada 115 baris unik, 113 di
  antaranya punya DOI.
- Analisis paper memakai metadata dan daftar referensi, bukan isi penuh PDF.
- Bibliographic coupling belum dibuat.

## 4. Metode

### 4.1 Crawler dan PageRank

Crawler berjalan dengan BFS dari URL awal. Setiap halaman diambil, tag
`<a href>` diekstrak, lalu tautan yang masih memenuhi aturan domain dimasukkan
ke antrean. Pasangan halaman asal dan tujuan disimpan sebagai busur graph
berarah.

Menu header, footer, sidebar, dan navigasi bisa diabaikan. Tujuannya agar tautan
menu yang muncul di semua halaman tidak membuat graph hampir lengkap. Setelah
crawl selesai, PageRank dihitung dengan alpha 0,85.

Versi terminal `run_crawl.py` menyimpan hasil ke `output/` dalam bentuk CSV
ranking, CSV busur, dan GraphML.

### 4.2 Jaringan paper

Pipeline paper terdiri atas empat tahap.

Tahap pertama mengambil metadata tiap DOI dari OpenAlex. Respons mentah
disimpan di `data/raw/papers/`, sedangkan detail referensi disimpan di
`data/raw/referensi_detail.json`.

Tahap kedua menormalisasi DOI, judul, tahun, penulis, dan kata kunci. Referensi
dicocokkan ke paper seed lain atau ke referensi lain lewat DOI atau ID OpenAlex.
Hasilnya berupa tabel paper, tabel relasi referensi, relasi penulis, relasi kata
kunci, dan daftar paper tanpa referensi.

Tahap ketiga membangun jaringan sitasi dan ko-sitasi. Sitasi memakai graf
berarah dari paper pengutip ke paper yang dikutip. Ko-sitasi menghubungkan dua
referensi yang dikutip bersama oleh paper seed; bobot busur adalah jumlah paper
yang mengutip pasangan itu.

Tahap keempat membangun jaringan penulis dan kata kunci. Dua penulis terhubung
kalau pernah menulis bersama. Dua kata kunci terhubung kalau muncul di paper
yang sama. Bobot busur menunjukkan jumlah paper yang mendukung hubungan
tersebut.

### 4.3 Perangkat

Python 3.12, requests, BeautifulSoup, pandas, NetworkX, pyvis, Streamlit, dan
Docker.

## 5. Hasil

### 5.1 Modul crawler

Antarmuka crawler menyediakan pengaturan URL awal, jumlah halaman, kedalaman,
jeda antar request, faktor damping, opsi satu domain, dan opsi abaikan navigasi.
Hasilnya ditampilkan dalam lima tab: ranking PageRank, graph, matriks adjacency,
unduhan data, dan catatan.

Contoh crawl yang tersimpan di `output/` memuat 100 halaman dan 907 busur. Tiga
halaman teratas adalah halaman depan, kebijakan cookie, dan kategori headlines.
Skor bisa berubah kalau jumlah halaman, kedalaman, atau opsi abaikan navigasi
diubah.

### 5.2 Modul jaringan paper

Dataset:

- 113 paper dengan DOI unik.
- 93 paper hanya Scopus, 12 paper ada di Scopus dan WoS, 8 paper hanya WoS.
- 112 paper ditemukan di OpenAlex.
- 104 paper punya daftar referensi, 9 paper tidak.
- 3.513 referensi mentah, 3.355 referensi unik, 3.331 punya judul atau DOI.
- Rata-rata 31,1 referensi per paper, median 25, terbanyak 140.

Jaringan sitasi:

- 3.466 simpul, 3.513 busur, density 0,000293.
- 113 paper seed dan 3.353 referensi.
- Hanya 2 busur yang menghubungkan sesama paper seed.

Jaringan ko-sitasi (bobot minimal 2):

- 104 simpul, 781 busur, density 0,1458, rata-rata derajat 15,02.
- Rujukan yang paling sering dikutip bersama antara lain preservation technology,
  ABC classification, carbon-constrained EOQ, Industry 4.0, dan bullwhip effect.

Jaringan penulis:

- 407 penulis, 816 busur, density 0,009876.
- 13 penulis menulis lebih dari satu paper seed.
- Lina Gozali menulis 3 paper, terbanyak di sampel ini.

Jaringan kata kunci:

- 720 kata kunci, 3.805 busur, density 0,0147.
- 104 kata kunci muncul di minimal dua paper.
- inventory management muncul di 40 paper, safety stock 13, demand forecasting
  11, sensitivity analysis 7, production planning 7.

### 5.3 Pengujian aplikasi

- Seluruh modul Python berhasil dikompilasi.
- Aplikasi berjalan headless dan merespons HTTP 200.
- Halaman beranda, crawler, dan jaringan paper bisa dibuka lewat menu.
- Empat mode jaringan paper tampil tanpa error.
- Build Docker belum diuji lokal karena Docker tidak terpasang di komputer
  pengembang.

## 6. Pembahasan

Pada crawler, opsi abaikan navigasi cukup berpengaruh. Tanpa opsi itu, header
dan footer yang sama di semua halaman membuat banyak halaman saling terhubung
ke menu yang sama. PageRank jadi tersebar ke halaman menu, bukan ke isi. Opsi
ini mengurangi efek tersebut, walau tidak menghilangkan semua tautan template.

Pada jaringan paper, PageRank sitasi lebih tepat dipakai untuk memeringkat
referensi. Hanya ada 2 busur sesama seed, jadi paper seed hampir tidak saling
menaikkan skor. Sebaliknya, ko-sitasi dan kata kunci lebih membantu melihat
klaster tema.

Ko-sitasi bersifat retrospektif karena bergantung pada paper yang sudah terbit
dan mengutip pasangan referensi yang sama. Bibliographic coupling bersifat
prospektif: dua paper dihubungkan kalau punya referensi yang sama, sehingga
paper baru bisa langsung terlihat dekat dengan paper lain. Jaringan itu belum
dibuat dan menjadi pengembangan berikutnya.

Dengan dua modul dalam satu aplikasi, alur kerja jadi lebih singkat. Analisis
tautan website dan analisis bibliografi paper bisa didemokan dari satu
deployment.

## 7. Aplikasi dan Deployment

Aplikasi Streamlit memiliki tiga halaman: Beranda, Crawler + PageRank, dan
Jaringan Paper. Menu halaman muncul di sidebar.

Untuk deployment, repo menyediakan `Dockerfile` dan `docker-compose.yml`. Port
host yang dipakai 9006, port container 8501. Container bernama `webmining-9006`.

Perintah di server:

```bash
git clone https://github.com/dummymhs/aplikasi-crawler-pagerank.git
cd aplikasi-crawler-pagerank
docker compose up -d --build
```

Akses: `http://IP_SERVER:9006`

Cek status dan log:

```bash
docker compose ps
docker compose logs -f
```

Hentikan layanan:

```bash
docker compose down
```

Pembagian port untuk server laboratorium dicatat di
`DAFTAR_PROJECT_SERVER_LAB.md`.

## 8. Struktur Repositori

```text
aplikasi-crawler-pagerank/
├─ app/
│  ├─ crawler.py            # crawler BFS dan ekstraksi tautan
│  ├─ graph_analysis.py     # graph, PageRank, statistik
│  ├─ graph_interaktif.py   # graph pyvis untuk modul crawler
│  ├─ paper_fetch.py        # pengambilan metadata paper
│  ├─ relation_build.py     # pembersihan dan relasi paper
│  ├─ network_build.py      # jaringan paper dan PageRank
│  ├─ network_viz.py        # graph pyvis untuk modul paper
│  ├─ streamlit_app.py      # navigasi utama
│  └─ pages/
│     ├─ beranda.py
│     ├─ 1_Crawler_PageRank.py
│     └─ 2_Jaringan_Paper.py
├─ data/
│  ├─ raw/                  # respons mentah OpenAlex dan cache referensi
│  └─ processed/            # tabel bersih, relasi, dan graf paper
├─ output/                  # contoh hasil crawl
├─ run_crawl.py             # crawler versi terminal
├─ run_pipeline.py          # pipeline jaringan paper
├─ run.bat                  # launcher Windows
├─ requirements.txt
├─ Dockerfile
├─ docker-compose.yml
├─ DAFTAR_PROJECT_SERVER_LAB.md
└─ README.md
```

Data paper di `data/processed/` terdiri atas `paper_master.csv`,
`relasi_referensi.csv`, `relasi_penulis.csv`, `relasi_kata_kunci.csv`,
`tanpa_referensi.csv`, dan folder `sitasi/`, `kositasi/`, `penulis/`,
`kata_kunci/`. Tiap folder jaringan berisi `nodes.csv`, `edges.csv`, dan
`graph.graphml`.

## 9. Keterbatasan

- Crawler tidak menjalankan JavaScript, jadi halaman dinamis bisa terbaca
  kosong.
- Crawl besar bergantung pada kecepatan server target. Jeda request perlu
  diatur supaya tidak membebani server.
- Data paper masih gabungan Scopus dan Web of Science. Kalau hanya Scopus,
  jumlah paper ber-DOI menjadi 105; kalau hanya WoS, 20.
- 9 paper tidak punya daftar referensi.
- Satu paper tidak ditemukan di OpenAlex.
- Hanya 12 dari 115 paper yang PDF-nya berhasil diunduh.
- Bibliographic coupling belum ada.
- Build Docker belum diuji lokal.

## 10. Kesimpulan

Aplikasi Web Mining sudah menggabungkan crawler PageRank dan jaringan paper
dalam satu menu. Modul crawler bisa mengambil halaman, membentuk graph tautan,
dan menghitung PageRank. Modul paper membangun empat jaringan dari 113 paper
dan 3.355 referensi unik. Aplikasi sudah disiapkan untuk server kampus pada
port 9006.

Pengembangan berikutnya: menambahkan bibliographic coupling dan menyaring paper
seed ke satu basis data.

## 11. Referensi

- Brin, S., & Page, L. (1998). The anatomy of a large-scale hypertextual Web
  search engine. Computer Networks and ISDN Systems, 30(1-7), 107-117.
- Kessler, M. M. (1963). Bibliographic coupling between scientific papers.
  American Documentation, 14(1), 10-25.
- Priem, J., Piwowar, H., & Orr, R. (2022). OpenAlex: A fully-open index of
  scholarly works, authors, venues, institutions, and concepts.
  arXiv:2205.01833.
- Small, H. (1973). Co-citation in the scientific literature: A new measure of
  the relationship between two documents. Journal of the American Society for
  Information Science, 24(4), 265-269.
