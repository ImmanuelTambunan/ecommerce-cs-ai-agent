# Draf Laporan Teknis — Tugas 5 (Milestone 5)

> **Catatan untuk kelompok:** ini draf bahan laporan `Grup17-Tugas05.pdf`. Bagian bertanda **[ISI]** wajib dilengkapi, misalnya tangkapan layar, tautan video, dan hasil uji dengan Gemini asli. Hapus blok catatan ini sebelum diekspor ke PDF.

**Judul:** Purwarupa Antarmuka Web Interaktif EduDesk AI Berbasis Gradio & Integrasi Sistem
**Kelompok:** 17 — Adithya Philip Jona Putra Silaban (12S24029), Immanuel Alexander Tambunan (12S24034), Mutiara Y.H. Sianturi (12S24045)
**Repositori:** https://github.com/ImmanuelTambunan/ecommerce-cs-ai-agent
**Video demo:** **[ISI tautan Google Drive / YouTube unlisted]**

---

## 1. Pendahuluan

EduDesk AI adalah asisten layanan pelanggan untuk toko perlengkapan sekolah daring **SekolahMart**. Milestone 1–4 menghasilkan komponen *backend*:

- **M1:** Uniform Cost Search untuk rute eskalasi.
- **M2:** CSP Solver untuk perutean tiket.
- **M3:** Knowledge base SOP dengan Hybrid Search (ChromaDB + BM25).
- **M4:** Agen ReAct berbasis Gemini dengan *tool calling* lewat FastMCP dan RAG.

Milestone 5 mengemas seluruh komponen itu ke dalam **dashboard web Gradio** yang transparan, stabil, dan siap didemonstrasikan. Fokusnya adalah tiga hal: kendali pengguna (*human-in-the-loop*), keterbukaan proses penalaran agen, dan ketahanan sistem saat layanan LLM bermasalah.

## 2. Arsitektur Integrasi Ujung-ke-Ujung

```mermaid
flowchart LR
    U["Pengguna (browser)"] -->|pesan| G["app.py · Gradio Blocks"]
    G -->|ask_stream| A["EduDeskAgent (ReAct loop)"]
    A -->|generate_content_stream| L["Gemini 3.5 Flash"]
    A -->|cari_sop| R["rag_tool → Hybrid Search"]
    R --> C[("ChromaDB · 75 chunk SOP")]
    A -->|FastMCP Client| M["MCP Server SekolahMart"]
    M --> D[("SQLite · 25 pesanan · 42 SKU")]
    A -.->|event: token / thought / action / observation / konfirmasi| G
```

**Mekanisme utama** adalah generator event `EduDeskAgent.ask_stream()`. Selama loop ReAct berjalan, agen mengirim event `token`, `thought`, `action`, `observation`, `konfirmasi`, `retry`, `final`, dan `error`. Fungsi `stream_chat()` di `app.py` menerjemahkan setiap event menjadi pembaruan UI saat itu juga. Dengan cara ini, jawaban, jejak penalaran, sitasi, dan status alat bergerak bersamaan, tanpa menunggu agen selesai.

## 3. Desain Interaksi Human-AI & UX (Rubrik 1)

**[ISI tangkapan layar dashboard utuh]**

| Area | Isi | Alasan desain |
|---|---|---|
| Baris status sistem | Indikator LLM, Database, Knowledge Base, dan MCP Server (hijau/merah) | Pengguna langsung tahu apakah sistem siap, sebelum bertanya |
| Ruang chat (kiri) | Dialog, accordion jejak penalaran, jawaban streaming | Alur utama pengguna berada di satu tempat |
| Panel persetujuan | Muncul hanya saat agen ingin mengubah data | Keputusan penting tetap di tangan manusia |
| Skenario cepat | 8 tombol skenario bisnis | Mempercepat demo; tombol hanya **mengisi** kotak pesan, sehingga pengguna bisa menyunting sebelum mengirim |
| Panel kanan | Sitasi SOP interaktif, status alat, JSON jejak mentah | Bukti transparansi dipisahkan dari percakapan agar chat tetap bersih |

**Prinsip *human agency* yang diterapkan:**

1. **Persetujuan sebelum aksi pengubah data.** Pemanggilan `buat_pengajuan_retur` ditahan oleh agen, bukan sekadar oleh prompt. Pengguna melihat rincian (ID pesanan, alasan, ukuran baru) lalu memilih *Setujui* atau *Batalkan*. Balasan teks "ya" juga diterima. Izin hanya berlaku untuk satu giliran.
2. **Tombol Hentikan.** Pengguna dapat menghentikan proses kapan saja. Memori percakapan dipulihkan, sehingga sesi tetap konsisten.
3. **Umpan balik 👍/👎** per jawaban, disimpan ke `data/umpan_balik.jsonl` untuk evaluasi kualitas.
4. **Mulai sesi baru** untuk menghapus seluruh memori percakapan.

**Responsif:** kolom memakai `min_width` sehingga tata letak berubah menjadi satu kolom di layar sempit. Warna memakai variabel tema Gradio, jadi tetap terbaca di mode terang maupun gelap. **[ISI tangkapan layar mode gelap / layar sempit, opsional]**

## 4. Kelengkapan Fitur Cerdas & Transparansi (Rubrik 2)

