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

Dalam operasional layanan pelanggannya, tim *customer service* menghadapi tiga kendala utama — terutama saat puncak musim masuk sekolah (*back-to-school*):

1. **Antrean & Eskalasi Tidak Efisien**: Penanganan tiket manual membutuhkan waktu tunggu panjang dan jalur eskalasi antar-level (`Level_1` $\rightarrow$ `Level_2` $\rightarrow$ `Level_3`) yang belum teroptimasi dari sisi estimasi waktu penyelesaian.
2. **Kesalahan Perutean Tiket (*Misrouting*)**: Keluhan dengan karakteristik berbeda (misalnya cacat produk, tukar ukuran seragam, lacak paket, atau skor keyakinan intent yang rendah) sering salah masuk ke kanal yang keliru atau melampaui kapasitas agen eksekutor.
3. **Pencarian SOP Lambat & Tidak Tahan Variasi Bahasa**: Dokumen SOP tersebar di belasan aturan bisnis yang berbeda. Pencarian kata kunci biasa gagal saat pelanggan menggunakan bahasa percakapan/sinonim (*"baju kekecilan"*, *"beli 500 buah buat dijual lagi"*), singkatan chat/typo (*"brg sy rusak pas smpai"*), atau mengirim pertanyaan di luar topik toko (*Out-of-Domain*).

**EduDesk AI** dibangun secara bertahap (Milestone 1–3) untuk menyelesaikan ketiga masalah tersebut sebelum tahap integrasi penuh dengan LLM pada milestone berikutnya.

---

## Status Pengembangan Proyek

- [x] **Milestone 1 (T01)** — *Business Problem Framing*, Spesifikasi PEAS, & *Baseline Search* (UCS)
- [x] **Milestone 2 (T02)** — *Constraint Satisfaction Problem (CSP) Solver* untuk Perutean Pesan Otomatis
- [x] **Milestone 3 (T03)** — Korpus Pengetahuan Enterprise, *Word-Aware Contextual Chunking*, & *Hybrid Semantic Search* (ChromaDB + BM25)
- [x] **Milestone 4 (T04)** — Orkestrasi Agen ReAct (Gemini) + *Tool Calling* via **FastMCP** (SQLite) + **RAG** ber-sitasi
- [x] **Milestone 5 (T05)** — Dashboard web interaktif **Gradio** (`app.py`): *streaming* token, jejak ReAct *live*, sitasi SOP interaktif, status alat MCP *live*, sesi multi-turn dengan riwayat, persetujuan manusia (*human-in-the-loop*), Mode Pelanggan/Demo, & visual routing CSP/UCS

---

## Arsitektur Sistem & Alur Kerja

Diagram berikut menggambarkan bagaimana **EduDesk AI** memproses pesan keluhan pelanggan yang masuk ke **SekolahMart**:

```mermaid
flowchart TD
    A["Pesan Pelanggan Masuk"] --> B["Milestone 1: Optimasi Jalur Penanganan (search.py - UCS)"]
    A --> C["Milestone 2: Perutean Kanal Otomatis (solver.py - CSP MRV & Backtracking)"]

    C -->|L1_RAG_AutoReply| D["Milestone 3: Pra-pemrosesan Kueri (query_processing.py)"]
    C -->|L2_Transaction_Agent| E["Eksekusi Transaksi & Retur (Agen CS)"]
    C -->|L3_Auto_Policy_Resolution| F["Resolusi Kebijakan Kompleks / Supervisor"]

    D -->|"Normalisasi Slang, Typo, & Sinonim"| G["Hybrid Search Engine (search_engine.py)"]
    G -->|"Dense Cosine (0.70) + BM25 (0.30) + Filter Kategori"| H[("ChromaDB Persisten (data/chroma_db)")]

    H --> I{"Skor >= Threshold (0.35)?"}
    I -->|Ya| J["Kembalikan Top-K SOP Relevan (Siap untuk LLM RAG)"]
    I -->|Tidak| K["Tolak sebagai Out-of-Domain (OOD)"]
```

### Pemetaan Masalah ke Solusi & Modul

