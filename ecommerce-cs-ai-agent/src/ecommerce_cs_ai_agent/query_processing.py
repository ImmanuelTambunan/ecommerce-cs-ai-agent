"""
query_processing.py
-------------------
Modul pra-pemrosesan kueri pelanggan (bahasa chat, singkatan, typo, dan
ekspansi sinonim domain ritel perlengkapan sekolah) sebelum dilakukan
pencarian semantik maupun leksikal (hybrid search).
"""

import difflib
import re
from typing import Dict, Iterable, List, Optional, Set, Tuple

# Kamus singkatan dan bahasa percakapan CS Indonesia yang umum dipakai pelanggan
SLANG_MAP: Dict[str, str] = {
    "brg": "barang",
    "sy": "saya",
    "aku": "saya",
    "gw": "saya",
    "gue": "saya",
    "bs": "bisa",
    "bsa": "bisa",
    "ga": "tidak",
    "gak": "tidak",
    "gk": "tidak",
    "ngga": "tidak",
    "nggak": "tidak",
    "tdk": "tidak",
    "blm": "belum",
    "sdh": "sudah",
    "udh": "sudah",
    "yg": "yang",
    "utk": "untuk",
    "dgn": "dengan",
    "dr": "dari",
    "klo": "kalau",
    "kl": "kalau",
    "krn": "karena",
    "tp": "tapi",
    "jg": "juga",
    "pas": "saat",
    "smpai": "sampai",
    "smpe": "sampai",
    "nyampe": "sampai",
    "nyampek": "sampai",
    "passmpai": "sampai",
    "passampai": "sampai",
    "kmrn": "kemarin",
    "tuker": "tukar",
    "dituker": "ditukar",
    "dikmbalikan": "dikembalikan",
    "dikembaliin": "dikembalikan",
    "dikembalikanga": "dikembalikan",
    "balikin": "kembalikan",
    "sragam": "seragam",
    "kekcilan": "kekecilan",
    "kegedean": "kebesaran",
    "ongkir": "ongkos kirim",
    "pesen": "pesan",
    "mesen": "pesan",
    "pesanan": "pesanan",
    "beliin": "beli",
    "bbrp": "beberapa",
    "gmn": "bagaimana",
    "gmna": "bagaimana",
    "gimana": "bagaimana",
    "brp": "berapa",
    "tlng": "tolong",
    "tlg": "tolong",
    "min": "admin",
    "mba": "cs",
    "mas": "cs",
    "trus": "terus",
    "aja": "saja",
    "dpt": "dapat",
    "dtg": "datang",
    "rusk": "rusak",
    "ccat": "cacat",
    "kirim": "kirim",
    "pngiriman": "pengiriman",
    "pembayaran": "pembayaran",
    "byr": "bayar",
}

# Ekspansi frasa sinonim domain ritel perlengkapan sekolah
SYNONYM_PHRASES: List[Tuple[str, str]] = [
    ("dijual lagi", "grosir wholesale pembelian grosir"),
    ("buat dijual lagi", "grosir wholesale pembelian grosir"),
    ("jual lagi", "grosir wholesale pembelian grosir"),
    ("reseller", "grosir wholesale pembelian grosir"),
    ("partai besar", "grosir wholesale pembelian grosir"),
    ("kekecilan", "penukaran ukuran size exchange"),
    ("kebesaran", "penukaran ukuran size exchange"),
    ("tukar ukuran", "penukaran ukuran size exchange"),
    ("ganti ukuran", "penukaran ukuran size exchange"),
    ("baju kekecilan", "penukaran ukuran size exchange"),
    ("bisa ditukar", "penukaran ukuran tukar ukuran"),
    ("dikembalikan", "retur refund pengembalian barang dana"),
    ("uang kembali", "refund pengembalian dana"),
    ("balik dana", "refund pengembalian dana"),
    ("belum sampai", "keterlambatan pengiriman lacak pesanan"),
    ("belum nyampe", "keterlambatan pengiriman lacak pesanan"),
    ("lama sampai", "keterlambatan pengiriman lacak pesanan"),
    ("belum datang", "keterlambatan pengiriman lacak pesanan"),
    ("bermasalah", "keluhan komplain penanganan"),
    ("pesanan bermasalah", "keluhan komplain penanganan"),
    ("ongkos kirim", "ongkir biaya pengiriman"),
    ("ongkir", "ongkos kirim pengiriman"),
]

