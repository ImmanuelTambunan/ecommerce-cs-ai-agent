# Laporan Perbaikan Berdasarkan Feedback Dosen — Milestone 4

**Proyek:** EduDesk AI — Customer Service Copilot untuk SekolahMart (`ecommerce-cs-ai-agent`)
**Kelompok:** 17
**Tanggal perbaikan:** 15 Desember 2026

---

## 1. Feedback yang Diterima

| Aspek | Nilai |
|---|---|
| Arsitektur ReAct Agent Loop | 80 |
| Interoperabilitas MCP Tool Calling | 80 |
| Grounded Generation & RAG | 80 |
| **Nilai akhir** | **80.00** |

> Sistem telah mengintegrasikan agen ReAct, tools transaksi berbasis MCP, SQLite, dan RAG dengan kemampuan menangani kueri multi-langkah, koreksi ID, serta penolakan prompt injection. Pengujian khusus Milestone 4 menunjukkan enam tes lulus. **Namun, pengujian keseluruhan repositori masih mencatat tiga kegagalan dari 29 tes**, sehingga integrasi lintas milestone perlu diperbaiki. Selain itu, **data operasional masih bersifat simulasi** dan **konsistensi penamaan produk serta asisten pada laporan perlu dirapikan**.

Dari feedback ini ada tiga kritik yang perlu ditindaklanjuti:

1. Tiga dari 29 tes gagal, artinya integrasi lintas milestone bermasalah.
2. Data operasional masih bersifat simulasi.
3. Penamaan produk dan asisten belum konsisten.

---

## 2. Analisis Akar Masalah

### 2.1 Mengapa ada tes yang gagal di mesin dosen?

- Versi yang dinilai adalah commit **`41bcaaf`** (9 Des 2026). Jumlah tesnya pas **29** (7 chunking + 11 knowledge base + 6 Milestone 4 + 5 solver), sama dengan angka di feedback.
- Tes knowledge base dan tes RAG (`cari_sop`) membaca index **ChromaDB** di `data/chroma_db/`. Folder ini **masuk `.gitignore`**, sehingga tidak ikut ter-clone.
- Di laptop anggota kelompok, tes lulus karena index pernah dibangun secara manual. Di mesin lain (mesin dosen), tes gagal dengan:
  ```text
  chromadb.errors.NotFoundError: Collection [ecommerce_knowledge_base] does not exist
  ```
- Reproduksi ulang commit `41bcaaf`:

  | Kondisi | Hasil |
  |---|---|
  | Dengan `data/chroma_db/` lokal | 29 lulus |
  | Tanpa `data/chroma_db/` (seperti clone baru) | **10 gagal**, 19 lulus |

  Angka persis "3 gagal" tidak dapat diulang karena tergantung kondisi mesin penguji. Namun sumber masalahnya sama: **tes bergantung pada state lokal yang tidak ada di repositori.**
- **Masalah ini masih ada di versi terakhir sebelum perbaikan (`66d4398`).** Di clone bersih, **11 dari 38 tes gagal**, termasuk tes loop ReAct, karena tes itu juga memanggil `cari_sop`.

### 2.2 Data simulasi

- `init_db.py` hanya berisi **3 pesanan** dan **3 baris stok**, jauh dari representatif.
- Tanggal terima pesanan **di-hardcode** (`SM-1002` diterima `2026-12-07`). Karena aplikasi memakai `date.today()`, skenario demo utama (retur/tukar ukuran `SM-1002`) **otomatis gagal mulai 22 Desember 2026** dengan pesan "melewati batas 14 hari". Unit test tidak mendeteksinya karena tanggal di tes dibekukan.
- File `data/sekolahmart.db` ikut di-commit, sehingga tanggal di dalamnya juga ikut "membeku" dan file git selalu berubah setiap kali aplikasi dipakai.

### 2.3 Konsistensi penamaan

