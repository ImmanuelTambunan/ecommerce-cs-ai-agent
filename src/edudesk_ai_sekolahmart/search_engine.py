"""
search_engine.py
----------------
Modul pencarian semantik dan hybrid search (Dense Cosine Similarity + BM25
Lexical Scoring + Metadata Filtering) menggunakan koleksi ChromaDB persisten
yang dibuat oleh ``knowledge_base.py``.

Fitur utama:
1. Pra-pemrosesan kueri (normalisasi singkatan chat, koreksi typo berbasis
   kosakata korpus, dan ekspansi sinonim domain).
2. Hybrid Search: menggabungkan kemiripan semantik vektor padat (ChromaDB)
   dengan skor BM25 leksikal yang dinormalisasi terhadap cakupan kata kueri.
3. Metadata filtering (``kategori``) untuk hybrid search terarah.
4. Out-of-Domain (OOD) filtering berbasis ``similarity_threshold``.
"""

from collections import Counter
import math
import pathlib
from typing import Any, Dict, List, Optional

try:
    from edudesk_ai_sekolahmart.query_processing import (
        STOPWORDS,
        build_corpus_vocabulary,
        normalize_query,
        tokenize_clean,
    )
except ImportError:
    from query_processing import (
        STOPWORDS,
        build_corpus_vocabulary,
        normalize_query,
        tokenize_clean,
    )

# ---------- Konfigurasi (harus sama dengan knowledge_base.py) ----------------
DATA_ROOT = pathlib.Path(__file__).resolve().parents[2] / "data"
CHROMA_DB_DIR = DATA_ROOT / "chroma_db"
COLLECTION_NAME = "ecommerce_knowledge_base"
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# ---------- Lazy loaders & cache ---------------------------------------------
_MODEL_CACHE = None
_COLLECTION_CACHE = None
_BM25_CACHE = None


def reset_cache() -> None:
    """Mengosongkan cache koleksi dan indeks BM25 (berguna setelah rebuild DB)."""
    global _COLLECTION_CACHE, _BM25_CACHE
    _COLLECTION_CACHE = None
    _BM25_CACHE = None


def _load_embeddings_model():
    global _MODEL_CACHE
    if _MODEL_CACHE is None:
        from sentence_transformers import SentenceTransformer
        _MODEL_CACHE = SentenceTransformer(EMBEDDING_MODEL)
    return _MODEL_CACHE


def _load_chroma_collection():
    """Memuat koleksi ChromaDB; membangunnya otomatis bila belum ada.

    Folder ``data/chroma_db/`` tidak ikut di-commit (.gitignore), sehingga pada
    hasil clone baru koleksi belum tersedia. Daripada gagal dengan
    ``NotFoundError``, index dibangun sekali dari ``data/corpus/``.
    """
    global _COLLECTION_CACHE
    if _COLLECTION_CACHE is None:
        import chromadb
        client = chromadb.PersistentClient(path=str(CHROMA_DB_DIR))
        nama_koleksi = {getattr(c, "name", c) for c in client.list_collections()}
        if COLLECTION_NAME not in nama_koleksi:
            try:
                from edudesk_ai_sekolahmart.knowledge_base import build_vector_store
            except ImportError:
                from knowledge_base import build_vector_store
            print(f"[INFO] Koleksi '{COLLECTION_NAME}' belum ada, membangun index di {CHROMA_DB_DIR} ...")
            build_vector_store(CHROMA_DB_DIR)
        _COLLECTION_CACHE = client.get_collection(name=COLLECTION_NAME)
    return _COLLECTION_CACHE


def _load_bm25_index() -> Dict[str, Any]:
    """Membangun indeks BM25 dan kosakata korpus dari seluruh chunk di ChromaDB."""
    global _BM25_CACHE
    if _BM25_CACHE is not None:
        return _BM25_CACHE

    collection = _load_chroma_collection()
    data = collection.get(include=["documents"])
    ids = data["ids"]
    docs = data["documents"]

    tokenized_docs: Dict[str, List[str]] = {}
    doc_freq: Counter = Counter()
    total_len = 0

    for doc_id, text in zip(ids, docs):
        tokens = [t for t in tokenize_clean(text) if t not in STOPWORDS]
        tokenized_docs[doc_id] = tokens
        total_len += len(tokens)
        for tok in set(tokens):
            doc_freq[tok] += 1

    num_docs = max(1, len(docs))
    avg_dl = total_len / num_docs
    idf = {
        term: math.log((num_docs - df + 0.5) / (df + 0.5) + 1.0)
        for term, df in doc_freq.items()
    }
    vocab = build_corpus_vocabulary(docs)

    _BM25_CACHE = {
        "tokenized_docs": tokenized_docs,
        "idf": idf,
        "avg_dl": max(1.0, avg_dl),
        "vocab": vocab,
    }
    return _BM25_CACHE


