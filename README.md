# EduDesk AI — Customer Service Copilot untuk SekolahMart

**Sistem Asisten Cerdas (*Enterprise AI Copilot*) untuk Otomasi Klasifikasi, Perutean, dan Penanganan Keluhan Pelanggan Ritel Daring Perlengkapan Sekolah Berbasis Agentic AI & Hybrid Retrieval-Augmented Generation (RAG)**

Proyek Terpadu Mata Kuliah **Kecerdasan Buatan (10S3001)**, Program Studi Sarjana Sistem Informasi, Institut Teknologi Del — Semester Gasal 2026/2027.

---

## Anggota Tim (Kelompok 17)

| Nama | NIM | Peran |
|---|---|---|
| **Adithya Philip Jona Putra Silaban** | 12S24029 | Knowledge Base, Hybrid Search, & Evaluasi Benchmark |
| **Immanuel Alexander Tambunan** | 12S24034 | Inisialisasi Repo, Pemodelan CSP, & Pengujian Solver |
| **Mutiara Y.H. Sianturi** | 12S24045 | Baseline Search, Word-Aware Chunking, & Eksperimen Parameter |

---

## Latar Belakang & Masalah yang Diselesaikan

**SekolahMart** (`sekolahmart.co.id`) adalah platform ritel daring yang menjual perlengkapan sekolah lengkap (seragam SD–SMA, sepatu, tas, alat tulis, buku Kurikulum Merdeka, serta alat musik & seni) baik untuk pembelian satuan maupun grosir sekolah/institusi.

Dalam operasional layanan pelanggannya, tim *customer service* menghadapi tiga kendala utama — terutama saat puncak musim masuk sekolah (*back-to-school*) dan persiapan semester:

1. **Antrean & Eskalasi Tidak Efisien**: Penanganan tiket manual membutuhkan waktu tunggu panjang dan jalur eskalasi antar-level (`Level_1` $\rightarrow$ `Level_2` $\rightarrow$ `Level_3`) yang belum teroptimasi dari sisi estimasi waktu penyelesaian.
2. **Kesalahan Perutean Tiket (*Misrouting*)**: Keluhan dengan karakteristik berbeda (misalnya cacat produk, tukar ukuran seragam, lacak paket, atau skor keyakinan intent yang rendah) sering salah masuk ke kanal yang keliru atau melampaui kapasitas agen eksekutor.
3. **Pencarian SOP Lambat & Tidak Tahan Variasi Bahasa**: Dokumen SOP tersebar di belasan aturan bisnis yang berbeda. Pencarian kata kunci biasa gagal saat pelanggan menggunakan bahasa percakapan/sinonim (*"baju kekecilan"*, *"beli 500 buah buat dijual lagi"*), singkatan chat/typo (*"brg sy rusak pas smpai"*), atau mengirim pertanyaan di luar topik toko (*Out-of-Domain*).

**EduDesk AI** dikembangkan bertahap dari fondasi algoritma pencarian & CSP (Milestone 1–2), mesin temu balik hibrida & chunking (Milestone 3), orkestrasi agen ReAct dengan FastMCP + RAG (Milestone 4), hingga dashboard web interaktif berbasis Gradio (Milestone 5).

---

## Status Pengembangan Proyek

- [x] **Milestone 1 (T01)** — *Business Problem Framing*, Spesifikasi PEAS, & *Baseline Search* (UCS)
- [x] **Milestone 2 (T02)** — *Constraint Satisfaction Problem (CSP) Solver* untuk Perutean Pesan Otomatis
- [x] **Milestone 3 (T03)** — Korpus Pengetahuan Enterprise, *Word-Aware Contextual Chunking*, & *Hybrid Semantic Search* (ChromaDB + BM25)
- [x] **Milestone 4 (T04)** — Orkestrasi Agen ReAct (Gemini) + *Tool Calling* via **FastMCP** (SQLite) + **RAG** ber-sitasi
- [x] **Milestone 5 (T05)** — Dashboard web interaktif **Gradio** (`app.py`): *streaming* token, jejak ReAct *live*, sitasi SOP interaktif, status alat MCP *live*, sesi multi-turn dengan riwayat, *edit* pesan terakhir, persetujuan manusia (*human-in-the-loop*), Mode Pelanggan/Demo, & visual routing CSP/UCS

---

## Arsitektur Sistem & Alur Kerja

