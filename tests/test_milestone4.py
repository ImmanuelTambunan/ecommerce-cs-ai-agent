"""test_milestone4.py - Pengujian unit untuk mcp_server.py dan rag_tool.py pada Milestone 4."""

from src.ecommerce_cs_ai_agent.mcp_server import (
    buat_pengajuan_retur,
    cek_status_pesanan,
    cek_stok,
)
from src.ecommerce_cs_ai_agent.rag_tool import cari_sop


def test_cek_status_pesanan_valid():
    hasil = cek_status_pesanan("BC-1002")
    assert hasil["sukses"] is True
    assert hasil["data"]["id_pesanan"] == "BC-1002"


def test_cek_status_pesanan_format_salah():
    hasil = cek_status_pesanan("SALAH-99")
    assert hasil["sukses"] is False
    assert "error" in hasil


def test_cek_stok_produk_tersedia():
    hasil = cek_stok("Celana Seragam SMP Biru", "XL")
    assert hasil["sukses"] is True
    assert len(hasil["data"]) >= 1
    assert hasil["data"][0]["jumlah_stok"] >= 0


def test_buat_pengajuan_retur_valid():
    hasil = buat_pengajuan_retur("BC-1002", "Salah ukuran seragam", "XL")
    assert hasil["sukses"] is True
    assert str(hasil["id_tiket"]).startswith("RET-")


def test_buat_pengajuan_retur_pesanan_tidak_ditemukan():
    hasil = buat_pengajuan_retur("BC-9999", "Salah ukuran", "XL")
    assert hasil["sukses"] is False


def test_cari_sop_relevan_dan_out_of_domain():
    sop_ada = cari_sop("syarat tukar ukuran seragam retur berapa hari")
    assert sop_ada["ditemukan"] is True
    assert len(sop_ada["hasil"]) >= 1
    assert "source_file" in sop_ada["hasil"][0]

    sop_luar = cari_sop("resep nasi goreng dan ramalan cuaca besok")
    assert sop_luar["ditemukan"] is False