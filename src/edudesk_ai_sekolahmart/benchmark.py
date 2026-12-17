"""
benchmark.py
------------
Skrip tolok ukur (benchmark) temu balik hybrid (Dense Cosine + BM25 +
Normalisasi Kueri) untuk mengevaluasi:
1. Kueri relevan langsung (Direct In-Domain Query)
2. Kueri sinonim / bahasa percakapan (Synonym / Colloquial Query)
3. Kueri ambigu (Ambiguous Multi-topic Query)
4. Kueri out-of-domain 1 (OOD Query: Kuliner)
5. Kueri out-of-domain 2 (OOD Query: Tanaman/Flora)
"""

from typing import List, Dict, Any

try:
    from edudesk_ai_sekolahmart.search_engine import search
except ImportError:
    from search_engine import search


BENCHMARK_QUERIES = [
    {
        "id": "Q1_RELEVAN",
        "jenis": "Kueri Relevan Langsung",
        "query": "Bagaimana prosedur dan syarat pengajuan refund dana?",
        "expected_docs": ["sop_refund", "faq_umum", "kebijakan_keluhan"],
        "is_ood": False,
    },
    {
        "id": "Q2_SINONIM",
        "jenis": "Kueri Sinonim / Percakapan",
        "query": "Baju seragam yang kemarin sampai kekecilan, apakah bisa ditukar ukurannya?",
        "expected_docs": ["sop_tukar_ukuran"],
        "is_ood": False,
    },
    {
        "id": "Q3_AMBIGU",
        "jenis": "Kueri Ambigu (Multi-topik: Garansi/Pengiriman/Keluhan)",
        "query": "Pesanan saya bermasalah, barang cacat dan pengiriman terlambat, bagaimana solusinya?",
        "expected_docs": ["kebijakan_garansi", "kebijakan_keluhan", "sop_pengiriman", "sop_barang_kurang"],
        "is_ood": False,
    },
    {
        "id": "Q4_OOD_1",
        "jenis": "Kueri Out-of-Domain (Kuliner)",
        "query": "Bagaimana resep dan takaran membuat kue bolu pandan yang empuk?",
        "expected_docs": [],
        "is_ood": True,
    },
    {
        "id": "Q5_OOD_2",
        "jenis": "Kueri Out-of-Domain (Tanaman/Flora)",
        "query": "Bagaimana cara merawat tanaman hias monstera agar daunnya lebat dan subur?",
        "expected_docs": [],
        "is_ood": True,
    },
]


def run_benchmark(similarity_threshold: float = 0.35) -> List[Dict[str, Any]]:
    """Menjalankan benchmark 5 kueri bisnis dan menganalisis performa retrieval."""
    results_summary = []

    print("=" * 80)
    print("BENCHMARK TEMU BALIK HYBRID & OUT-OF-DOMAIN (OOD) FILTERING")
    print("Model Embedding   : sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    print("Skor Gabungan     : 0.70 * Cosine Similarity + 0.30 * BM25 Ternormalisasi")
    print(f"Ambang Batas (OOD): {similarity_threshold:.2f}")
    print("=" * 80)

    for item in BENCHMARK_QUERIES:
        q_text = item["query"]
        hits = search(q_text, top_k=3, similarity_threshold=0.0, use_hybrid=True)

        top_docs = [h["metadata"]["doc_id"] for h in hits]
        top_doc_id = top_docs[0] if top_docs else "None"
        hybrid_score = hits[0]["similarity"] if hits else 0.0

        is_accepted = hybrid_score >= similarity_threshold
        if item["is_ood"]:
            passed = not is_accepted
        else:
            passed = is_accepted and any(d in item["expected_docs"] for d in top_docs)

        status_str = "DITERIMA" if is_accepted else "DITOLAK (OOD)"
        eval_str = "BERHASIL" if passed else "GAGAL"

        res_entry = {
            "id": item["id"],
            "jenis": item["jenis"],
            "query": q_text,
            "top_doc": top_doc_id,
            "top_docs": top_docs,
            "cosine_sim": hybrid_score,
            "threshold": similarity_threshold,
            "status": status_str,
            "passed": passed,
        }
        results_summary.append(res_entry)

        print(f"\n[{item['id']}] {item['jenis']}")
        print(f"  Kueri          : \"{q_text}\"")
        print(f"  Top Match Dok  : {top_doc_id} (Top 3: {', '.join(top_docs)})")
        print(f"  Hybrid Score   : {hybrid_score:.4f}")
        print(f"  Keputusan      : {status_str} (Threshold = {similarity_threshold})")
        print(f"  Evaluasi       : [{eval_str}]")

    print("\n" + "=" * 80)
    print("TABEL RINGKASAN BENCHMARK EVALUASI")
    print("=" * 80)
    print(f"{'ID':<12} | {'Hybrid Score':<12} | {'Status':<14} | {'Top Doc':<21} | {'Evaluasi':<10}")
    print("-" * 80)
    for r in results_summary:
        print(f"{r['id']:<12} | {r['cosine_sim']:<12.4f} | {r['status']:<14} | {r['top_doc']:<21} | {'PASS' if r['passed'] else 'FAIL':<10}")
    print("=" * 80)

    return results_summary


if __name__ == "__main__":
    run_benchmark(similarity_threshold=0.35)