```mermaid
flowchart TD
    A["Pesan Pelanggan Masuk"] --> B["Milestone 1: Optimasi Jalur Penanganan (search.py - UCS)"]
    A --> C["Milestone 2: Perutean Kanal Otomatis (solver.py - CSP MRV & Backtracking)"]
    A --> D["Milestone 5: Routing & Sinyal Dashboard (routing.py)"]

    D --> E["Milestone 3: Pra-pemrosesan Kueri (query_processing.py)"]
    E -->|"Normalisasi Slang, Typo, & Sinonim"| F["Hybrid Search Engine (search_engine.py)"]
    F -->|"Dense Cosine (0.70) + BM25 (0.30) + Filter Kategori"| G[("ChromaDB Persisten (data/chroma_db)")]

    G --> H{"Skor >= Threshold (0.35)?"}
    H -->|Ya| I["Top-K SOP Ber-sitasi (rag_tool.py)"]
    H -->|Tidak| J["Tolak sebagai Out-of-Domain (OOD)"]

    I --> K["Milestone 4: Agen ReAct Gemini (agent_core.py)"]
    C --> K
    K <-->|"FastMCP Tools + HITL"| L[("SQLite Simulasi (data/sekolahmart.db)")]
    K --> M["Gradio UI (app.py): Streaming, Jejak ReAct, Kartu Pesanan, & Panel Transparansi"]
```

### Pemetaan Masalah ke Solusi & Modul

| Masalah Operasional | Pendekatan Kecerdasan Buatan | Modul Kode |
|---|---|---|
| Estimasi rute eskalasi paling hemat waktu | Uniform Cost Search (UCS) menggunakan `heapq` min-heap | `search.py` |
| Penugasan kanal L1/L2/L3 dengan aturan bisnis & batas kapasitas | CSP Solver (Node Consistency, Forward-Checking, Backtracking, heuristik MRV) | `solver.py` |
| Pemotongan dokumen SOP tanpa memutus kata + konteks dokumen | Word-Aware Contextual Chunking (500 karakter, overlap 50, header judul & kategori) | `chunking.py`, `knowledge_base.py` |
| Kueri typo, singkatan chat, sinonim, & penolakan OOD | Query Normalization + Hybrid Search (Dense MiniLM-L12 + BM25 + filter metadata) | `query_processing.py`, `search_engine.py` |
| Penalaran multi-langkah, akses data pesanan/stok, & pengajuan retur aman | ReAct Agent + FastMCP + RAG + Human-in-the-Loop | `agent_core.py`, `mcp_server.py`, `rag_tool.py` |
| Antarmuka pengguna, observabilitas demo, & simulasi routing per pesan | Dashboard Gradio + Helper Routing UI | `app.py`, `routing.py` |

---

## Struktur Repositori

```text
{{NAMA_REPO}}/
├── data/
│   ├── corpus/                         # 14 dokumen teks SOP & kebijakan bisnis SekolahMart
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
│   ├── chroma_db/                      # Database vektor ChromaDB (tidak di-commit; dibangun otomatis bila belum ada)
│   └── sekolahmart.db                  # Database SQLite simulasi (tidak di-commit; dibuat otomatis oleh init_db.py)
├── assets/
│   ├── avatar_agen.svg                 # Milestone 5: Avatar EduDesk AI di ruang chat (logo maskot)
│   └── avatar_pelanggan.svg            # Milestone 5: Avatar pelanggan di ruang chat
├── docs/
│   ├── Grup17_Tugas01.pdf              # Dokumentasi Milestone 1
│   └── draft-laporan-milestone5.md     # Draf laporan Milestone 5 (bahan laporan tugas)
├── src/
│   └── edudesk_ai_sekolahmart/
│       ├── __init__.py                 # Entrypoint paket EduDesk AI
│       ├── search.py                   # Milestone 1: Uniform Cost Search (UCS)
│       ├── solver.py                   # Milestone 2: CSP Message Routing Solver
│       ├── chunking.py                 # Milestone 3: Pemotong teks kata utuh (word-aware)
│       ├── query_processing.py         # Milestone 3: Normalisasi slang, typo, & ekspansi sinonim
│       ├── knowledge_base.py           # Milestone 3: Ingestion, contextual chunking, & ChromaDB
│       ├── search_engine.py            # Milestone 3: Hybrid Search (Cosine + BM25) & OOD filter
│       ├── eksperimen_chunk.py         # Milestone 3: Eksperimen justifikasi ukuran chunk (300/500/800)
│       ├── benchmark.py                # Milestone 3: Benchmark 5 kueri standar (relevan, sinonim, ambigu, OOD)
│       ├── benchmark_lanjutan.py       # Milestone 3: Benchmark 14 kueri (typo, pendek, OOD dekat) & kalibrasi threshold
│       ├── laporan_db.py               # Milestone 3: Rekap statistik korpus, chunk, & metadata DB
│       ├── init_db.py                  # Milestone 4: Data simulasi SQLite (25 pesanan, 42 SKU, tanggal relatif)
│       ├── mcp_server.py               # Milestone 4: Server FastMCP (cek_status_pesanan, cek_stok, buat_pengajuan_retur)
│       ├── rag_tool.py                 # Milestone 4: Tool cari_sop (Hybrid Search + threshold 0.35 + sitasi)
│       ├── agent_core.py               # Milestone 4: Agen ReAct EduDeskAgent (Gemini + FastMCP Client)
│       └── routing.py                  # Milestone 5: Routing tiket di dashboard (CSP Milestone 2 + UCS Milestone 1)
├── tests/
│   ├── conftest.py                     # Fixture: index ChromaDB dibangun di folder sementara (lulus di clone bersih)
│   ├── test_solver.py                  # 5 unit test CSP Solver
│   ├── test_chunking.py                # 7 unit test algoritma word-aware chunking
│   ├── test_knowledge_base.py          # 11 unit test korpus, ChromaDB, hybrid search, typo, & OOD
│   ├── test_milestone4.py              # 23 unit test MCP, aturan retur, data simulasi, RAG, loop ReAct, & retry API
│   └── test_milestone5.py              # 30 unit test streaming, human-in-the-loop, Stop, routing CSP/UCS, & dashboard Gradio end-to-end
├── app.py                              # Milestone 5: Dashboard web Gradio EduDesk AI
├── .env.example                        # Contoh konfigurasi GEMINI_API_KEY & GEMINI_MODEL
├── .gitignore
├── LICENSE
├── README.md
├── pyproject.toml
└── uv.lock
```