# Kata umum bahasa Indonesia yang tidak boleh diubah paksa oleh koreksi typo
COMMON_WORDS: Set[str] = {
    "apa", "apakah", "ada", "atau", "bagaimana", "berapa", "bisa", "buat",
    "cara", "dalam", "dan", "dari", "dengan", "di", "hari", "ini", "itu",
    "jika", "juga", "kalau", "kapan", "karena", "ke", "mana", "masih",
    "mau", "membuat", "mengurus", "pada", "pakai", "perlu", "saat", "saja",
    "saya", "seminggu", "siapa", "sudah", "tidak", "untuk", "yang",
    # Kata umum non-domain agar kueri OOD tidak terkorupsi menjadi kata korpus
    "bolu", "pandan", "empuk", "kue", "resep", "takaran", "masak",
    "presiden", "pertama", "indonesia", "laptop", "gaming", "kuliah",
    "emas", "harga", "beasiswa", "tanaman", "monstera", "daunnya",
    "motor", "matic", "servis", "oli",
}

STOPWORDS: Set[str] = {
    "ada", "adalah", "agar", "apa", "apakah", "atau", "bagaimana", "bagi",
    "berapa", "bisa", "buat", "cara", "dalam", "dan", "dari", "dengan",
    "di", "ini", "itu", "jika", "juga", "kalau", "karena", "ke", "mana",
    "masih", "mau", "nya", "pada", "saat", "saja", "saya", "sudah",
    "tidak", "untuk", "yang",
}


def tokenize_clean(text: str) -> List[str]:
    """Memecah teks menjadi token huruf/angka huruf kecil."""
    return re.findall(r"[a-z0-9]+", text.lower())


def build_corpus_vocabulary(texts: Iterable[str]) -> Set[str]:
    """Membangun kosakata dari seluruh teks korpus untuk koreksi typo."""
    vocab: Set[str] = set()
    for text in texts:
        for tok in tokenize_clean(text):
            if len(tok) >= 3:
                vocab.add(tok)
    return vocab


def _correct_typo(token: str, vocab: Set[str]) -> str:
    """Koreksi typo ringan memakai kemiripan karakter terhadap kosakata korpus."""
    if not vocab or len(token) < 5 or token in vocab or token in COMMON_WORDS:
        return token
    matches = difflib.get_close_matches(token, vocab, n=1, cutoff=0.84)
    if matches:
        return matches[0]
    return token


def normalize_query(
    query: str,
    vocab: Optional[Set[str]] = None,
    expand_synonyms: bool = True,
) -> str:
    """Menormalisasi kueri chat (singkatan, typo) dan menambahkan sinonim domain.

    Parameters
    ----------
    query : str
        Kueri mentah dari pelanggan.
    vocab : Optional[Set[str]]
        Kosakata korpus untuk koreksi typo berbasis jarak string.
    expand_synonyms : bool, default True
        Menambahkan kata kunci kanonik domain bila frasa sinonim terdeteksi.
    """
    tokens = tokenize_clean(query)
    normalized_tokens: List[str] = []

    for tok in tokens:
        # 1. Ekspansi singkatan/slang chat
        mapped = SLANG_MAP.get(tok, tok)
        for sub_tok in mapped.split():
            # 2. Koreksi typo jika token belum dikenali
            if vocab:
                sub_tok = _correct_typo(sub_tok, vocab)
            normalized_tokens.append(sub_tok)

    base_text = " ".join(normalized_tokens)

    if not expand_synonyms:
        return base_text

    # 3. Ekspansi sinonim frasa domain (tambahkan di akhir tanpa menghapus kata asli)
    expansions: List[str] = []
    for phrase, extra in SYNONYM_PHRASES:
        if phrase in base_text:
            expansions.append(extra)

    if expansions:
        return f"{base_text} {' '.join(expansions)}"
    return base_text