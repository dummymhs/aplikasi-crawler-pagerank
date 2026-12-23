# Laporan Proyek Aplikasi Web Mining

Mata kuliah: Pencarian dan Penambangan Web
NIM: 230411100060

## 1. Ringkasan

Aplikasi ini menggabungkan tiga modul Web Mining dalam satu antarmuka
Streamlit. Modul pertama adalah crawler website dengan analisis tautan
menggunakan PageRank. Modul kedua adalah analisis jaringan paper untuk
systematic literature review. Modul ketiga adalah peringkasan dokumen
ekstraktif dengan TextRank.

Ketiga modul bisa dibuka lewat menu di sidebar. Modul crawler mengambil halaman
dari satu website, membentuk graph tautan antarhalaman, lalu menghitung skor
PageRank. Modul jaringan paper memakai 112 paper tentang sistem informasi gudang
label dan membangun jaringan sitasi, ko-sitasi, kopling bibliografis, penulis,
serta kata kunci. Modul TextRank memecah dokumen menjadi kalimat, membangun graph
kemiripan, lalu memilih kalimat paling penting sebagai ringkasan.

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
3. Membangun lima jaringan paper dari metadata dan daftar referensi.
4. Menyediakan visualisasi interaktif serta unduhan CSV dan GraphML.
5. Menyiapkan deployment Docker untuk server laboratorium.
6. Meringkas dokumen dengan TextRank dari URL, DOI paper, PDF unggahan, atau
   teks manual.

## 3. Batasan

- Crawler bekerja pada HTML yang dikirim server. Halaman yang isinya baru muncul
  lewat JavaScript tidak ikut terbaca.
- Secara default crawler hanya mengikuti tautan dalam domain yang sama. Opsi
  lintas domain tersedia di `run_crawl.py`.
- Antarmuka web membatasi crawl sampai 300 halaman. Untuk jumlah besar dipakai
  `run_crawl.py`.
- Data paper yang dipakai terbit 2021 sampai 2026. Ada 115 baris unik, 113 di
  antaranya punya DOI. Satu rekaman kembar dari WoS digabung karena ID OpenAlex
  dan judulnya sama, sehingga tersisa 112 paper.
- Analisis paper memakai metadata dan daftar referensi, bukan isi penuh PDF.
- Hanya 2 busur sitasi yang menghubungkan sesama paper seed, karena sampelnya
  kecil dan terbit dalam rentang waktu yang pendek.
- TextRank memakai judul dan abstrak saat inputnya DOI paper, serta maksimal 25
  halaman pertama saat inputnya PDF. PDF berbasis gambar tidak bisa diekstrak
  langsung.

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

Tahap kedua menormalisasi DOI, judul, tahun, penulis, dan kata kunci. Rekaman
yang menunjuk karya yang sama digabung lebih dulu, yaitu kalau ID OpenAlex atau
judul bersihnya identik. Setelah itu referensi dicocokkan ke paper seed lain
atau ke referensi lain lewat DOI atau ID OpenAlex. Hasilnya berupa tabel paper,
tabel relasi referensi, relasi penulis, relasi kata kunci, daftar paper tanpa
referensi, dan catatan rekaman kembar.

Tahap ketiga membangun jaringan sitasi, ko-sitasi, dan kopling bibliografis.
Sitasi memakai graf berarah dari paper pengutip ke paper yang dikutip.
Ko-sitasi menghubungkan dua referensi yang dikutip bersama oleh paper seed;
bobot busur adalah jumlah paper yang mengutip pasangan itu. Kopling
bibliografis menghubungkan dua paper seed yang berbagi referensi; bobot busur
adalah jumlah referensi yang sama. Ko-sitasi melihat ke belakang karena
bergantung pada paper yang mengutip, sedangkan kopling bisa dibentuk begitu
paper terbit.

Tahap keempat membangun jaringan penulis dan kata kunci. Dua penulis terhubung
kalau pernah menulis bersama. Dua kata kunci terhubung kalau muncul di paper
yang sama. Bobot busur menunjukkan jumlah paper yang mendukung hubungan
tersebut.

### 4.3 TextRank

