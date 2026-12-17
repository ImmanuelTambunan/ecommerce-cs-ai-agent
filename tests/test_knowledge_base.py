"""
test_knowledge_base.py
----------------------
Unit test untuk memvalidasi:
1. Keberadaan korpus dokumen dan database vektor persisten ChromaDB.
2. Kelengkapan metadata untuk hybrid search (doc_id, judul, kategori, dll).
3. Fungsionalitas embedding dan temu balik hybrid (Dense + BM25 + Normalisasi).
4. Evaluasi Kueri Relevan, Sinonim, Ambigu, Typo/Singkatan, dan Metadata Filter.
5. Presisi Penolakan Kueri Out-of-Domain (OOD Filtering, jauh maupun dekat).
"""

from edudesk_ai_sekolahmart.knowledge_base import _read_documents
from edudesk_ai_sekolahmart.search_engine import (
    _load_chroma_collection,
    embed_query,
    search,
)


def test_corpus_dokumen_memadai():
    """Memastikan minimal 10-15 dokumen korpus tersedia di data/corpus."""
    docs = _read_documents()
    assert len(docs) >= 10, f"Jumlah dokumen korpus ({len(docs)}) kurang dari syarat minimal 10 dokumen."


def test_chromadb_persisten_terisi_dan_bermetadata_lengkap():
    """Memastikan database ChromaDB persisten terisi dengan metadata hybrid search."""
    collection = _load_chroma_collection()
    count = collection.count()
    assert count >= 30, f"Jumlah chunk terindeks ({count}) terlalu sedikit untuk 10+ dokumen."

    sample = collection.get(limit=1, include=["metadatas"])["metadatas"][0]
    for field in ("doc_id", "judul", "kategori", "chunk_index", "source_file", "text"):
        assert field in sample, f"Metadata '{field}' wajib tersedia untuk hybrid search."


def test_embed_query_berhasil():
    """Memastikan fungsi embed_query menghasilkan vektor dense dengan dimensi 384 (MiniLM-L12)."""
    vec = embed_query("tes embedding kueri")
    assert isinstance(vec, list)
    assert len(vec) == 384


def test_kueri_relevan_langsung():
    """Kueri relevan langsung harus diterima dan mengembalikan dokumen target dengan skor tinggi."""
    query = "Bagaimana prosedur dan syarat pengajuan refund dana?"
    results = search(query, top_k=3, similarity_threshold=0.35)
    assert len(results) > 0, "Kueri relevan seharusnya diterima oleh sistem."
    top_doc_ids = [r["metadata"]["doc_id"] for r in results]
    assert "sop_refund" in top_doc_ids
    assert results[0]["similarity"] >= 0.40


def test_kueri_sinonim_percakapan():
    """Kueri sinonim/bahasa sehari-hari harus berhasil menarik dokumen target."""
    query = "Baju seragam yang kemarin sampai kekecilan, apakah bisa ditukar ukurannya?"
    results = search(query, top_k=3, similarity_threshold=0.35)
    assert len(results) > 0, "Kueri sinonim percakapan seharusnya berhasil ditarik."
    assert results[0]["metadata"]["doc_id"] == "sop_tukar_ukuran"
    assert results[0]["similarity"] >= 0.35

    res_grosir = search("Mau beli pulpen 500 buah buat dijual lagi", top_k=3, similarity_threshold=0.35)
    assert len(res_grosir) > 0
    assert res_grosir[0]["metadata"]["doc_id"] == "kebijakan_grosir"


def test_kueri_typo_dan_singkatan_chat():
    """Kueri dengan singkatan chat dan typo harus dinormalisasi dan menarik dokumen tepat."""
    res_rusak = search("brg sy rusak pas smpai, bs dikembalikan ga?", top_k=3, similarity_threshold=0.35)
    assert len(res_rusak) > 0
    assert res_rusak[0]["metadata"]["doc_id"] in {"kebijakan_garansi", "kebijakan_keluhan", "sop_refund"}

    res_seragam = search("sragam kekcilan bsa tuker ukuran?", top_k=3, similarity_threshold=0.35)
    assert len(res_seragam) > 0
    assert res_seragam[0]["metadata"]["doc_id"] == "sop_tukar_ukuran"


def test_kueri_ambigu_multitopik():
    """Kueri ambigu harus diterima dan mengarahkan ke kebijakan keluhan / penanganan terkait."""
    query = "Pesanan saya bermasalah, bagaimana solusinya?"
    results = search(query, top_k=3, similarity_threshold=0.35)
    assert len(results) > 0
    assert results[0]["metadata"]["doc_id"] in {"kebijakan_keluhan", "sop_barang_kurang", "sop_pengiriman"}


def test_hybrid_search_filter_kategori():
    """Hybrid search dengan filter metadata kategori hanya mengembalikan dokumen kategori tersebut."""
    results = search("syarat penukaran barang", top_k=3, similarity_threshold=0.35, kategori="Retur dan Refund")
    assert len(results) > 0
    assert all(r["metadata"]["kategori"] == "Retur dan Refund" for r in results)


def test_kueri_out_of_domain_ditolak_kuliner():
    """Kueri tentang resep makanan di luar domain bisnis harus ditolak (OOD rejection)."""
    query = "Bagaimana resep dan takaran membuat kue bolu pandan yang empuk?"
    results = search(query, top_k=3, similarity_threshold=0.35)
    assert len(results) == 0, f"Kueri OOD kuliner harus ditolak, namun mengembalikan: {results}"


def test_kueri_out_of_domain_ditolak_tanaman():
    """Kueri tentang perawatan tanaman hias di luar domain bisnis harus ditolak (OOD rejection)."""
    query = "Bagaimana cara merawat tanaman hias monstera agar daunnya lebat?"
    results = search(query, top_k=3, similarity_threshold=0.35)
    assert len(results) == 0, f"Kueri OOD tanaman harus ditolak, namun mengembalikan: {results}"


def test_kueri_out_of_domain_dekat_ditolak():
    """Kueri OOD yang dekat dengan kata sekolah/kuliah tetap harus ditolak."""
    query = "Bagaimana cara mengurus beasiswa kuliah?"
    results = search(query, top_k=3, similarity_threshold=0.35)
    assert len(results) == 0, f"Kueri OOD dekat harus ditolak, namun mengembalikan: {results}"