# Draf Laporan Teknis — Tugas 5 (Milestone 5)

> **Catatan untuk kelompok:** ini draf bahan laporan `Grup17-Tugas05.pdf`. Bagian bertanda **[ISI]** wajib dilengkapi, misalnya tangkapan layar, tautan video, dan hasil uji dengan Gemini asli. Hapus blok catatan ini sebelum diekspor ke PDF.

**Judul:** Purwarupa Antarmuka Web Interaktif EduDesk AI Berbasis Gradio & Integrasi Sistem
**Kelompok:** 17 — Adithya Philip Jona Putra Silaban (12S24029), Immanuel Alexander Tambunan (12S24034), Mutiara Y.H. Sianturi (12S24045)
**Repositori:** https://github.com/ImmanuelTambunan/edudesk-ai-sekolahmart
**Video demo:** **[ISI tautan Google Drive / YouTube unlisted]**

---

## 1. Pendahuluan

EduDesk AI adalah asisten layanan pelanggan untuk toko perlengkapan sekolah daring **SekolahMart**. Milestone 1–4 menghasilkan komponen *backend*:

- **M1:** Uniform Cost Search untuk rute eskalasi penanganan tiket.
- **M2:** CSP Solver untuk perutean tiket ke kanal L1/L2/L3.
- **M3:** Knowledge base SOP dengan Hybrid Search (ChromaDB + BM25).
- **M4:** Agen ReAct berbasis Gemini dengan *tool calling* lewat FastMCP dan RAG.

Milestone 5 mengemas seluruh komponen itu ke dalam **dashboard web Gradio** yang transparan, stabil, dan siap didemonstrasikan. Fokusnya ada tiga: kendali pengguna (*human-in-the-loop*), keterbukaan proses penalaran agen, dan ketahanan sistem saat layanan LLM bermasalah. Hasil Milestone 1–2 juga ditampilkan langsung di dashboard sebagai visual routing tiket.

## 2. Arsitektur Integrasi Ujung-ke-Ujung

```mermaid
flowchart LR
    U["Pengguna (browser)"] -->|pesan| G["app.py · Gradio Blocks"]
    G -->|rutekan_pesan| RT["routing.py · CSP (M2) + UCS (M1)"]
    G -->|ask_stream| A["EduDeskAgent (ReAct loop)"]
    A -->|generate_content_stream| L["Gemini 3.5 Flash-Lite<br/>(cadangan: 3.1 Flash-Lite)"]
    A -->|cari_sop| R["rag_tool → Hybrid Search"]
    R --> C[("ChromaDB · 75 chunk SOP")]
    A -->|FastMCP Client| M["MCP Server SekolahMart"]
    M --> D[("SQLite · 25 pesanan · 42 SKU")]
    A -.->|event: token / thought / action / observation / konfirmasi| G
```

**Mekanisme utama** adalah generator event `EduDeskAgent.ask_stream()`. Selama loop ReAct berjalan, agen mengirim event `token`, `thought`, `action`, `observation`, `konfirmasi`, `retry`, `final`, dan `error`. Fungsi `stream_chat()` di `app.py` menerjemahkan setiap event menjadi pembaruan UI saat itu juga. Jawaban, jejak penalaran, sitasi, status alat, dan ekspresi maskot bergerak bersamaan tanpa menunggu agen selesai.

## 3. Desain Interaksi Human-AI & UX

**[ISI tangkapan layar dashboard utuh — Mode Pelanggan dan Mode Demo]**

| Area | Isi | Alasan desain |
|---|---|---|
| Sidebar · tab Obrolan | Tombol *Percakapan Baru*, riwayat percakapan, ganti nama room | Pengguna bisa berpindah dan kembali ke percakapan lama, termasuk memori agennya |
| Sidebar · tab SOP & Alat | Daftar 14 dokumen SOP dan 4 alat agen, masing-masing dengan contoh pertanyaan | Pengguna tahu apa yang bisa ditanyakan dan alat apa yang dipakai agen |
| Kotak *Infrastruktur Agen* | Status LLM, SQLite, ChromaDB, dan MCP | Pengguna langsung tahu apakah sistem siap sebelum bertanya |
| Layar kosong *Mulai dari sini* | Maskot, sapaan, dan 8 kartu skenario | Mengurangi kebingungan di awal; kartu hanya **mengisi** kolom pesan sehingga pengguna bisa menyunting sebelum mengirim |
| Ruang chat | Dialog, kartu detail pesanan, jawaban streaming dengan chip sitasi, kartu *Rujukan SOP*, chip aksi kontekstual | Alur utama dan bukti jawabannya berada di satu tempat |
| Slip persetujuan | Muncul hanya saat agen ingin mengubah data | Keputusan penting tetap di tangan manusia |
| Panel transparansi (Mode Demo) | Sitasi SOP, status alat, JSON jejak mentah | Bukti teknis dipisahkan dari percakapan agar chat tetap bersih; tidak tampil di Mode Pelanggan dan langsung terbuka saat beralih ke Mode Demo |

