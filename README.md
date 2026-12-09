# ecommerce-cs-ai-agent

## Pengembangan Enterprise AI Copilot untuk Otomasi Customer Service Ritel Daring Perlengkapan Sekolah Berbasis Agentic AI dan Retrieval-Augmented Generation

Proyek mata kuliah Kecerdasan Buatan (10S3001), Program Studi Sarjana Sistem Informasi,
Institut Teknologi Del, Semester Gasal 2026/2027.

---

## Deskripsi Singkat
Sistem asisten cerdas (*AI Copilot*) yang dirancang untuk mengotomasi proses klasifikasi,
perutean, dan penanganan pesan keluhan pelanggan pada platform ritel daring perlengkapan
sekolah BeliCepat, dengan pendekatan *agentic AI* dan *retrieval-augmented generation* (RAG).
Seluruh data dalam repositori ini adalah data simulasi untuk keperluan akademik.

## Anggota Tim (Kelompok 17)
1. **Adithya Philip Jona Putra Silaban** - 12S24029
2. **Mutiara Y.H. Sianturi** - 12S24045
3. **Immanuel Alexander Tambunan** - 12S24034

## Status Proyek
- [x] **Milestone 1** - Problem Framing, Spesifikasi PEAS, dan Baseline Search (UCS)
- [x] **Milestone 2** - CSP Solver untuk Perutean Pesan Pelanggan Otomatis
- [x] **Milestone 3** - Basis Pengetahuan Korpus, Word-aware Chunking, dan Vector Semantic Search

---

## Fitur dan Arsitektur

1. **Uniform Cost Search** (`search.py`): mencari jalur penanganan pesan dengan estimasi
   biaya waktu minimum dari status awal hingga selesai.
2. **Constraint Satisfaction Problem** (`solver.py`): merutekan pesan pelanggan ke channel
   L1 (balasan otomatis RAG), L2 (eksekusi transaksi), atau L3 (keputusan kebijakan otomatis)
   menggunakan AC-3, backtracking search, dan heuristik MRV.
3. **Basis Pengetahuan dan Vector Semantic Search** (`chunking.py`, `knowledge_base.py`,
   `search_engine.py`):
   - **Korpus**: 14 dokumen SOP dan kebijakan layanan pelanggan di `data/corpus/`.
   - **Word-aware chunking** (`chunking.py`): dokumen dipotong per kata sehingga tidak ada kata
     yang terbelah. Ukuran potongan <<UKURAN_CHUNK>> karakter dengan overlap <<OVERLAP_CHUNK>>
     karakter, dipilih berdasarkan eksperimen pada `eksperimen_chunk.py`.
   - **Embedding**: model `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
     (vektor 384 dimensi, mendukung bahasa Indonesia).
   - **Penyimpanan persisten**: ChromaDB di `data/chroma_db/` dengan jarak cosine. Setiap
     potongan menyimpan metadata `nama_dokumen`, `kategori`, dan `chunk_index`, sehingga
     pencarian dapat disaring per kategori (hybrid search).
   - **Penolakan kueri di luar domain**: kueri dengan skor kemiripan di bawah ambang batas
     <<THRESHOLD>> ditolak. Dasar penentuan ambang batas ada pada `benchmark_lanjutan.py`
     dan laporan Milestone 3.

---

## Struktur Repositori

```text
ecommerce-cs-ai-agent/
├── data/
│   ├── corpus/                     # 14 dokumen teks SOP dan kebijakan
│   │   ├── faq_umum.txt
│   │   ├── kebijakan_garansi.txt
│   │   ├── kebijakan_grosir.txt
│   │   ├── kebijakan_keluhan.txt
│   │   ├── kebijakan_privasi.txt
│   │   ├── kebijakan_promo.txt
│   │   ├── panduan_lacak_pesanan.txt
│   │   ├── panduan_pembayaran.txt
│   │   ├── sla_layanan.txt
│   │   ├── sop_barang_kurang.txt
│   │   ├── sop_pengiriman.txt
│   │   ├── sop_refund.txt
│   │   ├── sop_retur_seni.txt
│   │   └── sop_tukar_ukuran.txt
│   └── chroma_db/                  # Database vektor persisten (dibuat otomatis)
├── docs/                           # Laporan teknis tiap milestone (PDF)
├── src/
│   └── ecommerce_cs_ai_agent/
│       ├── __init__.py
│       ├── search.py               # Milestone 1: UCS
│       ├── solver.py               # Milestone 2: solver CSP
│       ├── chunking.py             # Milestone 3: pemotong teks per kata
│       ├── knowledge_base.py       # Milestone 3: ingestion dan ChromaDB persisten
│       ├── search_engine.py        # Milestone 3: pencarian semantik dan filter OOD
│       ├── benchmark.py            # Milestone 3: benchmark 5 kueri
│       ├── benchmark_lanjutan.py   # Milestone 3: benchmark 14 kueri dan analisis threshold
│       ├── eksperimen_chunk.py     # Milestone 3: perbandingan ukuran chunk
│       └── laporan_db.py           # Milestone 3: rekap statistik database dan metadata
├── tests/
│   ├── test_chunking.py            # 7 tes
│   ├── test_knowledge_base.py      # 7 tes
│   └── test_solver.py              # 5 tes
├── .gitignore
├── LICENSE
├── README.md
├── pyproject.toml
└── uv.lock
```

---

## Instalasi

Proyek memakai manajer paket **uv** dan Python versi 3.11 atau lebih baru.

```bash
git clone https://github.com/ImmanuelTambunan/ecommerce-cs-ai-agent.git
cd ecommerce-cs-ai-agent
uv sync
```

Pada penjalanan pertama, model embedding diunduh dari internet (sekali saja).

---

## Menjalankan Modul

Semua perintah dijalankan dari folder utama repositori.

### 1. Membangun basis pengetahuan
Membaca 14 dokumen pada `data/corpus/`, memotongnya per kata, membuat embedding, dan
menyimpannya ke ChromaDB di `data/chroma_db/`. Jalankan ulang setelah korpus atau parameter
chunk berubah (hapus folder `data/chroma_db` terlebih dahulu).

```bash
uv run src/ecommerce_cs_ai_agent/knowledge_base.py
```

Keluaran:
```text
<<TEMPEL KELUARAN knowledge_base.py>>
```

### 2. Pencarian semantik
Kueri ditulis dalam tanda kutip. Kueri relevan menampilkan potongan dokumen beserta skor
kemiripan, kueri di luar domain ditolak.

```bash
# Kueri bahasa sehari-hari (sinonim). Diharapkan: sop_tukar_ukuran muncul di peringkat atas
uv run src/ecommerce_cs_ai_agent/search_engine.py "baju seragam yang kemarin sampai kekecilan, bisa ditukar ukurannya?"

