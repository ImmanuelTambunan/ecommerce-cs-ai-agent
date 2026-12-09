"""
mcp_server.py - Server FastMCP untuk operasi data toko SekolahMart (EduDesk AI) pada Milestone 4.
Menyediakan tools cek status pesanan, cek stok produk, dan pengajuan retur
dengan validasi input ketat agar agen ReAct dapat melakukan koreksi diri (self-correction).
"""

import re
import sqlite3
from pathlib import Path
from fastmcp import FastMCP

# Inisialisasi server MCP SekolahMart
mcp = FastMCP("SekolahMart-Store-Tools")

# Lokasi database SQLite di root folder proyek (data/sekolahmart.db)
REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = REPO_ROOT / "data" / "sekolahmart.db"

ORDER_ID_PATTERN = re.compile(r"^SM-\d{4}$")


def get_db_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Membuka koneksi SQLite dengan row_factory dict-like."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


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

    conn = get_db_connection()
    try:
        rows = conn.execute(
            """
            SELECT kode_produk, nama_produk, ukuran, jumlah_stok, harga
            FROM stok_produk
            WHERE LOWER(nama_produk) LIKE LOWER(?) AND UPPER(ukuran) = ?
            """,
            (f"%{produk_bersih}%", ukuran_bersih),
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

    conn = get_db_connection()
    try:
        pesanan = conn.execute(
            "SELECT id_pesanan FROM pesanan WHERE id_pesanan = ?",
            (id_bersih,),
        ).fetchone()

        if not pesanan:
            return {
                "sukses": False,
                "error": f"Pengajuan retur gagal: pesanan '{id_bersih}' tidak ditemukan.",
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