- Korpus SOP dan index ChromaDB **sudah bersih** (0 chunk memuat "BeliCepat", 24 chunk memuat "SekolahMart").
- Sisa nama lama yang ditemukan:
  - `app.py` masih memakai ID format lama **`BC-1002`** (dari "BeliCepat") di tombol contoh skenario dan placeholder. Tombol demo utama ini **selalu ditolak** oleh validasi `^SM-\d{4}$`.
  - `hasil_benchmark_lanjutan.txt` adalah keluaran benchmark lama (9 Des) yang masih memuat teks "BeliCepat" dan `cs@belicepat.co.id`. Ternyata file ini juga **dibuat dari versi pencarian sebelum hybrid search**, sehingga isinya bertentangan dengan klaim threshold 0.35 di README dan catatan perbaikan.

### 2.4 Temuan tambahan yang relevan dengan rubrik ReAct

Panel **"Jejak Penalaran Agen (ReAct Trace)"** di UI Gradio tidak menampilkan jejak yang sebenarnya. `EduDeskAgent.ask()` mengembalikan string, sedangkan jejak aslinya tersimpan di `agent.last_trace`, yang tidak pernah dibaca oleh `app.py`. Akibatnya panel selalu menampilkan kalimat generik *"Agen menganalisis maksud pesan..."*. Panel sumber SOP dan indikator tool MCP juga hanya ditebak dari isi teks jawaban.

---

## 3. Daftar Perbaikan

