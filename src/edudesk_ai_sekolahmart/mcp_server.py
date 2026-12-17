"""
mcp_server.py - Server FastMCP untuk operasi data toko SekolahMart (EduDesk AI) pada Milestone 4.
Menyediakan tools cek status pesanan, cek stok produk, dan pengajuan retur
dengan validasi input ketat agar agen ReAct dapat melakukan koreksi diri (self-correction).
"""

import re
import sqlite3
from datetime import date
from pathlib import Path
from fastmcp import FastMCP

try:
    from edudesk_ai_sekolahmart.init_db import init_database
except ImportError:
    from init_db import init_database

# Inisialisasi server MCP SekolahMart
mcp = FastMCP("SekolahMart-Store-Tools")

# Lokasi database SQLite di root folder proyek (data/sekolahmart.db)
REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = REPO_ROOT / "data" / "sekolahmart.db"

ORDER_ID_PATTERN = re.compile(r"^SM-\d{4}$")
BATAS_HARI_RETUR = 14  # sesuai sop_tukar_ukuran.txt: maksimal 14 hari setelah barang diterima


def get_db_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Membuka koneksi SQLite dengan row_factory dict-like.

    DB_PATH dibaca saat fungsi dipanggil (bukan saat didefinisikan) agar
    pengujian dapat mengarahkan server ke database sementara.
    Bila file database belum ada (mis. hasil clone baru, karena file .db tidak
    di-commit), database simulasi dibuat otomatis lewat `init_database`.
    """
    path = Path(db_path or DB_PATH)
    if not path.exists():
        init_database(path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _hari_ini() -> date:
    """Tanggal hari ini (dipisah agar mudah diganti saat pengujian)."""
    return date.today()


@mcp.tool()
def cek_status_pesanan(id_pesanan: str) -> dict:
    """
    Mengecek detail dan status pesanan berdasarkan ID Pesanan (format: SM-XXXX, contoh: SM-1002).
    """
    if not isinstance(id_pesanan, str) or not id_pesanan.strip():
        return {
            "sukses": False,
            "error": "ID pesanan wajib diisi dengan format 'SM-XXXX' (contoh: SM-1002).",
        }

    id_bersih = id_pesanan.strip().upper()
    if not ORDER_ID_PATTERN.match(id_bersih):
        return {
            "sukses": False,
            "error": (
                f"Format ID pesanan '{id_pesanan}' tidak valid. "
                "Gunakan format 'SM-XXXX' dengan 4 digit angka (contoh: SM-1002)."
            ),
        }

    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT * FROM pesanan WHERE id_pesanan = ?",
            (id_bersih,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return {
            "sukses": False,
            "error": (
                f"ID pesanan '{id_bersih}' tidak ditemukan. "
                "Minta pelanggan memeriksa kembali nomor pesanan yang dimasukkan."
            ),
        }

    return {"sukses": True, "data": dict(row)}


@mcp.tool()
def cek_stok(nama_produk: str, ukuran: str) -> dict:
    """
    Mengecek jumlah stok produk berdasarkan nama produk dan ukuran (contoh: 'Celana Seragam SMP Biru', 'XL').
    """
    if not isinstance(nama_produk, str) or not isinstance(ukuran, str):
        return {
            "sukses": False,
            "error": "Parameter nama_produk dan ukuran harus berupa teks.",
        }

    produk_bersih = nama_produk.strip()
    ukuran_bersih = ukuran.strip().upper()

    if not produk_bersih or not ukuran_bersih:
        return {
            "sukses": False,
            "error": "Nama produk dan ukuran wajib diisi untuk mengecek stok.",
        }
    if "%" in produk_bersih or "_" in produk_bersih:
        return {
            "sukses": False,
            "error": "Nama produk tidak boleh mengandung karakter '%' atau '_'.",
        }

    # Cocokkan per kata (urutan bebas) agar "Kemeja SD" tetap menemukan
    # "Kemeja Seragam SD Putih"; pelanggan jarang mengetik nama produk lengkap.
    kata_kunci = re.findall(r"[0-9a-z]+", produk_bersih.lower())
    if not kata_kunci:
        return {
            "sukses": False,
            "error": "Nama produk harus mengandung huruf atau angka.",
        }
    syarat_nama = " AND ".join("LOWER(nama_produk) LIKE ?" for _ in kata_kunci)

    conn = get_db_connection()
    try:
        rows = conn.execute(
            f"""
            SELECT kode_produk, nama_produk, ukuran, jumlah_stok, harga
            FROM stok_produk
            WHERE {syarat_nama} AND UPPER(ukuran) = ?
            """,
            (*(f"%{kata}%" for kata in kata_kunci), ukuran_bersih),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return {
            "sukses": False,
            "error": (
                f"Produk '{produk_bersih}' ukuran '{ukuran_bersih}' tidak ditemukan "
                "di data stok."
            ),
        }

    return {"sukses": True, "data": [dict(r) for r in rows]}


@mcp.tool()
def buat_pengajuan_retur(id_pesanan: str, alasan: str, ukuran_baru: str = "") -> dict:
    """
    Mencatat pengajuan retur atau penukaran ukuran ke tabel pengajuan_retur.
    Hanya untuk pesanan berstatus 'Selesai', maksimal 14 hari setelah barang diterima,
    belum memiliki pengajuan retur yang masih diproses, dan (jika tukar ukuran)
    ukuran baru tersedia di stok.
    """
    if not isinstance(id_pesanan, str) or not isinstance(alasan, str):
        return {
            "sukses": False,
            "error": "Parameter id_pesanan dan alasan harus berupa teks.",
        }

    id_bersih = id_pesanan.strip().upper()
    alasan_bersih = alasan.strip()
    ukuran_bersih = ukuran_baru.strip().upper() if isinstance(ukuran_baru, str) else ""

    if not ORDER_ID_PATTERN.match(id_bersih):
        return {
            "sukses": False,
            "error": (
                f"Format ID pesanan '{id_pesanan}' tidak valid untuk pengajuan retur. "
                "Gunakan format 'SM-XXXX' (contoh: SM-1002)."
            ),
        }

    if not alasan_bersih:
        return {
            "sukses": False,
            "error": "Alasan retur wajib diisi sebelum mengajukan retur.",
        }
    if len(alasan_bersih) > 500:
        return {
            "sukses": False,
            "error": "Alasan retur terlalu panjang (maksimal 500 karakter).",
        }

    conn = get_db_connection()
    try:
        pesanan = conn.execute(
            "SELECT id_pesanan, item, status, tanggal_terima FROM pesanan WHERE id_pesanan = ?",
            (id_bersih,),
        ).fetchone()

        if not pesanan:
            return {
                "sukses": False,
                "error": f"Pengajuan retur gagal: pesanan '{id_bersih}' tidak ditemukan.",
            }

        # Aturan 1: retur hanya untuk pesanan yang sudah diterima pelanggan
        if pesanan["status"] != "Selesai":
            return {
                "sukses": False,
                "error": (
                    f"Pengajuan retur gagal: pesanan {id_bersih} masih berstatus "
                    f"'{pesanan['status']}'. Retur hanya dapat diajukan setelah pesanan Selesai."
                ),
            }

        # Aturan 2: batas waktu retur sesuai SOP
        if pesanan["tanggal_terima"]:
            tanggal_terima = date.fromisoformat(pesanan["tanggal_terima"])
            selisih_hari = (_hari_ini() - tanggal_terima).days
            if selisih_hari > BATAS_HARI_RETUR:
                return {
                    "sukses": False,
                    "error": (
                        f"Pengajuan retur gagal: pesanan {id_bersih} diterima {selisih_hari} hari lalu, "
                        f"melewati batas {BATAS_HARI_RETUR} hari sesuai SOP penukaran."
                    ),
                }

        # Aturan 3: cegah pengajuan ganda
        retur_aktif = conn.execute(
            """
            SELECT id_retur FROM pengajuan_retur
            WHERE id_pesanan = ? AND status_retur = 'Diproses'
            """,
            (id_bersih,),
        ).fetchone()
        if retur_aktif:
            return {
                "sukses": False,
                "error": (
                    f"Pesanan {id_bersih} sudah memiliki pengajuan retur yang sedang diproses "
                    f"(RET-{retur_aktif['id_retur']})."
                ),
            }

        # Aturan 4: jika tukar ukuran, ukuran baru harus tersedia di stok
        if ukuran_bersih:
            stok = conn.execute(
                """
                SELECT jumlah_stok FROM stok_produk
                WHERE LOWER(nama_produk) = LOWER(?) AND UPPER(ukuran) = ?
                """,
                (pesanan["item"], ukuran_bersih),
            ).fetchone()
            if not stok or stok["jumlah_stok"] <= 0:
                return {
                    "sukses": False,
                    "error": (
                        f"Ukuran {ukuran_bersih} untuk '{pesanan['item']}' tidak tersedia di stok, "
                        "sehingga penukaran ukuran belum dapat diajukan."
                    ),
                }

        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO pengajuan_retur (id_pesanan, alasan, ukuran_baru)
            VALUES (?, ?, ?)
            """,
            (id_bersih, alasan_bersih, ukuran_bersih),
        )
        id_retur = cursor.lastrowid
        conn.commit()
    finally:
        conn.close()

    return {
        "sukses": True,
        "id_tiket": f"RET-{id_retur}",
        "pesan": (
            f"Pengajuan retur untuk pesanan {id_bersih} berhasil dicatat "
            f"dengan nomor tiket RET-{id_retur}."
        ),
    }


if __name__ == "__main__":
    mcp.run()