---

## Panduan Instalasi

Proyek ini menggunakan **Python $\ge$ 3.11** dan manajer paket modern **uv**.

```bash
git clone https://github.com/ImmanuelTambunan/{{NAMA_REPO}}.git
cd {{NAMA_REPO}}
uv sync
```

Untuk Milestone 4 & 5 (agen LLM), salin `.env.example` menjadi `.env` lalu isi `GEMINI_API_KEY` (serta opsional `GEMINI_MODEL`).

Database vektor (`data/chroma_db/`) dan database SQLite simulasi (`data/sekolahmart.db`) tidak perlu disiapkan manual: keduanya dibangun otomatis saat aplikasi atau modul terkait dijalankan.

---

## Cara Menjalankan & Contoh Input/Output

### 1. Membangun Basis Pengetahuan Vektor (`knowledge_base.py`)

```bash
uv run src/edudesk_ai_sekolahmart/knowledge_base.py
```

**Output:**

```text
[OK] Vector store berhasil dibangun: 75 chunk dari 14 dokumen.
     Disimpan di: ...\data\chroma_db
```

### 2. Pencarian Semantik & Hybrid Search (`search_engine.py`)

```bash
uv run src/edudesk_ai_sekolahmart/search_engine.py "baju seragam yang kemarin sampai kekecilan, bisa ditukar ukurannya?"
```

Kueri sinonim, typo/singkatan chat (`"brg sy rusak pas smpai, bs dikembalikan ga?"`), maupun pertanyaan luar domain (*Out-of-Domain* di bawah ambang 0.35) diproses melalui normalisasi kueri dan hybrid search (Dense Cosine 0.70 + BM25 0.30).

### 3. Eksperimen, Benchmark, & Statistik Database

- Benchmark 5 Kueri Utama: `uv run src/edudesk_ai_sekolahmart/benchmark.py`
- Benchmark Lanjutan 14 Kueri & Kalibrasi Threshold: `uv run src/edudesk_ai_sekolahmart/benchmark_lanjutan.py`
- Eksperimen Justifikasi Ukuran Chunk (300 / 500 / 800 karakter): `uv run src/edudesk_ai_sekolahmart/eksperimen_chunk.py`
- Rekap Statistik Korpus & Metadata ChromaDB: `uv run src/edudesk_ai_sekolahmart/laporan_db.py`

### 4. Modul Milestone 1 & Milestone 2

- Baseline Uniform Cost Search (`search.py`): `uv run src/edudesk_ai_sekolahmart/search.py`
- CSP Message Routing Solver (`solver.py`): `uv run src/edudesk_ai_sekolahmart/solver.py`

---

## Milestone 4 — Agen ReAct, FastMCP, & Antarmuka CLI

```bash
# (opsional) reset data simulasi SQLite: 25 pesanan, 42 SKU, tanggal relatif terhadap hari ini
uv run python -m edudesk_ai_sekolahmart.init_db

# Agen via terminal (menampilkan jejak [Thought] -> [Action (MCP/RAG)] -> [Observation] -> [Final Answer])
uv run python -m edudesk_ai_sekolahmart.agent_core
```

