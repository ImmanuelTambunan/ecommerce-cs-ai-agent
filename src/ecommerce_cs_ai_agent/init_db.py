"""
init_db.py - Membuat database SQLite simulasi untuk toko SekolahMart (EduDesk AI).
Berisi tabel pesanan, stok produk, dan pengajuan retur untuk Milestone 4.
Jalankan sekali: uv run src/ecommerce_cs_ai_agent/init_db.py
"""

import sqlite3
from pathlib import Path

# Menentukan lokasi penyimpanan database di folder data/
REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = REPO_ROOT / "data" / "sekolahmart.db"


def init_database(db_path: Path = DB_PATH) -> None:
    """Menginisialisasi skema tabel dan mengisi data simulasi SekolahMart."""
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # 1. Tabel pesanan pelanggan
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pesanan (
            id_pesanan TEXT PRIMARY KEY,
            nama_pelanggan TEXT NOT NULL,
            item TEXT NOT NULL,
            ukuran TEXT NOT NULL,
            status TEXT NOT NULL,
            tanggal_terima TEXT
        )
    """)

    # 2. Tabel stok produk
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stok_produk (
            kode_produk TEXT PRIMARY KEY,
            nama_produk TEXT NOT NULL,
            ukuran TEXT NOT NULL,
            jumlah_stok INTEGER NOT NULL,
            harga INTEGER NOT NULL
        )
    """)

    # 3. Tabel pencatatan pengajuan retur
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pengajuan_retur (
            id_retur INTEGER PRIMARY KEY AUTOINCREMENT,
            id_pesanan TEXT NOT NULL,
            alasan TEXT NOT NULL,
            ukuran_baru TEXT,
            status_retur TEXT DEFAULT 'Diproses'
        )
    """)

    # Kosongkan pengajuan retur lama agar data simulasi kembali bersih saat dijalankan ulang
    cursor.execute("DELETE FROM pengajuan_retur")
    cursor.execute("DELETE FROM sqlite_sequence WHERE name = 'pengajuan_retur'")

    # Data simulasi pesanan (INSERT OR REPLACE agar aman dijalankan ulang)
    data_pesanan = [
        ("SM-1001", "Budi Santoso", "Kemeja Seragam SD Putih", "M", "Dalam Pengiriman", None),
        ("SM-1002", "Siti Aminah", "Celana Seragam SMP Biru", "L", "Selesai", "2026-12-07"),
        ("SM-1003", "Andi Pratama", "Tas Ransel Sekolah Hitam", "All Size", "Selesai", "2026-11-15"),
    ]
    cursor.executemany(
        "INSERT OR REPLACE INTO pesanan VALUES (?, ?, ?, ?, ?, ?)",
        data_pesanan,
    )

    # Data simulasi stok produk
    data_stok = [
        ("PRD-01", "Celana Seragam SMP Biru", "L", 15, 95000),
        ("PRD-02", "Celana Seragam SMP Biru", "XL", 8, 98000),
        ("PRD-03", "Kemeja Seragam SD Putih", "M", 0, 75000),
    ]
    cursor.executemany(
        "INSERT OR REPLACE INTO stok_produk VALUES (?, ?, ?, ?, ?)",
        data_stok,
    )

    conn.commit()
    conn.close()
    print(f"[OK] Database simulasi SekolahMart berhasil dibuat di: {db_path}")


if __name__ == "__main__":
    init_database()