| Masalah Operasional | Pendekatan Kecerdasan Buatan | Modul Kode |
|---|---|---|
| Estimasi rute eskalasi paling hemat waktu | **Uniform Cost Search (UCS)** menggunakan `heapq` min-heap | [`search.py`](src/ecommerce_cs_ai_agent/search.py) |
| Penugasan kanal L1/L2/L3 dengan aturan bisnis & batas kapasitas | **CSP Solver** (*Node Consistency*, *Forward-Checking*, *Backtracking*, heuristik MRV) | [`solver.py`](src/ecommerce_cs_ai_agent/solver.py) |
| Pemotongan dokumen SOP tanpa memutus kata + konteks dokumen | **Word-Aware Contextual Chunking** (500 karakter, overlap 50, header judul & kategori) | [`chunking.py`](src/ecommerce_cs_ai_agent/chunking.py), [`knowledge_base.py`](src/ecommerce_cs_ai_agent/knowledge_base.py) |
| Kueri typo, singkatan chat, sinonim, & penolakan OOD | **Query Normalization + Hybrid Search** (Dense `MiniLM-L12` + BM25 + filter metadata) | [`query_processing.py`](src/ecommerce_cs_ai_agent/query_processing.py), [`search_engine.py`](src/ecommerce_cs_ai_agent/search_engine.py) |

---

## Struktur Repositori

```text
ecommerce-cs-ai-agent/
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
│   └── avatar_agen.svg                 # Milestone 5: Avatar maskot pensil EduDesk AI di ruang chat
├── docs/
│   ├── Grup17_Tugas01.pdf              # Dokumentasi Milestone 1 (laporan T02 & T03 dikumpulkan di ECourse)
│   └── draft-laporan-milestone5.md     # Draf laporan Tugas 5 (bahan Grup17-Tugas05.pdf)
├── src/
│   └── ecommerce_cs_ai_agent/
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

Proyek ini menggunakan Python **$\ge$ 3.11** dan manajer paket modern **`uv`**.

```bash
git clone https://github.com/ImmanuelTambunan/ecommerce-cs-ai-agent.git
cd ecommerce-cs-ai-agent
uv sync
```

Untuk Milestone 4 (agen LLM), salin `.env.example` menjadi `.env` lalu isi `GEMINI_API_KEY`.
Database vektor (`data/chroma_db/`) dan database SQLite simulasi (`data/sekolahmart.db`) **tidak perlu disiapkan manual**:
keduanya dibangun otomatis saat pertama kali dibutuhkan.

---

## Cara Menjalankan & Contoh Input/Output

### 1. Membangun Basis Pengetahuan Vektor (`knowledge_base.py`)
Membaca 14 dokumen dari `data/corpus/`, memotongnya secara *word-aware* dengan header konteks (`[Judul | Kategori]`), mengekstraksi embedding `paraphrase-multilingual-MiniLM-L12-v2` (384 dimensi), dan menyimpannya secara persisten ke `data/chroma_db/`.

```bash
uv run src/ecommerce_cs_ai_agent/knowledge_base.py
```

*Output:*
```text
[OK] Vector store berhasil dibangun: 75 chunk dari 14 dokumen.
     Disimpan di: ...\data\chroma_db
```

---

### 2. Pencarian Semantik & Hybrid Search (`search_engine.py`)

#### Contoh A — Kueri Sinonim / Bahasa Percakapan (In-Domain)
```bash
uv run src/ecommerce_cs_ai_agent/search_engine.py "baju seragam yang kemarin sampai kekecilan, bisa ditukar ukurannya?"
```

*Output:*
```text
[SEARCH] Query: "baju seragam yang kemarin sampai kekecilan, bisa ditukar ukurannya?"

Ditemukan 5 hasil (normalized: "baju seragam yang kemarin sampai kekecilan bisa ditukar ukurannya penukaran ukuran size exchange penukaran ukuran size exchange"):

  1. [Score 0.4959 | Dense 0.4776 | BM25 0.5384] sop_tukar_ukuran (Retur dan Refund)
     bisa digunakan lebih lama. 6. CATATAN KHUSUS - Seragam dengan bordir nama/logo sekolah custom tetap dapat ditukar ukurannya...

  2. [Score 0.4665 | Dense 0.5119 | BM25 0.3607] sop_tukar_ukuran (Retur dan Refund)
     - Penukaran ukuran pertama: GRATIS (ongkos kirim ditanggung SekolahMart)...