Ringkasan ekstraktif dibangun dengan memperlakukan tiap kalimat sebagai simpul.
Tiap kalimat diubah jadi vektor TF-IDF, lalu kemiripan antarkalimat dihitung
dengan cosine similarity. Sisi graph hanya dibentuk kalau similarity minimal
0,2; pasangan di bawah batas itu dibuang. PageRank berbobot dijalankan pada
graph tersebut, dan beberapa kalimat dengan skor tertinggi disusun ulang sesuai
urutan asli dokumen.

Dokumen bisa berasal dari crawl URL, DOI paper yang diambil lewat OpenAlex atau
Crossref, file PDF yang diunggah, atau teks manual. Untuk DOI, teks yang
diperingkat adalah judul dan abstrak.

### 4.4 Perangkat

Python 3.12, requests, BeautifulSoup, pandas, NetworkX, pyvis, scikit-learn,
pypdf, Streamlit, dan Docker.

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

- 112 paper dengan DOI unik setelah satu rekaman kembar WoS digabung.
- 93 paper hanya Scopus, 12 paper ada di Scopus dan WoS, 7 paper hanya WoS.
- 111 paper ditemukan di OpenAlex, 1 tidak.
- 103 paper punya daftar referensi, 9 paper tidak.
- 3.479 referensi mentah, 3.355 referensi unik, 3.331 punya judul atau DOI.
- Rata-rata 31,1 referensi per paper, median 24,5, terbanyak 140.

Jaringan sitasi:

- 3.465 simpul, 3.479 busur, density 0,000290.
- 112 paper seed dan 3.353 referensi.
- Hanya 2 busur yang menghubungkan sesama paper seed.

Jaringan ko-sitasi (bobot minimal 2):

- 70 simpul, 220 busur, density 0,0911, rata-rata derajat 6,29.
- Rujukan yang paling sering dikutip bersama antara lain preservation technology,
  ABC classification, carbon-constrained EOQ, Industry 4.0, dan bullwhip effect.
- Angka ini lebih kecil dari hasil sebelum penggabungan duplikat, karena satu
  rekaman kembar sebelumnya menambah bobot pada semua pasangan dari daftar
  referensi yang sama.

Jaringan kopling bibliografis (bobot minimal 1):

- 61 simpul, 76 busur, density 0,0415, rata-rata derajat 2,49.
- 61 dari 103 paper yang punya referensi ikut terhubung; 19 pasangan berbagi
  minimal dua referensi.
- Pasangan terkuat berbagi 11 referensi, misalnya dua paper tentang kebijakan
  persediaan multi-kriteria dan dua paper tentang pull policy pada sistem
  manufaktur hibrida.

Jaringan penulis:

- 407 penulis, 816 busur, density 0,009876.
- 10 penulis menulis lebih dari satu paper seed.
- Lina Gozali menulis 3 paper, terbanyak di sampel ini.

Jaringan kata kunci:

- 720 kata kunci, 3.805 busur, density 0,0147.
- 95 kata kunci muncul di minimal dua paper.
- inventory management muncul di 39 paper, safety stock 13, demand forecasting
  11, sensitivity analysis 7, production planning 7.

### 5.3 Pengujian aplikasi

- Seluruh modul Python berhasil dikompilasi.
- Aplikasi berjalan headless dan merespons HTTP 200.
- Halaman beranda, crawler, jaringan paper, dan TextRank bisa dibuka lewat menu.
- Lima mode jaringan paper tampil tanpa error, termasuk kopling bibliografis.
- TextRank diuji pada empat sumber input (URL, DOI, PDF, teks manual) dan filter
  threshold 0,2.
- Build Docker belum diuji lokal karena Docker tidak terpasang di komputer
  pengembang.

## 6. Pembahasan

Pada crawler, opsi abaikan navigasi cukup berpengaruh. Tanpa opsi itu, header
dan footer yang sama di semua halaman membuat banyak halaman saling terhubung
ke menu yang sama. PageRank jadi tersebar ke halaman menu, bukan ke isi. Opsi
ini mengurangi efek tersebut, walau tidak menghilangkan semua tautan template.

