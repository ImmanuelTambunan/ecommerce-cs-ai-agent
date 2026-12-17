"""
init_db.py - Membuat database SQLite simulasi untuk toko SekolahMart (EduDesk AI).
Berisi tabel pesanan, stok produk, dan pengajuan retur untuk Milestone 4.

Jalankan (sekaligus untuk mereset data simulasi):
    uv run python -m edudesk_ai_sekolahmart.init_db

Catatan desain data simulasi:
- Data bersifat SINTETIS (bukan data pelanggan nyata) karena tidak ada akses ke
  sistem transaksi produksi. Data dirancang agar mencakup seluruh kasus bisnis
  yang diatur SOP: semua status pesanan, retur yang masih/sudah lewat batas
  14 hari, stok habis, pembelian grosir, dan seluruh kategori produk di korpus.
- Tanggal pesanan & tanggal terima dihitung RELATIF terhadap `hari_ini`, sehingga
  skenario demo (misalnya retur SM-1002 yang masih dalam batas 14 hari) tetap
  berlaku kapan pun database dibuat, tidak "kedaluwarsa" seiring waktu.
- Setiap item pada tabel pesanan dijamin ada di katalog stok_produk dengan
  nama & ukuran yang sama persis (konsistensi penamaan produk).
"""

import sqlite3
from datetime import date, timedelta
from pathlib import Path

# Menentukan lokasi penyimpanan database di folder data/
REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = REPO_ROOT / "data" / "sekolahmart.db"

STATUS_PESANAN = (
    "Menunggu Pembayaran",
    "Dikemas",
    "Dalam Pengiriman",
    "Selesai",
    "Dibatalkan",
)

# ---------------------------------------------------------------------------
# Katalog produk: (nama_produk, ukuran, jumlah_stok, harga)
# Nama produk dipakai identik oleh tabel pesanan dan tool cek_stok.
# ---------------------------------------------------------------------------
KATALOG_PRODUK = [
    # Seragam (tiga baris pertama dipertahankan dari data awal: PRD-01..PRD-03)
    ("Celana Seragam SMP Biru", "L", 15, 95000),
    ("Celana Seragam SMP Biru", "XL", 8, 98000),
    ("Kemeja Seragam SD Putih", "M", 0, 75000),
    ("Celana Seragam SMP Biru", "M", 12, 95000),
    ("Kemeja Seragam SD Putih", "S", 25, 75000),
    ("Kemeja Seragam SD Putih", "L", 18, 75000),
    ("Kemeja Seragam SD Putih", "XL", 6, 78000),
    ("Celana Seragam SD Merah", "S", 20, 70000),
    ("Celana Seragam SD Merah", "M", 14, 70000),
    ("Celana Seragam SD Merah", "L", 9, 72000),
    ("Rok Seragam SD Merah", "S", 12, 72000),
    ("Rok Seragam SD Merah", "M", 10, 72000),
    ("Rok Seragam SD Merah", "L", 0, 74000),
    ("Kemeja Seragam SMP Putih", "M", 22, 85000),
    ("Kemeja Seragam SMP Putih", "L", 15, 85000),
    ("Kemeja Seragam SMP Putih", "XL", 4, 88000),
    ("Rok Seragam SMP Biru", "M", 9, 92000),
    ("Rok Seragam SMP Biru", "L", 7, 92000),
    ("Kemeja Seragam SMA Putih", "L", 20, 95000),
    ("Kemeja Seragam SMA Putih", "XL", 11, 98000),
    ("Celana Seragam SMA Abu-abu", "L", 13, 105000),
    ("Celana Seragam SMA Abu-abu", "XL", 5, 108000),
    ("Seragam Pramuka Penggalang", "M", 16, 125000),
    ("Seragam Pramuka Penggalang", "L", 0, 128000),
    ("Kaos Olahraga Sekolah", "M", 30, 65000),
    ("Kaos Olahraga Sekolah", "L", 24, 65000),
    # Sepatu (ukuran nomor)
    ("Sepatu Sekolah Hitam", "33", 10, 189000),
    ("Sepatu Sekolah Hitam", "35", 8, 189000),
    ("Sepatu Sekolah Hitam", "37", 6, 199000),
    ("Sepatu Sekolah Hitam", "39", 0, 199000),
    ("Sepatu Sekolah Hitam", "41", 4, 209000),
    # Tas
    ("Tas Ransel Sekolah Hitam", "All Size", 14, 245000),
    ("Tas Ransel Sekolah Biru Dongker", "All Size", 9, 245000),
    # Buku Kurikulum Merdeka
    ("Buku Matematika Kelas 7 Kurikulum Merdeka", "All Size", 40, 98000),
    ("Buku Bahasa Indonesia Kelas 4 Kurikulum Merdeka", "All Size", 35, 89000),
    ("Buku IPAS Kelas 5 Kurikulum Merdeka", "All Size", 0, 93000),
    # Alat tulis
    ("Pulpen Gel Hitam (isi 12)", "All Size", 120, 36000),
    ("Buku Tulis 58 Lembar (isi 10)", "All Size", 200, 42000),
    ("Pensil 2B (isi 12)", "All Size", 150, 30000),
    # Alat musik & seni
    ("Pianika 32 Tuts", "All Size", 7, 185000),
    ("Recorder Sopran", "All Size", 18, 45000),
    ("Set Cat Air 12 Warna", "All Size", 25, 38000),
]