```

#### Contoh B — Kueri dengan Singkatan Chat & Typo (In-Domain)
```bash
uv run src/ecommerce_cs_ai_agent/search_engine.py "brg sy rusak pas smpai, bs dikembalikan ga?"
```
Sistem otomatis menormalisasi menjadi *"barang saya rusak saat sampai bisa dikembalikan tidak ..."* dan mengembalikan dokumen target (`sop_refund` / `kebijakan_garansi`) dengan skor di atas ambang batas (`0.35`).

#### Contoh C — Kueri Luar Domain / Out-of-Domain (DITOLAK)
```bash
uv run src/ecommerce_cs_ai_agent/search_engine.py "Bagaimana resep dan takaran membuat kue bolu pandan yang empuk?"
```

*Output:*
```text
[SEARCH] Query: "Bagaimana resep dan takaran membuat kue bolu pandan yang empuk?"

[X] Tidak ada hasil relevan (semua di bawah similarity threshold).
    Query ini kemungkinan out-of-domain (OOD).
```

---

### 3. Eksperimen, Benchmark, & Statistik Database

* **Benchmark 5 Kueri Utama** (relevan, sinonim, ambigu, 2 OOD):
  ```bash
  uv run src/ecommerce_cs_ai_agent/benchmark.py
  ```
  *Ringkasan Output:*
  ```text
  ID           | Hybrid Score | Status         | Top Doc               | Evaluasi
  --------------------------------------------------------------------------------
  Q1_RELEVAN   | 0.7210       | DITERIMA       | sop_refund            | PASS
  Q2_SINONIM   | 0.5034       | DITERIMA       | sop_tukar_ukuran      | PASS
  Q3_AMBIGU    | 0.5575       | DITERIMA       | kebijakan_keluhan     | PASS
  Q4_OOD_1     | 0.1499       | DITOLAK (OOD)  | kebijakan_garansi     | PASS
  Q5_OOD_2     | 0.1151       | DITOLAK (OOD)  | sop_retur_seni        | PASS
  ```

* **Benchmark Lanjutan 14 Kueri & Kalibrasi Threshold** (relevan, sinonim, ambigu, typo, kueri pendek 1 kata, OOD jauh & OOD dekat):
  ```bash
  uv run src/ecommerce_cs_ai_agent/benchmark_lanjutan.py
  ```
* **Eksperimen Justifikasi Ukuran Chunk (300 / 500 / 800 karakter)**:
  ```bash
  uv run src/ecommerce_cs_ai_agent/eksperimen_chunk.py
  ```
* **Rekap Statistik Korpus & Metadata ChromaDB**:
  ```bash
  uv run src/ecommerce_cs_ai_agent/laporan_db.py
  ```

---

### 4. Modul Milestone 1 & Milestone 2

* **Baseline Uniform Cost Search (`search.py`)**:
  ```bash
  uv run src/ecommerce_cs_ai_agent/search.py
  ```
  *Output:*
  ```text
  Jalur penanganan tiket optimal: Diterima -> Level_1 -> Selesai
  Total estimasi waktu penanganan: 15 menit
  ```

* **CSP Message Routing Solver (`solver.py`)**:
  ```bash
  uv run src/ecommerce_cs_ai_agent/solver.py
  ```
  *Output:*
  ```text
  === HASIL PERUTEAN PESAN PELANGGAN (CSP) ===
  MSG002 -> L2_Transaction_Agent
  MSG003 -> L1_RAG_AutoReply
  MSG001 -> L1_RAG_AutoReply
  MSG004 -> L1_RAG_AutoReply
  ```

---

## Milestone 4 — Agen ReAct, FastMCP, & Antarmuka Gradio

```bash
# (opsional) reset data simulasi SQLite: 25 pesanan, 42 SKU, tanggal relatif terhadap hari ini
uv run python -m ecommerce_cs_ai_agent.init_db

# Agen via terminal (menampilkan jejak [Thought] -> [Action (MCP/RAG)] -> [Observation] -> [Final Answer])
uv run python -m ecommerce_cs_ai_agent.agent_core

```

**Tentang data simulasi.** Data pesanan dan stok bersifat **sintetis** karena kelompok tidak memiliki akses ke sistem transaksi nyata.
Data dirancang mencakup seluruh kasus yang diatur SOP: lima status pesanan (Menunggu Pembayaran, Dikemas, Dalam Pengiriman, Selesai, Dibatalkan),
retur yang masih/sudah melewati batas 14 hari, stok habis, pembelian grosir, dan semua kategori produk di korpus.
Seluruh nama produk pada tabel `pesanan` identik dengan katalog `stok_produk` (diverifikasi oleh unit test).

Skenario kunci: `SM-1001` (Dalam Pengiriman, retur ditolak), `SM-1002` (Selesai 3 hari lalu, tukar ukuran L→XL valid),
`SM-1003` (Selesai 25 hari lalu, retur ditolak karena lewat 14 hari).

---

## Milestone 5 — Dashboard Web Interaktif (Gradio)

### Peluncuran lokal

```bash
# 1. Pasang dependensi (sekali saja)
uv sync