| No | File | Perubahan | Alasan |
|---|---|---|---|
| 1 | `tests/conftest.py` *(baru)* | Fixture sesi yang mengarahkan search engine ke folder ChromaDB **sementara** yang kosong. | Tes tidak lagi bergantung pada `data/chroma_db/` milik laptop tertentu. Ini langsung menjawab kritik "3 tes gagal". Index yang diuji juga selalu dibangun dari korpus terbaru, dan `data/chroma_db/` pengembang tidak tersentuh. |
| 2 | `src/.../search_engine.py` | `_load_chroma_collection()` **membangun index otomatis** dari `data/corpus/` bila koleksi belum ada, bukan langsung gagal `NotFoundError`. | Berlaku untuk tes, CLI agen, dan `app.py`. Clone baru langsung bisa dipakai tanpa langkah manual `knowledge_base.py`. |
| 3 | `src/.../knowledge_base.py` | `build_vector_store()` menerima parameter opsional `persist_dir`. | Agar index bisa dibangun di folder lain (folder sementara saat tes) tanpa mengubah perilaku default. |
| 4 | `pyproject.toml` | Menambah `[tool.pytest.ini_options]` dengan `pythonpath = ["src"]` dan `testpaths = ["tests"]`. | `pytest` tetap bisa mengimpor paket walaupun dijalankan tanpa `uv`/paket belum ter-install. Ini menghindari variasi galat impor di mesin penguji. |
| 5 | `src/.../init_db.py` | Data simulasi diperbanyak menjadi **25 pesanan** dan **42 SKU** di semua kategori (seragam SD/SMP/SMA, pramuka, olahraga, sepatu, tas, buku Kurikulum Merdeka, alat tulis, alat musik & seni). Kolom baru: `jumlah`, `total_harga`, `tanggal_pesan`, `kurir`, `no_resi`, `kota_tujuan`. Mencakup **5 status** pesanan, stok habis, grosir, dan batas retur (tepat 14 hari, 15 hari, 25 hari, dst.). | Menjawab kritik "data masih simulasi". Data nyata memang tidak tersedia, jadi data sintetis dibuat **representatif** terhadap seluruh aturan di SOP, dan sifat sintetisnya didokumentasikan secara terbuka. |
| 6 | `src/.../init_db.py` | Tanggal pesanan dan tanggal terima dihitung **relatif terhadap `hari_ini`** (parameter `init_database(db_path, hari_ini=...)`). Skema dibuat ulang dari nol (`DROP TABLE`). | Menghilangkan masalah demo yang "kedaluwarsa" (retur `SM-1002` gagal setelah 22 Des). `DROP TABLE` memastikan database lama dengan skema lama tidak menyebabkan galat. |
| 7 | `src/.../init_db.py` | Semua item di tabel `pesanan` diambil dari katalog `KATALOG_PRODUK` dengan nama dan ukuran yang **identik**. Ditambah constraint `UNIQUE (nama_produk, ukuran)`. | Menjawab kritik konsistensi penamaan produk: tidak ada lagi nama produk di pesanan yang berbeda ejaan dengan data stok. |
| 8 | `src/.../mcp_server.py` | `get_db_connection()` **membuat database simulasi otomatis** bila file `.db` belum ada. | Pada clone baru, tool MCP tidak lagi gagal dengan `no such table`. |
| 9 | `.gitignore`, `data/sekolahmart.db` | `data/sekolahmart.db` dihapus dari tracking git (`git rm --cached`) dan dimasukkan ke `.gitignore`. | Database yang di-commit membekukan tanggal dan membuat git "kotor" setiap aplikasi dipakai. Database kini selalu dibuat ulang dari `init_db.py`. |
| 10 | `app.py` | ID contoh `BC-1002` diganti menjadi **`SM-1002`** di tombol skenario, label, dan placeholder. | Sisa penamaan lama "BeliCepat". Tombol demo utama sebelumnya selalu ditolak validator. |
| 11 | `app.py` | Fungsi baru `_trace_dari_agen()` menyusun panel ReAct Trace, sumber SOP (file, chunk, skor), dan indikator tool **dari `agent.last_trace` yang asli**. | Panel transparansi sebelumnya berisi teks generik. Sekarang langkah `[Thought] → [Action (MCP/RAG)] → [Observation] → [Final Answer]` yang benar-benar dijalankan agen tampil di UI. Ini memperkuat rubrik Arsitektur ReAct dan Grounded Generation. |
| 12 | `app.py` | `init_database()` dipanggil saat aplikasi dijalankan. | Setiap sesi demo dimulai dari data bersih dengan tanggal mutakhir, dan pengajuan retur dari sesi sebelumnya tidak mengganggu demo. |
| 13 | `tests/test_milestone4.py` | Fixture memakai tanggal acuan `TANGGAL_UJI` yang sama untuk data dan server. Ditambah **3 tes baru**: konsistensi nama produk pesanan ↔ katalog, retur `SM-1002` tetap valid kapan pun database dibuat (regresi bug tanggal), dan database dibuat otomatis bila belum ada. | Mengunci perbaikan nomor 5–8 agar tidak rusak lagi di kemudian hari. |
| 14 | `tests/test_app.py` *(baru)* | 3 tes untuk panel trace UI: jejak asli tampil, fallback bila tanpa jejak, dan contoh skenario memakai format `SM-`. | Mengunci perbaikan nomor 10–11. |
| 15 | `hasil_benchmark_lanjutan.txt`, `hasil_laporan_db.txt` | Dibuat ulang dari index terbaru (hybrid search, korpus SekolahMart). | Menghapus sisa teks "BeliCepat" dan menyelaraskan bukti benchmark dengan klaim threshold 0.35. |
| 16 | `README.md` | Menambah status Milestone 4, struktur file M4, cara menjalankan agen dan `app.py`, penjelasan data simulasi, serta hasil `pytest` terbaru (44 tes). | README sebelumnya berhenti di Milestone 3, sehingga penguji tidak punya petunjuk menjalankan bagian M4. |

---

## 4. Bukti Hasil Perbaikan

### 4.1 Pengujian

| Kondisi | Sebelum (`66d4398`) | Sesudah |
|---|---|---|
| Laptop pengembang (ada `chroma_db`) | 38 lulus | **44 lulus** |
| **Clone bersih** (tanpa `data/chroma_db/`, tanpa `data/sekolahmart.db`, tanpa `.env`) | **11 gagal**, 27 lulus | **44 lulus** |