# ---------------------------------------------------------------------------
# Pesanan: (id, nama_pelanggan, item, ukuran, jumlah, status,
#           hari_sejak_pesan, hari_sejak_terima | None, kurir | None, kota_tujuan)
# Skenario kunci yang dipakai pengujian & demo:
#   SM-1001 -> Dalam Pengiriman (retur harus ditolak)
#   SM-1002 -> Selesai, diterima 3 hari lalu (retur/tukar ke XL valid)
#   SM-1003 -> Selesai, diterima 25 hari lalu (retur ditolak, lewat 14 hari)
# ---------------------------------------------------------------------------
DATA_PESANAN = [
    ("SM-1001", "Budi Santoso", "Kemeja Seragam SD Putih", "M", 1, "Dalam Pengiriman", 3, None, "JNE", "Medan"),
    ("SM-1002", "Siti Aminah", "Celana Seragam SMP Biru", "L", 1, "Selesai", 8, 3, "J&T Express", "Pematangsiantar"),
    ("SM-1003", "Andi Pratama", "Tas Ransel Sekolah Hitam", "All Size", 1, "Selesai", 30, 25, "SiCepat", "Balige"),
    ("SM-1004", "Rina Marpaung", "Rok Seragam SD Merah", "S", 2, "Selesai", 10, 6, "JNE", "Tarutung"),
    ("SM-1005", "Yohana Simanjuntak", "Sepatu Sekolah Hitam", "35", 1, "Selesai", 7, 2, "AnterAja", "Medan"),
    ("SM-1006", "Dedi Hutapea", "Buku Matematika Kelas 7 Kurikulum Merdeka", "All Size", 1, "Dikemas", 1, None, None, "Laguboti"),
    ("SM-1007", "Lestari Wulandari", "Pulpen Gel Hitam (isi 12)", "All Size", 50, "Selesai", 20, 16, "JNE", "Jakarta Timur"),
    ("SM-1008", "Fajar Nugroho", "Kemeja Seragam SMP Putih", "L", 2, "Menunggu Pembayaran", 0, None, None, "Bandung"),
    ("SM-1009", "Maria Sitorus", "Pianika 32 Tuts", "All Size", 1, "Selesai", 12, 9, "J&T Express", "Laguboti"),
    ("SM-1010", "Rudi Hartono", "Seragam Pramuka Penggalang", "M", 1, "Dibatalkan", 15, None, None, "Surabaya"),
    ("SM-1011", "Nur Aisyah", "Kaos Olahraga Sekolah", "M", 2, "Dalam Pengiriman", 4, None, "SiCepat", "Padang"),
    ("SM-1012", "Hendra Gultom", "Celana Seragam SMA Abu-abu", "L", 1, "Selesai", 9, 5, "JNE", "Sibolga"),
    ("SM-1013", "Sri Rahayu", "Buku Tulis 58 Lembar (isi 10)", "All Size", 3, "Selesai", 18, 15, "Pos Indonesia", "Yogyakarta"),
    ("SM-1014", "Agus Salim", "Recorder Sopran", "All Size", 1, "Dikemas", 2, None, None, "Semarang"),
    ("SM-1015", "Desi Natalia", "Kemeja Seragam SMA Putih", "XL", 1, "Selesai", 6, 1, "AnterAja", "Medan"),
    ("SM-1016", "Bayu Saputra", "Sepatu Sekolah Hitam", "37", 1, "Dalam Pengiriman", 3, None, "J&T Express", "Pekanbaru"),
    ("SM-1017", "Clara Siahaan", "Set Cat Air 12 Warna", "All Size", 2, "Selesai", 16, 14, "JNE", "Porsea"),
    ("SM-1018", "Imam Prasetyo", "Tas Ransel Sekolah Biru Dongker", "All Size", 1, "Selesai", 45, 40, "SiCepat", "Malang"),
    ("SM-1019", "Wulan Sari", "Rok Seragam SMP Biru", "M", 1, "Selesai", 5, 1, "JNE", "Bogor"),
    ("SM-1020", "Joko Susilo", "Pensil 2B (isi 12)", "All Size", 100, "Dikemas", 1, None, None, "Solo"),
    ("SM-1021", "Fitri Handayani", "Buku Bahasa Indonesia Kelas 4 Kurikulum Merdeka", "All Size", 1, "Dibatalkan", 20, None, None, "Makassar"),
    ("SM-1022", "Tommy Lumbantobing", "Celana Seragam SD Merah", "M", 2, "Selesai", 11, 7, "J&T Express", "Toba"),
    ("SM-1023", "Ayu Lestari", "Kemeja Seragam SD Putih", "L", 1, "Menunggu Pembayaran", 1, None, None, "Denpasar"),
    ("SM-1024", "Samuel Panjaitan", "Celana Seragam SMP Biru", "M", 1, "Selesai", 6, 2, "AnterAja", "Siborongborong"),
    ("SM-1025", "Putri Ramadhani", "Kaos Olahraga Sekolah", "L", 1, "Selesai", 35, 30, "Pos Indonesia", "Palembang"),
]