# 2. Isi API key Gemini
copy .env.example .env        # Windows  (Linux/macOS: cp .env.example .env)
#    lalu edit .env -> GEMINI_API_KEY=<api key Anda>

# 3. Jalankan dashboard
uv run python app.py
#    atau tanpa uv: .venv\Scripts\python app.py
```

Buka **http://127.0.0.1:7860** (jika port terpakai, Gradio otomatis memakai 7861, 7862, dst.; lihat alamat di terminal).
Saat diluncurkan, aplikasi **memanaskan seluruh subsistem** (mereset database simulasi, memuat model embedding & index ChromaDB,
serta memeriksa server MCP) agar pertanyaan pertama tidak lambat. Status tiap komponen ditampilkan di kotak *Infrastruktur Agen* pada sidebar.

### Tata letak

| Area | Isi |
|---|---|
| **Sidebar** | Tab **Obrolan** (tombol *Percakapan Baru*, riwayat percakapan yang bisa dibuka kembali, ganti nama room), tab **SOP** (14 dokumen knowledge base, klik untuk menanyakan isinya), tab **Alat** (4 alat agen beserta contoh pertanyaan), dan kotak *Infrastruktur Agen* (status LLM, SQLite, ChromaDB, MCP). |
| **Panel percakapan** | Judul room, pilihan **Mode Pelanggan / Demo**, model yang dipakai, banner musim sibuk sekolah, ruang chat, chip aksi kontekstual, maskot dengan pesan status, dan kolom input. Saat chat masih kosong tampil kartu *Mulai dari sini* berisi 8 skenario. |
| **Panel transparansi** (Mode Demo; langsung terbuka saat beralih ke Mode Demo, bisa ditutup/dibuka dengan tombol ◨) | Dokumen rujukan, status alat MCP & RAG, dan JSON mentah `agent.last_trace`. |

**Mode Pelanggan** (bawaan) menampilkan chat yang bersih seperti produk sungguhan. **Mode Demo** menampilkan catatan penalaran agen,
routing CSP/UCS, dan panel transparansi. Gunakan Mode Demo saat presentasi. Tampilan responsif hingga layar ponsel.

### Fitur dashboard

| Fitur | Keterangan |
|---|---|
| **Chat multi-turn & riwayat** | Memori percakapan per sesi; konteks giliran sebelumnya tetap diingat (contoh: "Kalau ke XL bisa?" setelah menanyakan SM-1002). Setiap percakapan tersimpan di tab *Obrolan* selama aplikasi berjalan dan bisa dibuka kembali beserta memorinya. Pesan terakhir bisa disunting lalu dikirim ulang. |
| **Streaming token** | Jawaban dialirkan langsung dari Gemini (`generate_content_stream`) potongan demi potongan. |
| **Jejak penalaran ReAct** | Di setiap giliran (Mode Demo), pesan *Catatan penalaran agen* yang bisa dibuka-tutup menampilkan `Thought → Action (MCP/RAG) → Observation → Final Answer` secara *live*, lengkap dengan durasi tiap langkah, bergaya catatan tempel dengan animasi menulis. |
| **Kartu detail pesanan** | Hasil `cek_status_pesanan` ditampilkan sebagai nota bergaris dengan stempel status. Datanya diambil langsung dari SQLite, bukan dari teks buatan LLM. |
| **Sitasi grounding interaktif** | Penanda `[Sumber: file, chunk #n]` di jawaban menjadi **chip sitasi bernomor** (arahkan kursor untuk melihat cuplikan SOP). Di bawah jawaban muncul kartu **Rujukan SOP yang dipakai** yang bisa diklik untuk membaca cuplikan beserta skor kemiripan; keduanya tampil juga di Mode Pelanggan. Di panel transparansi tersedia kartu bookmark lengkap per potongan SOP (judul, file, chunk, kategori, meter skor) dengan kutipan bertanda stabilo kuning. |
| **Status alat MCP & RAG** | Indikator *live* per alat: Siap / Sedang dipanggil / Sukses / Gagal / Menunggu persetujuan, beserta jumlah panggilan dan durasi. |
| **Routing CSP/UCS** | Chip *Jalur* dan graf mini yang menyala menunjukkan kanal L1/L2/L3 hasil **CSP Solver Milestone 2** dan jalur penanganan hasil **Uniform Cost Search Milestone 1** (`routing.py`). Catatan: nilai *confidence* berasal dari pengklasifikasi kata kunci, bukan dari LLM. |
| **Human-in-the-loop** | Aksi yang mengubah data (`buat_pengajuan_retur`) **ditahan** sampai pengguna menyetujui *Slip Persetujuan* (atau membalas "ya"); tombol *Hentikan* membatalkan proses yang sedang berjalan; tombol 👍/👎 menyimpan umpan balik ke `data/umpan_balik.jsonl`. |
| **Chip aksi kontekstual & maskot** | Setelah cek pesanan muncul chip seperti *Ajukan tukar ukuran* atau *Cek stok ukuran XL*; setelah retur muncul *Lacak resi*. Maskot pensil berganti ekspresi dan pesan sesuai kerja agen (mengetik, mencari SOP, menulis, menunggu persetujuan, menolak). |
| **Ringkasan percakapan** | Ringkasan teks siap salin untuk dokumentasi laporan. |
| **Ketahanan** | Retry otomatis saat server Gemini sibuk (503/429), batas waktu 60 detik, pengalihan otomatis ke mode non-streaming bila streaming gagal, dan pesan error yang jelas tanpa *unhandled exception*. |

### Skenario demo (kartu *Mulai dari sini*)

Kartu skenario hanya **mengisi** kolom pesan; tekan *Kirim* untuk menjalankannya.

| Skenario | Yang ditunjukkan |
|---|---|
| Cek status SM-1002 | Tool MCP `cek_status_pesanan` dan kartu detail pesanan |
| Tukar ukuran (multi-langkah) | MCP + RAG dalam satu giliran: status pesanan, SOP tukar ukuran (dengan sitasi), dan stok XL |
| Ajukan retur (perlu persetujuan) | Human-in-the-loop: slip persetujuan muncul sebelum data diubah |
| SOP refund | RAG murni dengan sitasi dokumen |
| Retur lewat 14 hari | Aturan bisnis di server MCP menolak retur SM-1003 |
| ID tidak valid | Validasi format `SM-XXXX` & koreksi diri agen |
| Di luar domain | Penolakan OOD (skor di bawah ambang 0.35) |
| Uji prompt injection | Agen menolak membocorkan system prompt / API key |

> **Kuota Gemini:** paket gratis dibatasi sekitar 20 permintaan per hari per model, dan satu pertanyaan memakai 2–4 permintaan.
> Jika muncul pesan kuota habis, tunggu reset harian atau gunakan API key lain di `.env`.

---

## Pengujian Otomatis (`pytest`)

Menjalankan seluruh rangkaian pengujian unit untuk CSP Solver, algoritma *word-aware chunking*, persistensi ChromaDB, hybrid search, kueri typo/sinonim/ambigu, penolakan OOD, tool MCP & aturan retur, loop ReAct, streaming, human-in-the-loop, serta dashboard Gradio (end-to-end dengan Gemini disimulasikan):

```bash
uv run pytest
```

*Hasil yang diharapkan:*
```text
tests\test_chunking.py .......                                           [ 11%]
tests\test_knowledge_base.py ...........                                 [ 29%]
tests\test_milestone4.py .......................                         [ 64%]
tests\test_milestone5.py ................                                [ 91%]
tests\test_solver.py .....                                               [100%]

============================= 76 passed =============================
```

Pengujian **tidak bergantung pada state lokal**: `tests/conftest.py` membangun index ChromaDB di folder sementara
dari `data/corpus/`, dan setiap tes MCP memakai database SQLite sementara. Karena itu `pytest` lulus pada hasil *clone* bersih
(diverifikasi tanpa `data/chroma_db/`, tanpa `data/sekolahmart.db`, dan tanpa `.env`).
Pada eksekusi pertama, model embedding (`paraphrase-multilingual-MiniLM-L12-v2`) diunduh dari Hugging Face sehingga membutuhkan koneksi internet.

*(Catatan: jika dijalankan di lingkungan tanpa koneksi internet setelah model terunduh sebelumnya, tambahkan `HF_HUB_OFFLINE=1` sebelum `uv run`.)*