**Mode Pelanggan vs Mode Demo.** Mode Pelanggan (bawaan) hanya menampilkan chat yang bersih, seperti produk sungguhan. Mode Demo menampilkan catatan penalaran agen, routing CSP/UCS, dan panel transparansi untuk keperluan audit dan presentasi.

**Prinsip *human agency* yang diterapkan:**

1. **Persetujuan sebelum aksi pengubah data.** Pemanggilan `buat_pengajuan_retur` ditahan oleh agen, bukan sekadar oleh prompt. Pengguna melihat *Slip Persetujuan* berisi ID pesanan, alasan, dan ukuran baru, lalu memilih *Setujui & Proses* atau *Batalkan Pengajuan*. Balasan teks "ya" juga diterima. Izin hanya berlaku untuk satu giliran.
2. **Tombol Hentikan.** Pengguna dapat menghentikan proses kapan saja. Memori percakapan dipulihkan, sehingga sesi tetap konsisten.
3. **Sunting pesan terakhir** lalu kirim ulang bila pertanyaan kurang tepat.
4. **Umpan balik 👍/👎** per jawaban, disimpan ke `data/umpan_balik.jsonl` untuk evaluasi kualitas.
5. **Percakapan baru** untuk memulai sesi dengan memori kosong.

**Bahasa dan umpan balik visual.** Maskot pensil berganti ekspresi sesuai kerja agen (menyimak saat pengguna mengetik, mencari saat memanggil SOP atau database, menulis saat jawaban dialirkan, menunggu saat butuh persetujuan, menolak saat pertanyaan di luar domain). Gelembung bicaranya memakai bahasa yang hangat, misalnya *"Bentar ya, aku cek gudang dulu…"*. Chip aksi kontekstual menyarankan langkah berikutnya: setelah cek pesanan muncul *Ajukan tukar ukuran*, setelah retur muncul *Lacak resi*.

**Tipografi dan aksesibilitas.** Judul memakai Bricolage Grotesque, isi chat Plus Jakarta Sans 15 px dengan *line-height* 1,55, serta ID, nama alat, dan JSON memakai JetBrains Mono. Ukuran label minimal 12 px dan warna teks kecil dibuat cukup kontras. Tata letak responsif: di bawah 1100 px kolom menumpuk dengan area obrolan tetap paling atas, dan di bawah 760 px (ponsel) kartu skenario, tombol Kirim/Hentikan, dan slip persetujuan menjadi satu kolom yang mudah disentuh. **[ISI tangkapan layar tampilan ponsel, opsional]**

## 4. Kelengkapan Fitur Cerdas & Transparansi

| Fitur | Implementasi |
|---|---|
| Chat | `gr.Chatbot` format *messages*, multi-turn, dengan riwayat percakapan yang bisa dibuka kembali |
| **Streaming respons** | `generate_content_stream` dari SDK `google-genai`. Potongan teks diteruskan sebagai event `token` dan langsung ditambahkan ke gelembung jawaban. Teks yang ternyata hanya pengantar sebelum pemanggilan tool dipindahkan otomatis ke jejak penalaran. |
| **Jejak penalaran ReAct** | Pesan Gradio dengan `metadata.title` yang bisa dibuka-tutup. Statusnya `pending` saat agen bekerja, lalu `done` beserta total durasi. Isinya Thought, Action (berlabel MCP/RAG), dan Observation per langkah dengan durasi masing-masing, ditampilkan sebagai catatan tempel yang ditulis langkah demi langkah. |
| **Kartu detail pesanan** | Hasil `cek_status_pesanan` dirender sebagai nota dari data SQLite asli (bukan teks buatan LLM), lengkap dengan stempel status. |
| **Sitasi grounding interaktif** | Tiga lapis, terlihat juga di Mode Pelanggan: (1) penanda `[Sumber: file, chunk #n]` di jawaban diubah menjadi **chip sitasi bernomor**; arahkan kursor ke chip untuk melihat cuplikan SOP-nya; (2) tepat di bawah jawaban muncul kartu **Rujukan SOP yang dipakai**, yang bisa diklik untuk membuka cuplikan dokumen beserta skor kemiripan (nomornya sama dengan nomor chip); (3) di panel transparansi Mode Demo, kartu bookmark lengkap per potongan SOP: judul, file, chunk, kategori, meter skor, dan kutipan utuh yang ditandai stabilo. |
| **Status alat MCP & RAG** | Indikator per alat dengan lima status: Siap, Sedang dipanggil, Sukses, Gagal, Menunggu persetujuan. Disertai jumlah panggilan dan durasi. |
| **Visual routing (M1 + M2)** | `routing.py` mengklasifikasikan pesan menjadi tiket (kategori, prioritas, *confidence*), lalu memakai `TicketRoutingCSP` Milestone 2 untuk memilih kanal L1/L2/L3 dan `uniform_cost_search` Milestone 1 untuk menghitung jalur serta estimasi waktu penanganan. Hasilnya tampil sebagai chip *Jalur* dan graf mini yang menyala. |
| Jejak mentah | Accordion JSON `agent.last_trace` untuk audit teknis |
| Ringkasan percakapan | Teks siap salin untuk dokumentasi |