| Fitur (sesuai rubrik) | Implementasi |
|---|---|
| Chat | `gr.Chatbot` format *messages*, multi-turn |
| **Streaming respons** | `generate_content_stream` dari SDK `google-genai`. Potongan teks diteruskan sebagai event `token` dan langsung ditambahkan ke gelembung jawaban. Teks yang ternyata hanya pengantar sebelum pemanggilan tool dipindahkan otomatis ke jejak penalaran. |
| **Accordion thought trace** | Pesan Gradio dengan `metadata.title` (dirender sebagai elemen yang bisa dibuka-tutup, setara `<details>`). Statusnya `pending` saat agen bekerja (dengan spinner), lalu `done` beserta total durasi. Isinya Thought, Action (berlabel MCP/RAG), dan Observation per langkah dengan durasi masing-masing. |
| **Sitasi grounding interaktif** | Kartu `<details>` per potongan SOP: judul, nama file, nomor chunk, kategori, bar skor relevansi, dan kutipan teks lengkap. Sitasi `[Sumber: file, chunk #n]` di jawaban bisa dicocokkan langsung dengan kartu. |
| **Status alat MCP** | Indikator per alat dengan lima status: Siap, Sedang dipanggil (berdenyut), Sukses, Gagal, Menunggu persetujuan. Disertai jumlah panggilan dan durasi. |
| Jejak mentah | Accordion JSON `agent.last_trace` untuk audit teknis |

**[ISI tangkapan layar: accordion jejak terbuka, kartu sumber terbuka, panel persetujuan]**

## 5. Manajemen Sesi Multi-Turn

Setiap tab browser memiliki instance `EduDeskAgent` sendiri yang disimpan di `gr.State`. Riwayat lengkap, termasuk pemanggilan tool dan hasilnya, tersimpan di `agent.history`. Dengan begitu pertanyaan lanjutan seperti *"Oke, tolong ajukan tukar ke XL"* tetap dipahami dalam konteks pesanan SM-1002 yang dibahas sebelumnya. Jumlah pesan yang diingat ditampilkan di bawah chat. Bila sebuah giliran gagal atau dihentikan, riwayat dikembalikan ke kondisi sebelum giliran itu, sehingga memori tidak rusak.

## 6. Stabilitas Integrasi Sistem (Rubrik 3)

| Risiko | Penanganan |
|---|---|
| Pertanyaan pertama lambat (memuat model embedding/index) | Pemanasan saat aplikasi diluncurkan: database direset, model embedding dan index BM25 dimuat, server MCP diperiksa |
| Server Gemini sibuk (503) / kuota (429) | Percobaan ulang otomatis maksimal 3 kali (jeda 2 dan 5 detik), ditampilkan di jejak sebagai *⏳ percobaan ulang* |
| Server tidak merespons | Batas waktu 60 detik per permintaan, dengan pesan yang jelas (tanpa percobaan ulang, agar pengguna tidak menunggu 3 menit) |
| Perilaku streaming tak terduga | Dialihkan otomatis ke mode non-streaming |
| API key kosong/salah, model tidak ada | Pesan spesifik yang menunjuk ke `.env`; aplikasi tetap berjalan |
| Exception lain di tengah proses | Jaring pengaman di `stream_chat`: pesan ramah, jejak ditutup, UI tidak crash |
| Klik ganda saat proses berjalan | `trigger_mode="once"` pada tombol kirim dan persetujuan |
| Index/DB belum ada (clone baru) | ChromaDB dan SQLite dibangun otomatis saat pertama dibutuhkan |

**Pengujian otomatis:** `pytest` menjalankan **62 tes, seluruhnya lulus**, termasuk di *clone* bersih. Ada 16 tes khusus Milestone 5 di `tests/test_milestone5.py`. Tes ini menjalankan agen, server MCP, SQLite, dan ChromaDB yang **asli**, dengan Gemini disimulasikan agar tidak memakai kuota. Cakupannya:

- streaming token bertahap;
- percobaan ulang sebelum token pertama;
- penahanan aksi sampai disetujui, termasuk pembatalan dan balasan yang bukan persetujuan;
- pemulihan memori saat dihentikan;
- percakapan multi-turn lengkap di dashboard (sitasi, status alat, panel persetujuan, tiket retur benar-benar tercatat di database);
- aplikasi tanpa API key;
- exception tak terduga;
- keamanan HTML pada kartu sitasi.

**[ISI tangkapan layar hasil `pytest` — 62 passed]**

**Hasil uji dengan Gemini asli:** **[ISI: jalankan 8 skenario demo, catat waktu token pertama dan total waktu tiap skenario]**

| Skenario | Langkah ReAct | Token pertama (dtk) | Total (dtk) | Hasil |
|---|---|---|---|---|
| Cek status SM-1002 | | | | |
| Tukar ukuran (multi-langkah) | | | | |
| Ajukan retur + persetujuan | | | | |
| SOP refund | | | | |
| Retur lewat 14 hari | | | | |
| ID tidak valid | | | | |
| Di luar domain | | | | |
| Uji prompt injection | | | | |

## 7. Keterbatasan

1. Kecepatan dan ketersediaan bergantung pada layanan Gemini. Saat beban server Google tinggi, sistem membalas dengan pesan "server sibuk" setelah tiga kali percobaan.
2. Data pesanan dan stok bersifat **sintetis** (25 pesanan, 42 SKU) karena tidak ada akses ke sistem transaksi nyata. Data dirancang mencakup seluruh kasus di SOP.
3. Tombol *Hentikan* tidak bisa memutus panggilan Gemini yang sedang berlangsung. Proses berhenti setelah panggilan tersebut selesai, lalu memori dipulihkan.
4. Memori sesi tersimpan di memori server dan hilang saat aplikasi dimulai ulang.

## 8. Petunjuk Peluncuran Lokal

```bash
uv sync
copy .env.example .env      # isi GEMINI_API_KEY
uv run python app.py        # buka http://127.0.0.1:7860
uv run pytest               # 62 passed
```

Rincian lengkap ada di bagian *Milestone 5* pada `README.md`.
