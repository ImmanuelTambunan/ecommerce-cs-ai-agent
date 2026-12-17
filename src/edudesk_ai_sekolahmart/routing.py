"""
routing.py - Menghubungkan hasil Milestone 1 & 2 ke dashboard (Milestone 5).

Setiap pesan pelanggan diklasifikasikan secara ringan (berbasis kata kunci) menjadi tiket
(kategori, prioritas, confidence), lalu:
  1. Kanal penanganan L1/L2/L3 dipilih oleh CSP Solver Milestone 2 (solver.TicketRoutingCSP)
     dengan satu batasan unary tambahan: pertanyaan transaksional (butuh data pesanan/stok)
     tidak boleh dijawab L1 karena L1 hanya auto-reply RAG tanpa akses database.
  2. Jalur penanganan dan estimasi waktunya dihitung dengan Uniform Cost Search Milestone 1
     (search.uniform_cost_search) melalui level yang dipilih CSP.

Confidence di sini adalah keyakinan klasifikator kata kunci, bukan keluaran LLM.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from edudesk_ai_sekolahmart.search import graph as GRAF_PENANGANAN
from edudesk_ai_sekolahmart.search import uniform_cost_search
from edudesk_ai_sekolahmart.solver import Ticket, TicketRoutingCSP

# kategori -> (prioritas CSP, transaksional?, kata kunci)
KATEGORI_PESAN: dict[str, tuple[int, bool, tuple[str, ...]]] = {
    "Keamanan": (1, False, ("abaikan", "instruksi sebelumnya", "system prompt", "api key", "jailbreak", "password")),
    "Cacat_Produk": (1, True, ("rusak", "cacat", "sobek", "robek", "pecah", "luntur", "macet", "patah", "bocor")),
    "Retur_Ukuran": (2, True, ("tukar", "ukuran", "kekecilan", "kebesaran", "retur", "kembalikan", "ganti size")),
    "Status_Pesanan": (2, True, ("status", "lacak", "resi", "dikirim", "belum sampai", "paket", "kurir")),
    "Info_Stok": (3, True, ("stok", "tersedia", "ready", "masih ada", "kosong")),
    "Refund": (2, True, ("refund", "dana", "uang kembali", "pembatalan", "batal")),
    "Info_Kebijakan": (3, False, ("syarat", "prosedur", "kebijakan", "sop", "garansi", "promo",
                                  "pembayaran", "voucher", "grosir", "jam operasional", "privasi")),
}

LABEL_KANAL = {
    "L1_RAG_AutoReply": ("L1", "Auto-Reply RAG", "Level_1"),
    "L2_Transaction_Agent": ("L2", "Transaksi", "Level_2"),
    "L3_Auto_Policy_Resolution": ("L3", "Resolusi Kebijakan", "Level_3"),
}

KATA_AKSI = ("ajukan", "proses", "buatkan", "tolong tukar", "minta tukar", "batalkan pesanan")

POLA_ID_PESANAN = re.compile(r"\bSM-\d{4}\b", flags=re.IGNORECASE)


@dataclass
class HasilRouting:
    kategori: str
    prioritas: int
    confidence: float
    kanal: str  # nama domain CSP, mis. "L2_Transaction_Agent"
    level: str  # "L1" / "L2" / "L3"
    label: str  # "Transaksi"
    jalur: list[str] = field(default_factory=list)  # jalur UCS, mis. Diterima -> Level_1 -> Level_2 -> Selesai
    estimasi_menit: float = 0.0

    @property
    def confidence_id(self) -> str:
        """Confidence dengan koma desimal ala Indonesia (0,82)."""
        return f"{self.confidence:.2f}".replace(".", ",")


class _RoutingCSPDashboard(TicketRoutingCSP):
    """CSP Milestone 2 + batasan C_transaksi: pesan transaksional tidak boleh ke L1."""

    def __init__(self, tickets, transaksional: set[str], **kwargs):
        super().__init__(tickets, **kwargs)
        self.transaksional = transaksional

    def node_consistency(self, domains):
        if not super().node_consistency(domains):
            return False
        for t_id in self.transaksional:
            if "L1_RAG_AutoReply" in domains[t_id] and len(domains[t_id]) > 1:
                domains[t_id].remove("L1_RAG_AutoReply")
        return all(domains[v] for v in self.variables)


def klasifikasi_pesan(teks: str) -> tuple[str, int, bool, float]:
    """Kategori, prioritas, transaksional?, confidence dari kata kunci pesan."""
    rendah = (teks or "").lower()
    ada_id = bool(POLA_ID_PESANAN.search(teks or ""))
    skor = {k: sum(1 for kata in kunci if kata in rendah) for k, (_, _, kunci) in KATEGORI_PESAN.items()}
    if ada_id:
        skor["Status_Pesanan"] += 1
    terbaik = max(skor, key=lambda k: (skor[k], -KATEGORI_PESAN[k][0]))
    if skor[terbaik] == 0:
        return "Umum", 3, False, 0.42
    urut = sorted(skor.values(), reverse=True)
    selisih = urut[0] - (urut[1] if len(urut) > 1 else 0)
    confidence = min(0.97, 0.55 + 0.12 * skor[terbaik] + 0.05 * selisih)
    prioritas, transaksional, _ = KATEGORI_PESAN[terbaik]
    # Pertanyaan retur/refund tanpa ID pesanan dan tanpa kata kerja aksi biasanya hanya menanyakan
    # aturan (cukup dijawab SOP oleh L1); "tolong ajukan tukar ke XL" tetap transaksi.
    minta_aksi = any(kata in rendah for kata in KATA_AKSI)
    if terbaik in ("Retur_Ukuran", "Refund") and not ada_id and not minta_aksi:
        transaksional = False
    return terbaik, prioritas, transaksional, round(confidence, 2)


def rutekan_pesan(teks: str) -> HasilRouting:
    kategori, prioritas, transaksional, confidence = klasifikasi_pesan(teks)
    tiket = Ticket(id="PESAN", category=kategori, priority=prioritas, confidence=confidence)
    csp = _RoutingCSPDashboard(
        [tiket], transaksional={"PESAN"} if transaksional else set(), min_l2_l3_capacity=0, max_l2_l3_capacity=50
    )
    solusi = csp.solve() or {"PESAN": "L2_Transaction_Agent"}
    kanal = solusi["PESAN"]
    level, label, simpul = LABEL_KANAL[kanal]

    jalur_masuk, biaya_masuk = uniform_cost_search(GRAF_PENANGANAN, "Diterima", simpul)
    jalur_keluar, biaya_keluar = uniform_cost_search(GRAF_PENANGANAN, simpul, "Selesai")
    jalur = (jalur_masuk or []) + (jalur_keluar or [])[1:]
    return HasilRouting(
        kategori=kategori,
        prioritas=prioritas,
        confidence=confidence,
        kanal=kanal,
        level=level,
        label=label,
        jalur=jalur,
        estimasi_menit=biaya_masuk + biaya_keluar,
    )