_KODE_KURIR = {
    "JNE": "JNE",
    "J&T Express": "JT",
    "SiCepat": "SCP",
    "AnterAja": "ANT",
    "Pos Indonesia": "POS",
}


def _no_resi(id_pesanan: str, kurir: str | None, tanggal_pesan: date) -> str | None:
    """Nomor resi deterministik (hanya untuk pesanan yang sudah diserahkan ke kurir)."""
    if not kurir:
        return None
    nomor = id_pesanan.split("-")[1]
    return f"{_KODE_KURIR[kurir]}{tanggal_pesan:%y%m%d}{nomor}"


def _baris_pesanan(hari_ini: date) -> list[tuple]:
    harga = {(nama, ukuran): hrg for nama, ukuran, _, hrg in KATALOG_PRODUK}
    baris = []
    for (id_psn, nama, item, ukuran, jumlah, status,
         hari_pesan, hari_terima, kurir, kota) in DATA_PESANAN:
        tgl_pesan = hari_ini - timedelta(days=hari_pesan)
        tgl_terima = hari_ini - timedelta(days=hari_terima) if hari_terima is not None else None
        baris.append((
            id_psn, nama, item, ukuran, jumlah, harga[(item, ukuran)] * jumlah, status,
            tgl_pesan.isoformat(),
            tgl_terima.isoformat() if tgl_terima else None,
            kurir, _no_resi(id_psn, kurir, tgl_pesan), kota,
        ))
    return baris


def init_database(db_path: Path = DB_PATH, hari_ini: date | None = None) -> None:
    """Menginisialisasi (ulang) skema tabel dan mengisi data simulasi SekolahMart.

    `hari_ini` adalah tanggal acuan untuk tanggal pesanan/terima (default: hari ini).
    Pengujian memakai tanggal tetap agar hasilnya deterministik.
    """
    hari_ini = hari_ini or date.today()
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()

        # Data simulasi selalu dibuat ulang dari nol agar skema & tanggal relatif selalu mutakhir
        cursor.execute("DROP TABLE IF EXISTS pesanan")
        cursor.execute("DROP TABLE IF EXISTS stok_produk")
        cursor.execute("DROP TABLE IF EXISTS pengajuan_retur")

        # 1. Tabel pesanan pelanggan
        cursor.execute("""
            CREATE TABLE pesanan (
                id_pesanan TEXT PRIMARY KEY,
                nama_pelanggan TEXT NOT NULL,
                item TEXT NOT NULL,
                ukuran TEXT NOT NULL,
                jumlah INTEGER NOT NULL,
                total_harga INTEGER NOT NULL,
                status TEXT NOT NULL,
                tanggal_pesan TEXT NOT NULL,
                tanggal_terima TEXT,
                kurir TEXT,
                no_resi TEXT,
                kota_tujuan TEXT NOT NULL
            )
        """)

        # 2. Tabel stok produk
        cursor.execute("""
            CREATE TABLE stok_produk (
                kode_produk TEXT PRIMARY KEY,
                nama_produk TEXT NOT NULL,
                ukuran TEXT NOT NULL,
                jumlah_stok INTEGER NOT NULL,
                harga INTEGER NOT NULL,
                UNIQUE (nama_produk, ukuran)
            )
        """)

        # 3. Tabel pencatatan pengajuan retur
        cursor.execute("""
            CREATE TABLE pengajuan_retur (
                id_retur INTEGER PRIMARY KEY AUTOINCREMENT,
                id_pesanan TEXT NOT NULL,
                alasan TEXT NOT NULL,
                ukuran_baru TEXT,
                status_retur TEXT DEFAULT 'Diproses'
            )
        """)

        cursor.executemany(
            "INSERT INTO stok_produk VALUES (?, ?, ?, ?, ?)",
            [
                (f"PRD-{i:02d}", nama, ukuran, stok, harga)
                for i, (nama, ukuran, stok, harga) in enumerate(KATALOG_PRODUK, start=1)
            ],
        )
        cursor.executemany(
            "INSERT INTO pesanan VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            _baris_pesanan(hari_ini),
        )
        conn.commit()
    finally:
        conn.close()

    print(
        f"[OK] Database simulasi SekolahMart dibuat di: {db_path} "
        f"({len(DATA_PESANAN)} pesanan, {len(KATALOG_PRODUK)} SKU, acuan tanggal {hari_ini})"
    )


if __name__ == "__main__":
    init_database()