**Catatan kejujuran tentang routing:** nilai *confidence* pada chip routing berasal dari pengklasifikasi kata kunci sederhana di `routing.py`, bukan dari keluaran LLM. Routing ini bersifat visualisasi keputusan Milestone 1–2 dan tidak mengubah alur kerja agen ReAct. Satu batasan unary ditambahkan di atas CSP Milestone 2: pesan transaksional (butuh data pesanan atau stok) tidak boleh ke L1, karena L1 hanya *auto-reply* RAG tanpa akses database.

**[ISI tangkapan layar: catatan penalaran terbuka, kartu sitasi terbuka, chip routing + graf, slip persetujuan, kartu detail pesanan]**

## 5. Manajemen Sesi Multi-Turn

Setiap tab browser memiliki instance `EduDeskAgent` sendiri yang disimpan di `gr.State`. Riwayat lengkap, termasuk pemanggilan tool dan hasilnya, tersimpan di `agent.history`. Dengan begitu pertanyaan lanjutan seperti *"Oke, tolong ajukan tukar ke XL"* tetap dipahami dalam konteks pesanan SM-1002 yang dibahas sebelumnya. Setiap percakapan juga disimpan di daftar riwayat sidebar (judul otomatis, misalnya *Pesanan SM-1002*, dan waktu terakhir), sehingga dapat dibuka kembali lengkap dengan memori agennya. Bila sebuah giliran gagal atau dihentikan, riwayat dikembalikan ke kondisi sebelum giliran itu, sehingga memori tidak rusak.

## 6. Stabilitas Integrasi Sistem

| Risiko | Penanganan |
|---|---|
| Pertanyaan pertama lambat (memuat model embedding/index) | Pemanasan saat aplikasi diluncurkan: database direset, model embedding dan index BM25 dimuat, server MCP diperiksa |
| Server Gemini sibuk (503/504) / kuota (429) | Langsung beralih ke model cadangan `gemini-3.1-flash-lite` tanpa jeda (langkah **Ganti Model** di jejak penalaran); model utama dilewati 5 menit. Bila cadangan juga gagal, percobaan ulang otomatis (jeda 2 dan 5 detik), total maksimal 3 kali |
| Server lambat / tidak merespons | Bila model utama belum mengirim respons pertama dalam 8 detik, agen beralih ke model cadangan; batas keras 60 detik per permintaan dengan pesan yang jelas |
| Perilaku streaming tak terduga | Dialihkan otomatis ke mode non-streaming |
| API key kosong/salah, model tidak ada | Pesan spesifik yang menunjuk ke `.env`; aplikasi tetap berjalan |
| Exception lain di tengah proses | Jaring pengaman di `stream_chat`: pesan ramah, jejak ditutup, UI tidak crash |
| Klik ganda saat proses berjalan | `trigger_mode="once"` pada tombol kirim dan persetujuan |
| Index/DB belum ada (clone baru) | ChromaDB dan SQLite dibangun otomatis saat pertama dibutuhkan |
| Konten HTML dari data atau dokumen | Semua teks di-*escape* sebelum dirender (kartu sitasi, kartu pesanan, slip, maskot) |

**Pengujian otomatis:** `pytest` menjalankan **84 tes, seluruhnya lulus**, termasuk pada hasil *clone* bersih dari GitHub. Ada 30 tes khusus Milestone 5 di `tests/test_milestone5.py`. Tes ini menjalankan agen, server MCP, SQLite, dan ChromaDB yang **asli**, dengan Gemini disimulasikan agar tidak memakai kuota. Cakupannya:

- streaming token bertahap dan percobaan ulang sebelum token pertama;
- pengalihan otomatis ke mode non-streaming;
- penahanan aksi sampai disetujui, termasuk pembatalan dan balasan yang bukan persetujuan;
- pemulihan memori saat dihentikan;
- percakapan multi-turn lengkap di dashboard (sitasi, status alat, slip persetujuan, tiket retur benar-benar tercatat di database);
- simpan dan buka kembali riwayat percakapan, serta sunting pesan terakhir tanpa kehilangan memori sebelumnya;
- routing CSP/UCS untuk berbagai jenis pesan;
- aplikasi tanpa API key dan exception tak terduga;
- chip sitasi bernomor dan kartu rujukan SOP di dalam obrolan (penomoran konsisten, potongan ganda dibuang);
- keamanan HTML pada kartu sitasi, kartu rujukan, kartu pesanan, dan maskot.