# Kueri prosedural. Diharapkan: dokumen refund muncul di hasil
uv run src/ecommerce_cs_ai_agent/search_engine.py "bagaimana cara mengajukan refund dana?"

# Kueri ambigu, gabungan barang cacat dan keterlambatan
uv run src/ecommerce_cs_ai_agent/search_engine.py "Pesanan saya bermasalah, barang cacat dan pengiriman terlambat, bagaimana solusinya?"

# Kueri di luar domain. Diharapkan: ditolak (di bawah threshold)
uv run src/ecommerce_cs_ai_agent/search_engine.py "Bagaimana resep dan takaran membuat kue bolu pandan yang empuk?"
uv run src/ecommerce_cs_ai_agent/search_engine.py "Bagaimana cara merawat tanaman hias monstera agar daunnya lebat dan subur?"
```

### 3. Benchmark temu balik
`benchmark.py` menguji 5 kueri. `benchmark_lanjutan.py` menguji 14 kueri (sinonim, ambigu, typo,
pendek, dan out-of-domain dekat maupun jauh), lalu mencoba beberapa nilai ambang batas.

```bash
uv run src/ecommerce_cs_ai_agent/benchmark.py
uv run src/ecommerce_cs_ai_agent/benchmark_lanjutan.py
```

Tabel hasil `benchmark.py`:
```text
<<TEMPEL TABEL RINGKASAN benchmark.py>>
```

### 4. Eksperimen ukuran chunk dan rekap database
```bash
uv run src/ecommerce_cs_ai_agent/eksperimen_chunk.py
uv run src/ecommerce_cs_ai_agent/laporan_db.py
```

### 5. Baseline milestone sebelumnya
```bash
uv run src/ecommerce_cs_ai_agent/search.py
uv run src/ecommerce_cs_ai_agent/solver.py
```

Keluaran `search.py`:
```text
Jalur penanganan tiket optimal: Diterima -> Level_1 -> Selesai
Total estimasi waktu penanganan: 15 menit
```

---

## Pengujian Otomatis

```bash
uv run pytest
```

Ringkasan hasil:
```text
<<TEMPEL RINGKASAN uv run pytest>>
```

Cakupan pengujian (19 tes):
- **`test_chunking.py` (7 tes)**: tidak ada kata terpotong, panjang tidak melebihi batas, ada overlap,
  semua kata tercakup, teks kosong, parameter tidak valid ditolak, kata sangat panjang tidak
  menyebabkan loop tak berujung.
- **`test_knowledge_base.py` (7 tes)**: jumlah korpus minimal 10 dokumen, indeks ChromaDB persisten,
  dimensi embedding 384, temu balik kueri relevan dan sinonim, serta penolakan dua kueri
  out-of-domain.
- **`test_solver.py` (5 tes)**: solusi CSP normal, batasan kategori dan keyakinan, kasus gabungan
  Cacat_Produk dengan keyakinan rendah, dan kasus kapasitas tidak mencukupi.

---

## Catatan Perbaikan Milestone 3
Versi awal memotong teks setiap 500 karakter sehingga sebagian kata terbelah (misalnya "pesan"
menjadi "mesan"). Perbaikannya adalah `chunking.py`, yang memotong per kata dan mengulang beberapa
kata terakhir sebagai overlap. Database dibangun ulang dengan pemotong baru, dan semua angka pada
laporan diambil dari hasil run setelah perbaikan.

## Lisensi
MIT, lihat berkas `LICENSE`.