> **Tentang data simulasi.** Data pesanan dan stok bersifat sintetis untuk keperluan pengujian dan simulasi operasional karena tidak terhubung ke sistem produksi nyata. Data mencakup seluruh skenario utama SOP (lima status pesanan, retur dalam/lewat batas 14 hari, stok habis, grosir, dan seluruh kategori produk) dengan keselarasan nama produk antara tabel `pesanan` dan `stok_produk`.

**Skenario kunci:** `SM-1001` (Dalam Pengiriman, retur ditolak), `SM-1002` (Selesai 3 hari lalu, tukar ukuran L→XL valid), `SM-1003` (Selesai 25 hari lalu, retur ditolak karena melewati batas 14 hari).

---

## Milestone 5 — Dashboard Web Interaktif (Gradio)

Detail perancangan antarmuka, alur interaksi, dan evaluasi pengguna juga didokumentasikan pada `docs/draft-laporan-milestone5.md`.

### Peluncuran Lokal

```bash
# 1. Pasang dependensi (sekali saja)
uv sync

# 2. Isi API key Gemini
copy .env.example .env        # Windows (Linux/macOS: cp .env.example .env)
# lalu edit .env -> GEMINI_API_KEY=<api key Anda>

# 3. Jalankan dashboard
uv run python app.py
# atau tanpa uv: .venv\Scripts\python app.py
```

Buka `http://127.0.0.1:7860` (jika port terpakai, Gradio otomatis memilih port berikutnya yang tersedia). Saat startup, `siapkan_sistem()` menyiapkan database simulasi, memuat indeks ChromaDB & BM25, melakukan *warm-up* embedding, serta memverifikasi koneksi/daftar tool server FastMCP.

### Tata Letak & Fitur Utama

| Komponen / Fitur | Ringkasan Fungsi |
|---|---|
| **Sidebar** | Tab **Obrolan** (Percakapan Baru, rename room, riwayat percakapan multi-turn), tab **SOP** (14 dokumen knowledge base), tab **Alat** (4 alat `cari_sop`, `cek_status_pesanan`, `cek_stok`, `buat_pengajuan_retur`), serta kotak **Infrastruktur Agen**. |
| **Mode Pelanggan & Mode Demo** | Mode Pelanggan menampilkan antarmuka chat yang ringkas; Mode Demo membuka jalur routing CSP/UCS, jejak penalaran ReAct, dan panel transparansi (dokumen rujukan, status alat MCP/RAG, serta JSON mentah `agent.last_trace`). |
| **Streaming, Edit, & Ringkasan** | Jawaban *streaming* token, penyuntingan & pengiriman ulang pesan terakhir pengguna, tombol **Hentikan**, umpan balik 👍/👎 (`data/umpan_balik.jsonl`), dan ringkasan percakapan siap salin. |
| **Mode Gelap & Terang** | Tombol bulan/matahari di kanan atas mengganti tema; pilihan disimpan di browser sehingga tetap berlaku saat aplikasi dibuka lagi. |
| **Kartu Pesanan, Sitasi, & HITL** | Nota status pesanan langsung dari SQLite, chip sitasi `[Sumber: file, chunk #n]` + kartu rujukan SOP interaktif, serta **Slip Persetujuan** (*Human-in-the-Loop*) sebelum aksi pengubah data (`buat_pengajuan_retur`) dieksekusi. |

> **Kuota Gemini:** paket gratis dibatasi sekitar 20 permintaan per hari per model, dan satu giliran agen dapat memakai beberapa permintaan API (tergantung jumlah langkah *tool calling* / *retry*). Jika kuota habis, tunggu reset harian atau ganti API key di `.env`.

> **Model cadangan otomatis (agar respons tetap cepat):** bila `GEMINI_MODEL` sedang padat di server Gemini (galat 503/504/429) atau belum merespons dalam 8 detik, agen langsung beralih ke `GEMINI_FALLBACK_MODEL` (default `gemini-3.1-flash-lite`) dan memakainya selama 5 menit sebelum mencoba model utama lagi. Peralihan tampil sebagai langkah **Ganti Model** di jejak ReAct. Atur batas tunggu lewat `GEMINI_FIRST_RESPONSE_TIMEOUT` (detik, `0` = mati) atau kosongkan `GEMINI_FALLBACK_MODEL` untuk mematikan fitur ini.

---

## Pengujian Otomatis (pytest)

```bash
uv run pytest
```

Seluruh pengujian unit dan integrasi dashboard (**76 test**) berjalan terisolasi menggunakan direktori sementara untuk ChromaDB dan database SQLite sementara sehingga dapat dijalankan pada *clone* bersih. Pada pemanggilan pertama tanpa cache lokal, model embedding (`paraphrase-multilingual-MiniLM-L12-v2`) diunduh dari Hugging Face (atau gunakan `HF_HUB_OFFLINE=1` bila sudah tersedia di cache lokal).