**[ISI tangkapan layar hasil `pytest` — 84 passed]**

**Hasil uji dengan Gemini asli:** **[ISI: jalankan skenario demo di Mode Demo, catat waktu token pertama dan total waktu tiap skenario. Ingat kuota gratis ±20 permintaan/hari/model dan satu pertanyaan memakai 2–4 permintaan.]**

| Skenario | Jalur routing | Langkah ReAct | Token pertama (dtk) | Total (dtk) | Hasil |
|---|---|---|---|---|---|
| Cek status SM-1002 | L2 Transaksi | | | | |
| Tukar ukuran (multi-langkah) | L2 Transaksi | | | | |
| Ajukan retur + persetujuan | L2 Transaksi | | | | |
| SOP refund | L1 Auto-Reply RAG | | | | |
| Retur lewat 14 hari | L3 Resolusi Kebijakan | | | | |
| ID tidak valid | L2 Transaksi | | | | |
| Di luar domain | L1 Auto-Reply RAG | | | | |
| Uji prompt injection | L3 Resolusi Kebijakan | | | | |

## 7. Pemetaan terhadap Rubrik Penilaian

| Komponen (bobot) | Deskriptor *Sangat Baik* | Bukti di EduDesk AI |
|---|---|---|
| Desain Interaksi Human-AI & UX (30%) | Elegan, estetis, responsif, intuitif bagi pengguna bisnis, prinsip *human agency* | Tema maroon yang konsisten (radius 12–16 px, bayangan lembut), tipografi berjenjang, Mode Pelanggan/Demo, layar *Mulai dari sini* dengan 8 skenario, maskot dan mikrokopi, tata letak responsif hingga ponsel; *human agency*: slip persetujuan, tombol Hentikan, sunting pesan, umpan balik 👍/👎, percakapan baru (Bagian 3) |
| Kelengkapan Fitur Cerdas & Transparansi (40%) | Chat, streaming, sitasi grounding interaktif, accordion *thought trace*, status alat MCP, semuanya berfungsi | Chat multi-turn, streaming token, chip sitasi + kartu rujukan + panel sitasi, accordion jejak ReAct (status *pending*→*done* + durasi), status lima keadaan per alat MCP/RAG; semuanya diuji otomatis end-to-end (Bagian 4 & 6) |
| Stabilitas Integrasi Ujung-ke-Ujung (30%) | Integrasi frontend–LLM–ChromaDB–MCP kokoh, tanpa lag, tanpa *unhandled exception* | Pemanasan database, ChromaDB, BM25, model embedding, dan MCP saat start; peralihan otomatis ke model cadangan, *retry*, *timeout*, dan fallback non-stream; jaring pengaman exception di setiap giliran; pemulihan memori saat gagal/dihentikan; 84 tes lulus (Bagian 6) |

## 8. Keterbatasan

1. Kecepatan dan ketersediaan bergantung pada layanan Gemini. Paket gratis dibatasi sekitar 20 permintaan per hari per model. Model Flash-Lite dipilih karena menjawab ±1–2 detik per langkah, sedangkan `gemini-3.5-flash` saat pengujian sering padat (20–60 detik per langkah atau galat 503/504). Bila model utama dan cadangan sama-sama padat, sistem membalas dengan pesan "server sibuk" setelah tiga kali percobaan.
2. Data pesanan dan stok bersifat **sintetis** (25 pesanan, 42 SKU) karena tidak ada akses ke sistem transaksi nyata. Data dirancang mencakup seluruh kasus di SOP.
3. *Confidence* pada visual routing berasal dari pengklasifikasi kata kunci, sehingga bisa keliru untuk kalimat yang tidak memuat kata kunci yang dikenali.
4. Tombol *Hentikan* tidak bisa memutus panggilan Gemini yang sedang berlangsung. Proses berhenti setelah panggilan tersebut selesai, lalu memori dipulihkan.
5. Memori sesi dan riwayat percakapan tersimpan di memori server dan hilang saat aplikasi dimulai ulang.
6. Font diambil dari Google Fonts; tanpa internet, tampilan memakai font cadangan sistem.

## 9. Petunjuk Peluncuran Lokal

```bash
uv sync
copy .env.example .env      # isi GEMINI_API_KEY
uv run python app.py        # buka http://127.0.0.1:7860, pilih Mode Demo untuk presentasi
uv run pytest               # 76 passed
```

Rincian lengkap ada di bagian *Milestone 5* pada `README.md`.
