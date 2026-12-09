"""
rag_tool.py - Pembungkus pencarian SOP (RAG) untuk Milestone 4.
Menghubungkan agen ReAct dengan fungsi `search` dari `search_engine.py` (Milestone 3),
menerapkan batas kemiripan minimal (threshold 0.35 sesuai kalibrasi T03), dan menyertakan metadata sitasi.
"""

from typing import Any

from . import search_engine

# Batas skor kemiripan minimum sesuai kalibrasi benchmark Hybrid Search Milestone 3
SIMILARITY_THRESHOLD = 0.35


def _normalisasi_item(raw_item: Any, index: int) -> dict[str, Any]:
    """Menyeragamkan struktur hasil pencarian SOP dari berbagai bentuk objek/dict."""
    if isinstance(raw_item, dict):
        metadata = raw_item.get("metadata") or {}
        teks = (
            raw_item.get("content")
            or raw_item.get("text")
            or raw_item.get("document")
            or raw_item.get("chunk")
            or metadata.get("text")
            or ""
        )
        sumber = (
            raw_item.get("source_file")
            or raw_item.get("sumber")
            or raw_item.get("source")
            or metadata.get("source_file")
            or metadata.get("source")
            or metadata.get("filename")
            or "dokumen_sop_tidak_diketahui"
        )
        judul = metadata.get("judul", "")
        kategori = metadata.get("kategori", "")
        chunk_idx = raw_item.get(
            "chunk_index",
            raw_item.get("chunk_id", metadata.get("chunk_index", index)),
        )
        skor_raw = (
            raw_item.get("score")
            if raw_item.get("score") is not None
            else raw_item.get("similarity")
        )
        if skor_raw is None and raw_item.get("distance") is not None:
            jarak = float(raw_item["distance"])
            skor = max(0.0, 1.0 - jarak) if jarak <= 1.0 else max(0.0, 1.0 / (1.0 + jarak))
        else:
            skor = float(skor_raw or 0.0)
    else:
        metadata = getattr(raw_item, "metadata", None) or {}
        teks = (
            getattr(raw_item, "content", None)
            or getattr(raw_item, "text", None)
            or getattr(raw_item, "document", None)
            or ""
        )
        sumber = (
            getattr(raw_item, "source_file", None)
            or getattr(raw_item, "sumber", None)
            or getattr(raw_item, "source", None)
            or metadata.get("source_file")
            or metadata.get("source")
            or "dokumen_sop_tidak_diketahui"
        )
        judul = metadata.get("judul", "")
        kategori = metadata.get("kategori", "")
        chunk_idx = getattr(
            raw_item,
            "chunk_index",
            getattr(raw_item, "chunk_id", metadata.get("chunk_index", index)),
        )
        skor_raw = (
            getattr(raw_item, "score", None)
            if getattr(raw_item, "score", None) is not None
            else getattr(raw_item, "similarity", None)
        )
        if skor_raw is None and getattr(raw_item, "distance", None) is not None:
            jarak = float(getattr(raw_item, "distance"))
            skor = max(0.0, 1.0 - jarak) if jarak <= 1.0 else max(0.0, 1.0 / (1.0 + jarak))
        else:
            skor = float(skor_raw or 0.0)

    hasil: dict[str, Any] = {
        "source_file": str(sumber),
        "chunk_index": chunk_idx,
        "score": round(skor, 4),
        "content": str(teks).strip(),
    }
    if judul:
        hasil["judul"] = str(judul)
    if kategori:
        hasil["kategori"] = str(kategori)
    return hasil


def _ekstrak_list_hasil(raw_output: Any) -> list[Any]:
    """Mengambil list hasil dari keluaran fungsi `search`."""
    if raw_output is None:
        return []
    if isinstance(raw_output, dict):
        for key in ("results", "hasil", "matches", "documents", "items", "chunks"):
            if isinstance(raw_output.get(key), list):
                return raw_output[key]
        return [raw_output] if raw_output else []
    if isinstance(raw_output, (list, tuple)):
        return list(raw_output)
    return [raw_output]


def cari_sop(
    query: str,
    top_k: int = 3,
    threshold: float = SIMILARITY_THRESHOLD,
) -> dict[str, Any]:
    """
    Mencari potongan SOP relevan menggunakan `search_engine.search`,
    menyaring berdasarkan `threshold` (default 0.35), dan mengembalikan sitasi.
    """
    query_bersih = query.strip() if isinstance(query, str) else ""
    if not query_bersih:
        return {
            "ditemukan": False,
            "threshold": threshold,
            "alasan": "Query pencarian SOP kosong.",
            "hasil": [],
        }

    try:
        try:
            raw_output = search_engine.search(
                query_bersih,
                top_k=top_k,
                similarity_threshold=threshold,
            )
        except TypeError:
            try:
                raw_output = search_engine.search(query_bersih, top_k=top_k)
            except TypeError:
                raw_output = search_engine.search(query_bersih)
    except Exception as exc:
        return {
            "ditemukan": False,
            "threshold": threshold,
            "alasan": f"Gagal memanggil search_engine.search: {exc}",
            "hasil": [],
        }

    items = _ekstrak_list_hasil(raw_output)
    terfilter: list[dict[str, Any]] = []

    for idx, item in enumerate(items):
        normalized = _normalisasi_item(item, idx)
        if normalized["score"] >= threshold and normalized["content"]:
            terfilter.append(normalized)

    if not terfilter:
        skor_tertinggi = max(
            (_normalisasi_item(it, i)["score"] for i, it in enumerate(items)),
            default=0.0,
        )
        return {
            "ditemukan": False,
            "threshold": threshold,
            "skor_tertinggi": round(skor_tertinggi, 4),
            "alasan": (
                f"Tidak ada potongan SOP dengan skor >= {threshold:.2f} "
                f"(skor tertinggi: {skor_tertinggi:.4f}). Pertanyaan kemungkinan di luar "
                "domain SOP toko SekolahMart."
            ),
            "hasil": [],
        }

    return {
        "ditemukan": True,
        "threshold": threshold,
        "jumlah_hasil": len(terfilter),
        "hasil": terfilter,
    }