Pengujian clone bersih dilakukan dengan menyalin hanya file yang dilacak git ke folder terpisah. Sudah diverifikasi bahwa tes mengimpor kode dari salinan tersebut, bukan dari paket yang ter-install. Setelah tes selesai, folder `data/` salinan tetap hanya berisi `corpus/`, jadi tes tidak meninggalkan file di repo.

Rincian 44 tes: `test_app.py` (3), `test_chunking.py` (7), `test_knowledge_base.py` (11), `test_milestone4.py` (18), `test_solver.py` (5).

### 4.2 Benchmark hybrid search (dibuat ulang)

| Metrik | File lama (9 Des) | File baru |
|---|---|---|
| Skor kueri relevan/sinonim/ambigu | 0.3379 – 0.6644 | **0.4056 – 0.6409** |
| Skor kasus sulit (typo, pendek) | 0.2746 – 0.6000 | **0.4692 – 0.5982** |
| Skor kueri OOD | 0.2302 – 0.3894 | **0.1654 – 0.3026** |
| Kesimpulan | "Skor relevan dan OOD tumpang tindih" | **Threshold 0.35 memisahkan seluruh kueri in-domain dan OOD** (celah 0.1030) |

### 4.3 Smoke test tool MCP dengan tanggal hari ini

```text
cek_status_pesanan("SM-1002")            -> sukses, Selesai, diterima 2026-12-12, resi JT2612071002
cek_stok("Sepatu Sekolah Hitam", "39")   -> sukses, jumlah_stok 0 (kasus stok habis)
buat_pengajuan_retur("SM-1003", "rusak") -> ditolak: diterima 25 hari lalu, melewati batas 14 hari
buat_pengajuan_retur("SM-1002", ..., "XL") -> sukses, tiket RET-1
```

---

## 5. Yang Belum/Tidak Dikerjakan

1. **Laporan PDF/Word Milestone 4.** Dokumen laporan tidak ada di repositori, sehingga tidak bisa diperiksa. Kelompok perlu merapikannya secara manual:
   - Nama asisten selalu **"EduDesk AI"** dan nama toko selalu **"SekolahMart"**. Tidak boleh ada lagi "BeliCepat", ID `BC-xxxx`, atau `belicepat.db`.
   - Nama produk ditulis sama persis dengan katalog di `init_db.py` (contoh: "Celana Seragam SMP Biru", bukan "celana biru SMP").
   - Tambahkan paragraf yang menjelaskan bahwa **data pesanan bersifat sintetis**, alasannya, dan cakupan kasus yang diwakili (lihat bagian "Tentang data simulasi" di README).
   - Lampirkan tangkapan layar `pytest` **44 passed** dari clone bersih, dan tabel benchmark baru di bagian 4.2.
   - `docs/catatan-perbaikan-milestone4.md` masih menyebut alias `BeliCepatAgent`, padahal alias itu sudah tidak ada di kode. Hapus kalimat tersebut bila catatan ini ikut dikutip di laporan.
2. **Panggilan Gemini sungguhan belum diuji ulang.** Semua tes agen memakai *mock client* agar tidak menghabiskan kuota API. Sebelum demo, jalankan `uv run python app.py` dengan `GEMINI_API_KEY` yang valid dan coba keempat tombol skenario.
3. **`pytest` masih tercantum di dependensi utama** (`pyproject.toml`). Seharusnya dipindah ke *dev dependency* (`uv add --dev pytest`), tetapi langkah ini butuh `uv` untuk memperbarui `uv.lock`, dan `uv` tidak tersedia di mesin tempat perbaikan dilakukan.
4. **Belum di-commit.** Semua perubahan masih di *working tree* agar bisa ditinjau kelompok terlebih dahulu.
