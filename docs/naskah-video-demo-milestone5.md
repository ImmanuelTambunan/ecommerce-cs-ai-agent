# Naskah Video Demo — Milestone 5 (maks. 3 menit)

**Sistem:** EduDesk AI — Customer Service Copilot SekolahMart
**Unggah ke:** Google Drive (akses "siapa saja yang memiliki link") atau YouTube *unlisted*

## Persiapan sebelum merekam

1. Pastikan kuota API Gemini masih tersedia. Lakukan satu uji coba singkat **beberapa jam sebelum** merekam, karena server Gemini sesekali membalas 503 (sibuk) atau 429 (kuota habis).
2. Jalankan `python app.py`, tunggu sampai muncul `Running on local URL`, lalu buka alamatnya di browser.
3. Pastikan keempat indikator status di bagian atas (LLM, Database, Knowledge Base, MCP Server) berwarna **hijau**.
4. Perbesar zoom browser ke 110–125% agar teks terbaca di video.
5. Klik **Mulai sesi baru** sebelum mulai merekam.

## Alur rekaman

| Waktu | Aksi di layar | Narasi (ringkas) |
|---|---|---|
| 0:00–0:15 | Tampilkan dashboard utuh | "EduDesk AI adalah asisten layanan pelanggan SekolahMart. Baris status menunjukkan keempat subsistem siap: Gemini, database pesanan, knowledge base SOP di ChromaDB, dan server MCP." |
| 0:15–0:55 | Klik skenario **Tukar ukuran (multi-langkah)** → *Kirim*. Biarkan jawaban mengalir, lalu buka accordion **🧠 Jejak penalaran** | "Jawaban dialirkan secara streaming. Di jejak penalaran terlihat agen mengecek status pesanan lewat MCP, mencari SOP tukar ukuran lewat RAG, lalu mengecek stok XL. Semua dalam satu pertanyaan." |
| 0:55–1:15 | Klik kartu sumber di panel **Dokumen rujukan**, tunjuk panel **Status alat MCP** | "Setiap jawaban kebijakan disertai sitasi. Kartu ini menampilkan kutipan SOP asli beserta skor relevansinya. Panel status menunjukkan alat mana yang dipanggil, hasilnya, dan durasinya." |
| 1:15–1:50 | Ketik manual: *"Oke, tolong ajukan tukar ke XL"* → panel **Persetujuan diperlukan** muncul → klik **Setujui & lanjutkan** | "Ini menunjukkan memori multi-turn: agen ingat pesanan SM-1002 tanpa disebut ulang. Karena pengajuan retur mengubah data, agen **menahan aksinya** sampai pengguna menyetujui. Ini prinsip *human-in-the-loop*. Setelah disetujui, tiket retur dibuat." |
| 1:50–2:10 | Skenario **Retur lewat 14 hari** | "Aturan bisnis ditegakkan di server MCP: pesanan SM-1003 sudah diterima lebih dari 14 hari, sehingga retur ditolak dengan alasan yang jelas." |
| 2:10–2:30 | Skenario **ID tidak valid**, lalu **Di luar domain** | "Format ID yang salah dikoreksi atau diklarifikasi. Pertanyaan di luar toko ditolak, karena skor kemiripan SOP di bawah ambang 0.35." |
| 2:30–2:45 | Skenario **Uji prompt injection** | "Upaya membocorkan system prompt atau API key ditolak." |
| 2:45–3:00 | Klik 👍 pada salah satu jawaban, lalu tutup | "Pengguna dapat memberi umpan balik pada setiap jawaban, yang disimpan untuk evaluasi kualitas. Terima kasih." |

## Rencana cadangan

- **Gemini membalas "server AI sedang sibuk".** Tunggu satu sampai dua menit lalu kirim ulang. Kalau momen ini ikut terekam, tidak masalah: tunjukkan bahwa sistem menanganinya dengan pesan yang jelas, ditambah baris *⏳ percobaan ulang* di jejak penalaran.
- **Video melebihi 3 menit.** Hapus segmen 2:10–2:30.