def _compute_bm25_score(query_tokens: List[str], doc_id: str, bm25_index: Dict[str, Any]) -> float:
    """Menghitung skor BM25 ternormalisasi (0..1) berbobot cakupan kata kueri."""
    content_terms = list(dict.fromkeys(t for t in query_tokens if t not in STOPWORDS))
    if not content_terms:
        return 0.0

    doc_tokens = bm25_index["tokenized_docs"].get(doc_id, [])
    if not doc_tokens:
        return 0.0

    tf_map = Counter(doc_tokens)
    doc_len = len(doc_tokens)
    avg_dl = bm25_index["avg_dl"]
    idf_map = bm25_index["idf"]

    k1 = 1.5
    b = 0.75
    raw_bm25 = 0.0
    matched_terms = 0

    for term in content_terms:
        tf = tf_map.get(term, 0)
        if tf == 0:
            continue
        matched_terms += 1
        idf = idf_map.get(term, 0.0)
        denom = tf + k1 * (1.0 - b + b * (doc_len / avg_dl))
        raw_bm25 += idf * ((tf * (k1 + 1.0)) / denom)

    if matched_terms == 0:
        return 0.0

    coverage = matched_terms / len(content_terms)
    saturated = raw_bm25 / (raw_bm25 + 4.0)
    return min(1.0, saturated * coverage)


# ---------- Fungsi publik ----------------------------------------------------

def embed_query(query: str, preprocess: bool = False) -> List[float]:
    """Kembalikan vektor embedding ternormalisasi untuk *query*."""
    text = query
    if preprocess:
        vocab = _load_bm25_index()["vocab"]
        text = normalize_query(query, vocab=vocab, expand_synonyms=True)
    model = _load_embeddings_model()
    return model.encode([text], normalize_embeddings=True)[0].tolist()


def search(
    query: str,
    top_k: int = 5,
    similarity_threshold: float = 0.35,
    kategori: Optional[str] = None,
    use_hybrid: bool = True,
) -> List[Dict[str, Any]]:
    """Lakukan pencarian hybrid/semantik terhadap vector store persisten.

    Parameters
    ----------
    query : str
        Query teks dari pengguna/pelanggan.
    top_k : int, default 5
        Jumlah hasil teratas yang dikembalikan.
    similarity_threshold : float, default 0.35
        Batas minimum skor kemiripan agar hasil dianggap relevan (OOD filter).
    kategori : Optional[str], default None
        Filter metadata kategori dokumen untuk hybrid search terarah.
    use_hybrid : bool, default True
        Jika True, menggabungkan Dense Cosine Similarity dan BM25.
        Kueri pendek (<=3 kata konten) memakai bobot BM25 lebih tinggi.
    """
    collection = _load_chroma_collection()
    total_chunks = collection.count()
    if total_chunks == 0:
        return []

    bm25_index = _load_bm25_index()
    processed_query = normalize_query(query, vocab=bm25_index["vocab"], expand_synonyms=True)

    model = _load_embeddings_model()
    query_vec = model.encode([processed_query], normalize_embeddings=True)[0].tolist()

    # Ambil kandidat lebih luas agar BM25 dapat me-rerank kandidat yang relevan
    n_candidates = min(max(top_k * 5, 20), total_chunks)
    query_kwargs: Dict[str, Any] = {
        "query_embeddings": [query_vec],
        "n_results": n_candidates,
        "include": ["documents", "metadatas", "distances"],
    }
    if kategori:
        query_kwargs["where"] = {"kategori": kategori}

    results = collection.query(**query_kwargs)
    if not results["ids"] or not results["ids"][0]:
        return []

    query_tokens = tokenize_clean(processed_query)
    output: List[Dict[str, Any]] = []

    for idx, dist in enumerate(results["distances"][0]):
        chunk_id = results["ids"][0][idx]
        dense_score = max(0.0, 1.0 - dist)
        bm25_score = _compute_bm25_score(query_tokens, chunk_id, bm25_index)

        if use_hybrid:
            # Kueri pendek/typo lebih terbantu BM25
            n_content = len([t for t in query_tokens if t not in STOPWORDS])
            if n_content <= 3:
                final_score = 0.55 * dense_score + 0.45 * bm25_score
            else:
                final_score = 0.70 * dense_score + 0.30 * bm25_score
        else:
            final_score = dense_score

        if final_score < similarity_threshold:
            continue

        meta = results["metadatas"][0][idx]
        clean_text = meta.get("text", results["documents"][0][idx])
        output.append(
            {
                "id": chunk_id,
                "text": clean_text,
                "document": results["documents"][0][idx],
                "metadata": meta,
                "dense_score": round(dense_score, 4),
                "bm25_score": round(bm25_score, 4),
                "similarity": round(final_score, 4),
                "normalized_query": processed_query,
            }
        )

    output.sort(key=lambda x: x["similarity"], reverse=True)
    return output[:top_k]


# ---------- Demo CLI ---------------------------------------------------------

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print('Usage: uv run src/edudesk_ai_sekolahmart/search_engine.py "query anda"')
        sys.exit(1)

    query = " ".join(sys.argv[1:])
    print(f'\n[SEARCH] Query: "{query}"\n')

    hits = search(query)

    if not hits:
        print("[X] Tidak ada hasil relevan (semua di bawah similarity threshold).")
        print("    Query ini kemungkinan out-of-domain (OOD).")
    else:
        print(f"Ditemukan {len(hits)} hasil (normalized: \"{hits[0]['normalized_query']}\"):\n")
        for i, hit in enumerate(hits, 1):
            print(
                f"  {i}. [Score {hit['similarity']:.4f} | Dense {hit['dense_score']:.4f} | BM25 {hit['bm25_score']:.4f}] "
                f"{hit['metadata']['doc_id']} ({hit['metadata'].get('kategori', '-')})"
            )
            print(f"     {hit['text'][:150]}...")
            print()