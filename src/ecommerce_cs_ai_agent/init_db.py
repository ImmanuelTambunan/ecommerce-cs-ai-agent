"""
init_db.py - Membuat database SQLite simulasi untuk toko BeliCepat.
Berisi tabel pesanan, stok produk, dan pengajuan retur untuk Milestone 4.
Jalankan sekali: uv run src/ecommerce_cs_ai_agent/init_db.py
"""

import sqlite3
from pathlib import Path

# Menentukan lokasi penyimpanan database di folder data/
REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = REPO_ROOT / "data" / "belicepat.db"


def init_database() -> None:
    """Menginisialisasi skema tabel dan mengisi data simulasi BeliCepat."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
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

    # Data simulasi pesanan (INSERT OR REPLACE agar aman dijalankan ulang)
    data_pesanan = [
        ("BC-1001", "Budi Santoso", "Kemeja Seragam SD Putih", "M", "Dalam Pengiriman", None),
        ("BC-1002", "Siti Aminah", "Celana Seragam SMP Biru", "L", "Selesai", "2026-12-07"),
        ("BC-1003", "Andi Pratama", "Tas Ransel Sekolah Hitam", "All Size", "Selesai", "2026-11-15"),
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
    print(f"[OK] Database simulasi berhasil dibuat di: {DB_PATH}")


if __name__ == "__main__":
    init_database()