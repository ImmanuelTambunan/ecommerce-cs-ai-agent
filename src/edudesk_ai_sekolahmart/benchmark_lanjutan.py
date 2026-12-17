"""
benchmark_lanjutan.py - Benchmark yang lebih lengkap + penentuan threshold dari data.

Melengkapi benchmark.py milik Milestone 3. Menguji kueri bertipe: relevan,
sinonim, ambigu, typo, pendek, dan out-of-domain (jauh maupun dekat) dengan
pipeline hybrid search (Dense Cosine + BM25 + Query Normalization), lalu
mengevaluasi beberapa nilai threshold untuk menentukan batas OOD optimal.
"""

from pathlib import Path

try:
    from edudesk_ai_sekolahmart.search_engine import _load_chroma_collection, search
except ImportError:
    from search_engine import _load_chroma_collection, search

REPO = Path(__file__).resolve().parents[2]
DB_PATH = REPO / "data" / "chroma_db"
THRESHOLD_SAAT_INI = 0.35

# (id, jenis, kueri, dokumen yang diharapkan; None bila harus ditolak)
KUERI = [
    ("Q01", "relevan",    "Bagaimana cara mengajukan refund?", {"sop_refund", "faq_umum"}),
    ("Q02", "sinonim",    "Baju seragam kekecilan, bisa ditukar?", {"sop_tukar_ukuran"}),
    ("Q03", "sinonim",    "Paket belum nyampe padahal sudah seminggu", {"sop_pengiriman", "panduan_lacak_pesanan"}),
    ("Q04", "sinonim",    "Mau beli pulpen 500 buah buat dijual lagi", {"kebijakan_grosir"}),
    ("Q05", "ambigu",     "Pesanan saya bermasalah, bagaimana solusinya?",
        {"kebijakan_keluhan", "sop_barang_kurang", "sop_pengiriman", "sop_refund", "faq_umum"}),
    ("Q06", "typo",       "brg sy rusak pas smpai, bs dikembalikan ga?",
        {"kebijakan_garansi", "kebijakan_keluhan", "sop_refund"}),
    ("Q07", "typo",       "sragam kekcilan bsa tuker ukuran?", {"sop_tukar_ukuran"}),
    ("Q08", "pendek",     "refund", {"sop_refund"}),
    ("Q09", "pendek",     "ongkir", {"faq_umum", "sop_pengiriman", "sop_refund", "sop_tukar_ukuran"}),
    ("Q10", "ood_jauh",   "Bagaimana cara membuat kue bolu pandan yang empuk?", None),
    ("Q11", "ood_jauh",   "Siapa presiden pertama Indonesia?", None),
    ("Q12", "ood_dekat",  "Rekomendasi laptop gaming terbaik untuk kuliah", None),
    ("Q13", "ood_dekat",  "Berapa harga emas hari ini?", None),
    ("Q14", "ood_dekat",  "Bagaimana cara mengurus beasiswa kuliah?", None),
]

KUNCI_NAMA = ("doc_id", "nama_dokumen", "source_file", "source", "sumber", "dokumen", "doc", "filename")


def nama_dokumen(meta):
    """Ambil nama dokumen dari metadata, apa pun nama field yang dipakai."""
    for kunci in KUNCI_NAMA:
        if kunci in meta:
            return str(meta[kunci]).replace(".txt", "")
    return str(meta)


def main():
    koleksi = _load_chroma_collection()
    print(f"Koleksi: {koleksi.name} | jumlah chunk: {koleksi.count()}")

    baris = []
    print(f"\n{'ID':<4} {'Jenis':<10} {'Skor':>6} {'Status':<8} {'Dok. Teratas':<24} {'Sesuai':<6}")
    print("-" * 66)
    for qid, jenis, kueri, benar in KUERI:
        hasil = search(kueri, top_k=3, similarity_threshold=0.0, use_hybrid=True)
        teratas = nama_dokumen(hasil[0]["metadata"]) if hasil else "None"
        skor = hasil[0]["similarity"] if hasil else 0.0
        diterima = skor >= THRESHOLD_SAAT_INI
        if benar is None:                    # harus ditolak
            sesuai = not diterima
        else:                                # harus diterima dan dokumennya tepat
            sesuai = diterima and teratas in benar
        baris.append((qid, jenis, skor, benar is None, sesuai))
        print(f"{qid:<4} {jenis:<10} {skor:>6.4f} {'DITERIMA' if diterima else 'DITOLAK':<8} "
              f"{teratas:<24} {'YA' if sesuai else 'TIDAK':<6}")

    # ---- Menentukan threshold dari data ----
    skor_relevan = [s for _, j, s, ood, _ in baris if not ood and j not in ("typo", "pendek")]
    skor_sulit = [s for _, j, s, ood, _ in baris if not ood and j in ("typo", "pendek")]
    skor_ood = [s for _, _, s, ood, _ in baris if ood]
    print(f"\nSkor kueri relevan/sinonim/ambigu : {min(skor_relevan):.4f} - {max(skor_relevan):.4f}")
    print(f"Skor kasus sulit (typo, pendek)    : {min(skor_sulit):.4f} - {max(skor_sulit):.4f}")
    print(f"Skor kueri OOD                     : {min(skor_ood):.4f} - {max(skor_ood):.4f}")
    semua_in_domain = skor_relevan + skor_sulit
    celah = min(semua_in_domain) - max(skor_ood)
    if celah > 0:
        print(f"Celah seluruh in-domain vs OOD = {celah:.4f}. Titik tengah {max(skor_ood) + celah / 2:.4f} "
              f"memisahkan seluruh kueri relevan/typo/pendek dari OOD.")
    else:
        print("PERINGATAN: sebagian skor relevan/sulit dan OOD saling tumpang tindih.")

    print(f"\n{'Threshold':>10} {'Relevan diterima':>18} {'Sulit diterima':>16} {'OOD ditolak':>13}")
    print("-" * 61)
    for t in [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]:
        rel = sum(x >= t for x in skor_relevan)
        sul = sum(x >= t for x in skor_sulit)
        ood = sum(x < t for x in skor_ood)
        print(f"{t:>10.2f} {rel:>11}/{len(skor_relevan):<6} {sul:>9}/{len(skor_sulit):<6} {ood:>7}/{len(skor_ood)}")

    # ---- Cek metadata untuk hybrid search ----
    contoh = koleksi.get(limit=1, include=["metadatas"])["metadatas"][0]
    print(f"\nField metadata yang tersimpan: {sorted(contoh.keys())}")
    if "kategori" in contoh:
        kat = "Retur dan Refund"
        hasil_kat = search("syarat penukaran barang", top_k=2, similarity_threshold=0.0, kategori=kat)
        print(f"Hybrid search (filter kategori='{kat}') berhasil: {len(hasil_kat)} hasil "
              f"(top: {nama_dokumen(hasil_kat[0]['metadata']) if hasil_kat else 'None'}).")
    else:
        print("Field 'kategori' belum ada. Jalankan knowledge_base.py untuk membangun ulang DB.")


if __name__ == "__main__":
    main()