Pada jaringan paper, PageRank sitasi lebih tepat dipakai untuk memeringkat
referensi. Hanya ada 2 busur sesama seed, jadi paper seed hampir tidak saling
menaikkan skor. Sebaliknya, ko-sitasi, kopling, dan kata kunci lebih membantu
melihat klaster tema.

Ko-sitasi bersifat retrospektif karena bergantung pada paper yang sudah terbit
dan mengutip pasangan referensi yang sama. Kopling bibliografis bersifat
prospektif: dua paper dihubungkan kalau punya referensi yang sama, sehingga
paper baru bisa langsung terlihat dekat dengan paper lain. Di aplikasi ini
kopling terbentuk dari 103 paper yang punya referensi dan menghasilkan 61
simpul serta 76 busur, jauh lebih padat daripada 2 busur sitasi sesama seed.
Untuk sampel yang kecil dan baru, kopling lebih informatif karena tidak
menunggu paper seed saling mengutip. Ko-sitasi tetap berguna untuk melihat
rujukan yang menjadi dasar bersama.

Satu rekaman kembar dari WoS sempat membuat bobot ko-sitasi dobel, karena
daftar referensinya identik dengan rekaman pasangannya. Setelah digabung,
jaringan ko-sitasi turun menjadi 70 simpul dan 220 busur. Ini menunjukkan
pembersihan duplikat bukan cuma merapikan tabel, tapi juga mengubah hasil
analisis.

Dengan tiga modul dalam satu aplikasi, alur kerja jadi lebih singkat. Analisis
tautan website, analisis bibliografi paper, dan peringkasan dokumen bisa
didemokan dari satu deployment.

## 7. Aplikasi dan Deployment

Aplikasi Streamlit memiliki empat halaman: Beranda, Crawler + PageRank,
Jaringan Paper, dan TextRank. Menu halaman muncul di sidebar.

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
│  ├─ textrank.py           # kemiripan kalimat, graph, dan ringkasan
│  ├─ streamlit_app.py      # navigasi utama
│  └─ pages/
│     ├─ beranda.py
│     ├─ 1_Crawler_PageRank.py
│     ├─ 2_Jaringan_Paper.py
│     └─ 3_TextRank.py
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
`tanpa_referensi.csv`, `duplikat_digabung.csv`, dan folder `sitasi/`,
`kositasi/`, `kopling/`, `penulis/`, `kata_kunci/`. Tiap folder jaringan
berisi `nodes.csv`, `edges.csv`, dan `graph.graphml`.

## 9. Keterbatasan

- Crawler tidak menjalankan JavaScript, jadi halaman dinamis bisa terbaca
  kosong.
- Crawl besar bergantung pada kecepatan server target. Jeda request perlu
  diatur supaya tidak membebani server.
- Data paper masih gabungan Scopus dan Web of Science. Kalau hanya Scopus,
  jumlah paper ber-DOI menjadi 105; kalau hanya WoS, 19.
- 9 paper tidak punya daftar referensi, jadi tidak bisa masuk jaringan kopling
  dan tidak menambah busur ko-sitasi.
- Satu paper tidak ditemukan di OpenAlex.
- Hanya 12 dari 115 paper yang PDF-nya berhasil diunduh.
- Beberapa situs membatasi crawl otomatis lewat robot policy (HTTP 429). Pada
  modul TextRank, input bisa dialihkan ke DOI, PDF, atau teks manual.
- Build Docker belum diuji lokal.

## 10. Kesimpulan

Aplikasi Web Mining sudah menggabungkan crawler PageRank, jaringan paper, dan
TextRank dalam satu menu. Modul crawler bisa mengambil halaman, membentuk graph
tautan, dan menghitung PageRank. Modul paper membangun lima jaringan dari 112
paper dan 3.355 referensi unik. Modul TextRank meringkas dokumen dari URL, DOI,
PDF, atau teks manual dengan filter kemiripan kalimat. Aplikasi sudah disiapkan
untuk server kampus pada port 9006.

Pengembangan berikutnya: menyaring paper seed ke satu basis data dan memakai
isi PDF untuk melengkapi metadata yang tidak tersedia di OpenAlex.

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
