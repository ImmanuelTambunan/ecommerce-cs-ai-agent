"""
knowledge_base.py
-----------------
Modul untuk membangun **persistent** vector store (ChromaDB) dari dokumen
SOP/FAQ bisnis ritel perlengkapan sekolah.

Alur kerja:
1. Membaca semua file .txt / .md di folder ``data/corpus/``.
2. Memotong (chunk) tiap dokumen menggunakan pemotong kata utuh (word-aware)
   dan menyisipkan konteks judul + kategori pada setiap chunk (*contextual chunking*).
3. Meng-embed tiap chunk dengan model Sentence-Transformers
   ``paraphrase-multilingual-MiniLM-L12-v2`` (vektor ternormalisasi L2).
4. Menyimpan chunk + embedding + metadata lengkap ke ChromaDB **persisten**
   di folder ``data/chroma_db/`` untuk mendukung hybrid search.
"""

import pathlib
from typing import List, Tuple

# Impor pemotong teks berbasis kata utuh
try:
    from edudesk_ai_sekolahmart.chunking import chunk_text_word_aware
except ImportError:
    from chunking import chunk_text_word_aware

# ---------- Konfigurasi ------------------------------------------------------
DATA_ROOT = pathlib.Path(__file__).resolve().parents[2] / "data"
CORPUS_DIR = DATA_ROOT / "corpus"
CHROMA_DB_DIR = DATA_ROOT / "chroma_db"

UKURAN_CHUNK = 500
OVERLAP_CHUNK = 50   # 10% dari ukuran chunk

COLLECTION_NAME = "ecommerce_knowledge_base"
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Kamus Kategori berdasarkan nama dokumen
KATEGORI = {
    "faq_umum": "Umum",
    "kebijakan_garansi": "Produk Bermasalah",
    "kebijakan_grosir": "Transaksi",
    "kebijakan_keluhan": "Layanan",
    "kebijakan_privasi": "Akun dan Data",
    "kebijakan_promo": "Pembayaran dan Promo",
    "panduan_lacak_pesanan": "Pengiriman",
    "panduan_pembayaran": "Pembayaran dan Promo",
    "sla_layanan": "Layanan",
    "sop_barang_kurang": "Produk Bermasalah",
    "sop_pengiriman": "Pengiriman",
    "sop_refund": "Retur dan Refund",
    "sop_retur_seni": "Retur dan Refund",
    "sop_tukar_ukuran": "Retur dan Refund",
}


# ---------- Helper functions -------------------------------------------------

def _read_documents() -> List[Tuple[str, str]]:
    """Baca semua file .txt dan .md di ``data/corpus/``."""
    documents: List[Tuple[str, str]] = []
    for ext in ("*.txt", "*.md"):
        for path in sorted(CORPUS_DIR.rglob(ext)):
            with open(path, "r", encoding="utf-8") as f:
                documents.append((path.stem, f.read()))
    return documents


def _extract_title(raw_text: str, fallback_stem: str) -> str:
    """Ambil baris judul pertama yang bermakna dari dokumen SOP."""
    for line in raw_text.splitlines():
        clean = line.strip().strip("=").strip("-").strip()
        if clean:
            return clean
    return fallback_stem.replace("_", " ").title()


# ---------- Fungsi utama -----------------------------------------------------

def build_vector_store(persist_dir: pathlib.Path | None = None) -> None:
    """Buat (atau refresh) koleksi ChromaDB persisten dari korpus dokumen.

    ``persist_dir`` opsional: bila diisi, index disimpan di folder tersebut
    (dipakai pengujian agar index dibangun ulang di folder sementara).
    """
    from sentence_transformers import SentenceTransformer
    import chromadb

    target_dir = pathlib.Path(persist_dir) if persist_dir else CHROMA_DB_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    model = SentenceTransformer(EMBEDDING_MODEL)
    client = chromadb.PersistentClient(path=str(target_dir))

    existing = [c.name for c in client.list_collections()]
    if COLLECTION_NAME in existing:
        client.delete_collection(name=COLLECTION_NAME)
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    documents = _read_documents()
    if not documents:
        print("[PERINGATAN] Tidak ada dokumen ditemukan di", CORPUS_DIR)
        return

    total_chunks = 0
    for berkas_stem, raw in documents:
        potongan_list = chunk_text_word_aware(raw, UKURAN_CHUNK, OVERLAP_CHUNK)
        if not potongan_list:
            continue

        judul = _extract_title(raw, berkas_stem)
        kategori = KATEGORI.get(berkas_stem, "Umum")

        # Contextual chunking: sisipkan konteks dokumen + kategori agar chunk
        # bagian tengah tetap mempertahankan topik utamanya saat di-embed.
        contextual_chunks = [
            f"[{judul} | Kategori: {kategori}] {potongan}"
            for potongan in potongan_list
        ]

        embeddings = model.encode(contextual_chunks, normalize_embeddings=True).tolist()

        ids = [f"{berkas_stem}_chunk_{i}" for i in range(len(potongan_list))]
        metadatas = [
            {
                "doc_id": berkas_stem,
                "judul": judul,
                "kategori": kategori,
                "chunk_index": i,
                "source_file": f"{berkas_stem}.txt",
                "text": potongan_list[i],
            }
            for i in range(len(potongan_list))
        ]

        collection.add(
            documents=contextual_chunks,
            embeddings=embeddings,
            ids=ids,
            metadatas=metadatas,
        )
        total_chunks += len(potongan_list)

    print(f"[OK] Vector store berhasil dibangun: {total_chunks} chunk dari {len(documents)} dokumen.")
    print(f"     Disimpan di: {target_dir}")


if __name__ == "__main__":
    build_vector_store()
