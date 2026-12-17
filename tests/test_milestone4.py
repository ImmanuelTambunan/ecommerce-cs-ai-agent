"""test_milestone4.py - Pengujian unit Milestone 4 (FastMCP, RAG Tool, dan ReAct Agent)."""

import asyncio
from datetime import date
from types import SimpleNamespace

import pytest
from fastmcp import Client as FastMCPClient
from google.genai import types

from edudesk_ai_sekolahmart import mcp_server
from edudesk_ai_sekolahmart.agent_core import DEFAULT_MODEL, EduDeskAgent
from edudesk_ai_sekolahmart.init_db import init_database
from edudesk_ai_sekolahmart.mcp_server import (
    buat_pengajuan_retur,
    cek_status_pesanan,
    cek_stok,
    mcp as store_mcp_server,
)
from edudesk_ai_sekolahmart.rag_tool import SIMILARITY_THRESHOLD, cari_sop


TANGGAL_UJI = date(2026, 12, 10)


@pytest.fixture(autouse=True)
def db_sementara(tmp_path, monkeypatch):
    """Setiap tes memakai salinan database simulasi sendiri agar data/sekolahmart.db tidak berubah."""
    db_tes = tmp_path / "sekolahmart_test.db"
    # Tanggal acuan data dan "hari ini" milik server dibekukan pada tanggal yang sama
    # agar aturan batas 14 hari retur deterministik.
    init_database(db_tes, hari_ini=TANGGAL_UJI)
    monkeypatch.setattr(mcp_server, "DB_PATH", db_tes)
    monkeypatch.setattr(mcp_server, "_hari_ini", lambda: TANGGAL_UJI)
    return db_tes


def test_cek_status_pesanan_valid():
    hasil = cek_status_pesanan("SM-1002")
    assert hasil["sukses"] is True
    assert hasil["data"]["id_pesanan"] == "SM-1002"


def test_cek_status_pesanan_format_salah():
    hasil = cek_status_pesanan("SALAH-99")
    assert hasil["sukses"] is False
    assert "SM-XXXX" in hasil["error"]


def test_cek_stok_produk_tersedia():
    hasil = cek_stok("Celana Seragam SMP Biru", "XL")
    assert hasil["sukses"] is True
    assert len(hasil["data"]) >= 1
    assert hasil["data"][0]["jumlah_stok"] >= 0


def test_cek_stok_cocok_per_kata_tanpa_nama_lengkap():
    # Pelanggan mengetik "Kemeja SD", nama di database "Kemeja Seragam SD Putih"
    hasil = cek_stok("kemeja SD", "xl")
    assert hasil["sukses"] is True
    assert [r["nama_produk"] for r in hasil["data"]] == ["Kemeja Seragam SD Putih"]
    assert hasil["data"][0]["ukuran"] == "XL"

    # Urutan kata bebas, dan kata yang tidak ada tetap menghasilkan "tidak ditemukan"
    assert cek_stok("SD kemeja putih", "XL")["sukses"] is True
    assert cek_stok("kemeja SD hijau", "XL")["sukses"] is False
    assert cek_stok("!!!", "XL")["sukses"] is False


def test_buat_pengajuan_retur_valid():
    hasil = buat_pengajuan_retur("SM-1002", "Salah ukuran seragam", "XL")
    assert hasil["sukses"] is True
    assert str(hasil["id_tiket"]).startswith("RET-")


def test_buat_pengajuan_retur_pesanan_tidak_ditemukan():
    hasil = buat_pengajuan_retur("SM-9999", "Salah ukuran", "XL")
    assert hasil["sukses"] is False


def test_buat_pengajuan_retur_ditolak_jika_pesanan_belum_selesai():
    hasil = buat_pengajuan_retur("SM-1001", "Ukuran kebesaran", "S")
    assert hasil["sukses"] is False
    assert "Dalam Pengiriman" in hasil["error"]


def test_buat_pengajuan_retur_ditolak_jika_melewati_14_hari():
    # SM-1003 diterima 25 hari sebelum tanggal acuan (melewati batas 14 hari)
    hasil = buat_pengajuan_retur("SM-1003", "Resleting rusak")
    assert hasil["sukses"] is False
    assert "14 hari" in hasil["error"]


def test_buat_pengajuan_retur_ditolak_jika_ganda():
    assert buat_pengajuan_retur("SM-1002", "Kekecilan", "XL")["sukses"] is True
    kedua = buat_pengajuan_retur("SM-1002", "Kekecilan", "XL")
    assert kedua["sukses"] is False
    assert "sedang diproses" in kedua["error"]


def test_buat_pengajuan_retur_ditolak_jika_ukuran_baru_tidak_ada_stok():
    hasil = buat_pengajuan_retur("SM-1002", "Kekecilan", "XXL")
    assert hasil["sukses"] is False
    assert "tidak tersedia" in hasil["error"]


def test_data_simulasi_nama_produk_konsisten_dengan_katalog(db_sementara):
    """Setiap item pesanan harus ada di katalog stok dengan nama & ukuran yang identik."""
    conn = mcp_server.get_db_connection(db_sementara)
    try:
        yatim = conn.execute(
            """
            SELECT p.id_pesanan, p.item, p.ukuran FROM pesanan p
            LEFT JOIN stok_produk s ON s.nama_produk = p.item AND s.ukuran = p.ukuran
            WHERE s.kode_produk IS NULL
            """
        ).fetchall()
        status = {r[0] for r in conn.execute("SELECT DISTINCT status FROM pesanan")}
        jumlah_pesanan = conn.execute("SELECT COUNT(*) FROM pesanan").fetchone()[0]
    finally:
        conn.close()

    assert [tuple(r) for r in yatim] == []
    assert jumlah_pesanan >= 20
    assert status == {"Menunggu Pembayaran", "Dikemas", "Dalam Pengiriman", "Selesai", "Dibatalkan"}


def test_retur_sm1002_tetap_valid_kapan_pun_database_dibuat(tmp_path, monkeypatch):
    """Regresi: tanggal data relatif terhadap hari ini, jadi skenario demo tidak kedaluwarsa."""
    for acuan in (date(2026, 12, 25), date(2027, 6, 1)):
        db = tmp_path / f"sm_{acuan}.db"
        init_database(db, hari_ini=acuan)
        monkeypatch.setattr(mcp_server, "DB_PATH", db)
        monkeypatch.setattr(mcp_server, "_hari_ini", lambda a=acuan: a)
        assert buat_pengajuan_retur("SM-1002", "Kekecilan", "XL")["sukses"] is True


def test_database_dibuat_otomatis_jika_belum_ada(tmp_path, monkeypatch):
    """Pada clone baru file .db belum ada; server harus membuatnya, bukan error 'no such table'."""
    db_baru = tmp_path / "belum_ada" / "sekolahmart.db"
    monkeypatch.setattr(mcp_server, "DB_PATH", db_baru)
    hasil = cek_status_pesanan("SM-1001")
    assert db_baru.exists()
    assert hasil["sukses"] is True
    assert hasil["data"]["status"] == "Dalam Pengiriman"


def test_cek_stok_menolak_wildcard():
    hasil = cek_stok("%", "XL")
    assert hasil["sukses"] is False


def test_validasi_argumen_mcp_tipe_salah_dan_kurang():
    async def _cek():
        async with FastMCPClient(store_mcp_server) as client:
            salah_tipe = await client.call_tool(
                "cek_status_pesanan", {"id_pesanan": 1002}, raise_on_error=False
            )
            kurang = await client.call_tool("cek_stok", {"nama_produk": "Celana"}, raise_on_error=False)
            assert salah_tipe.is_error is True
            assert kurang.is_error is True

    asyncio.run(_cek())


def test_cari_sop_relevan_sinonim_dan_out_of_domain():
    assert SIMILARITY_THRESHOLD == 0.35

    sop_ada = cari_sop("syarat tukar ukuran seragam retur berapa hari")
    assert sop_ada["ditemukan"] is True
    assert len(sop_ada["hasil"]) >= 1
    assert "source_file" in sop_ada["hasil"][0]

    sop_grosir = cari_sop("Mau beli pulpen 500 buah buat dijual lagi")
    assert sop_grosir["ditemukan"] is True
    assert sop_grosir["hasil"][0]["source_file"] == "kebijakan_grosir.txt"

    sop_luar = cari_sop("resep nasi goreng dan ramalan cuaca besok")
    assert sop_luar["ditemukan"] is False


def test_interoperabilitas_protokol_fastmcp_client():
    async def _cek_mcp():
        async with FastMCPClient(store_mcp_server) as client:
            tools = await client.list_tools()
            names = {t.name for t in tools}
            assert {"cek_status_pesanan", "cek_stok", "buat_pengajuan_retur"} <= names

            res = await client.call_tool("cek_status_pesanan", {"id_pesanan": "SM-1002"})
            assert res.is_error is False
            assert res.structured_content["sukses"] is True
            assert res.structured_content["data"]["id_pesanan"] == "SM-1002"

    asyncio.run(_cek_mcp())


class _DummyModels:
    def __init__(self, responses):
        self._responses = list(responses)
        self.configs = []

    def generate_content(self, model, contents, config):
        self.configs.append((model, config))
        return self._responses.pop(0)


class _DummyGenAIClient:
    def __init__(self, responses):
        self.models = _DummyModels(responses)


def _resp_tool_call(name: str, args: dict, thought_text: str = ""):
    parts = []
    if thought_text:
        parts.append(SimpleNamespace(text=thought_text, thought=True, function_call=None))
    parts.append(SimpleNamespace(text=None, function_call=SimpleNamespace(name=name, args=args)))
    return SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model", parts=parts))])


def _resp_text(text: str):
    return SimpleNamespace(
        candidates=[
            SimpleNamespace(
                content=types.Content(role="model", parts=[types.Part.from_text(text=text)])
            )
        ]
    )


def test_react_agent_multi_langkah_dan_self_correction(monkeypatch):
    assert DEFAULT_MODEL == "gemini-3.5-flash-lite"
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    # Skenario:
    # 1) Model panggil cek_status_pesanan dengan ID salah ("1002") -> gagal validasi MCP
    # 2) Model melakukan self-correction ke "SM-1002" -> sukses lewat protokol MCP
    # 3) Model memanggil cari_sop (RAG) -> dapat aturan tukar ukuran + sitasi
    # 4) Model menyintesis Final Answer berdasar hasil observasi
    dummy_client = _DummyGenAIClient(
        [
            _resp_tool_call("cek_status_pesanan", {"id_pesanan": "1002"}, "Cek status pesanan pelanggan."),
            _resp_tool_call("cek_status_pesanan", {"id_pesanan": "SM-1002"}, "Format ID salah, perbaiki ke SM-1002."),
            _resp_tool_call("cari_sop", {"query": "penukaran ukuran seragam"}, "Cari SOP tukar ukuran."),
            _resp_text("Pesanan SM-1002 sudah Selesai dan memenuhi syarat retur 14 hari [Sumber: sop_tukar_ukuran.txt, chunk #0]."),
        ]
    )

    agen = EduDeskAgent(client=dummy_client, verbose=False)
    jawaban = agen.ask("Pesanan 1002 bisa tukar ukuran?")

    assert "SM-1002" in jawaban
    assert "sop_tukar_ukuran.txt" in jawaban
    assert len(agen.last_trace) == 4
    assert agen.last_trace[0]["observations"][0]["result"]["sukses"] is False
    assert agen.last_trace[1]["observations"][0]["result"]["sukses"] is True
    assert agen.last_trace[1]["actions"][0]["protocol"] == "MCP"
    assert agen.last_trace[2]["actions"][0]["protocol"] == "RAG"
    assert agen.last_trace[2]["observations"][0]["result"]["ditemukan"] is True

    # Pastikan automatic_function_calling dimatikan, thought diminta, dan model memakai DEFAULT_MODEL
    model_used, cfg = dummy_client.models.configs[0]
    assert model_used == DEFAULT_MODEL
    assert cfg.automatic_function_calling.disable is True
    assert cfg.thinking_config.include_thoughts is True


def test_react_agent_berhenti_aman_pada_batas_iterasi():
    dummy_client = _DummyGenAIClient(
        [
            _resp_tool_call("cek_status_pesanan", {"id_pesanan": "SM-1002"}),
            _resp_tool_call("cek_status_pesanan", {"id_pesanan": "SM-1002"}),
        ]
    )
    agen = EduDeskAgent(client=dummy_client, max_iterations=2, verbose=False)
    jawaban = agen.ask("Cek pesanan saya terus")
    assert "lebih dari 2 langkah" in jawaban
    assert len(agen.last_trace) == 2

# ---------------------------------------------------------------------------
# Ketahanan terhadap gangguan server Gemini (retry otomatis & pesan error jelas)
# ---------------------------------------------------------------------------
from google.genai import errors as genai_errors

from edudesk_ai_sekolahmart.agent_core import _klasifikasi_error_api


def _galat_gemini(kode: int, status: str, pesan: str = "galat simulasi"):
    kelas = genai_errors.ServerError if kode >= 500 else genai_errors.ClientError
    return kelas(kode, {"error": {"code": kode, "message": pesan, "status": status}})


class _ModelsDenganGalat:
    """Melempar galat dari daftar `galat` lebih dulu, lalu mengembalikan `respons`."""

    def __init__(self, galat, respons=None):
        self._galat = list(galat)
        self._respons = list(respons or [])
        self.jumlah_panggilan = 0

    def generate_content(self, model, contents, config):
        self.jumlah_panggilan += 1
        if self._galat:
            raise self._galat.pop(0)
        return self._respons.pop(0)


def _agen_dengan_galat(galat, respons=None, **kw):
    models = _ModelsDenganGalat(galat, respons)
    agen = EduDeskAgent(client=SimpleNamespace(models=models), verbose=False, retry_delays=(0, 0), **kw)
    return agen, models


def test_retry_otomatis_pulih_setelah_503_sementara():
    sibuk = _galat_gemini(503, "UNAVAILABLE", "This model is currently experiencing high demand.")
    agen, models = _agen_dengan_galat([sibuk, sibuk], [_resp_text("Halo, ada yang bisa dibantu?")])

    jawaban = agen.ask("Halo")

    assert jawaban == "Halo, ada yang bisa dibantu?"
    assert models.jumlah_panggilan == 3
    assert not any("error" in langkah for langkah in agen.last_trace)


def test_503_terus_menerus_menghasilkan_pesan_jelas_dan_jejak_error():
    sibuk = _galat_gemini(503, "UNAVAILABLE", "This model is currently experiencing high demand.")
    agen, models = _agen_dengan_galat([sibuk, sibuk, sibuk])

    jawaban = agen.ask("Cek pesanan SM-1002")

    assert models.jumlah_panggilan == 3
    assert "sedang sibuk" in jawaban and "3 kali" in jawaban
    assert agen.last_trace[-1]["error"]["jenis"] == "server_sibuk"
    assert agen.last_trace[-1]["error"]["kode"] == 503
    assert agen.history == []  # memori dikembalikan seperti sebelum pesan gagal


def test_galat_permanen_tidak_dicoba_ulang():
    tidak_ada = _galat_gemini(404, "NOT_FOUND", "models/gemini-x is not found")
    agen, models = _agen_dengan_galat([tidak_ada])

    jawaban = agen.ask("Halo")

    assert models.jumlah_panggilan == 1
    assert "GEMINI_MODEL" in jawaban


def test_klasifikasi_jenis_galat_gemini():
    import httpx

    assert _klasifikasi_error_api(_galat_gemini(503, "UNAVAILABLE")) == "server_sibuk"
    assert _klasifikasi_error_api(_galat_gemini(500, "INTERNAL")) == "server_sibuk"
    assert _klasifikasi_error_api(_galat_gemini(429, "RESOURCE_EXHAUSTED")) == "kuota"
    assert _klasifikasi_error_api(_galat_gemini(400, "INVALID_ARGUMENT", "API_KEY_INVALID")) == "api_key"
    assert _klasifikasi_error_api(_galat_gemini(403, "PERMISSION_DENIED")) == "api_key"
    assert _klasifikasi_error_api(_galat_gemini(404, "NOT_FOUND")) == "model"
    assert _klasifikasi_error_api(httpx.ReadTimeout("timeout")) == "timeout"
    assert _klasifikasi_error_api(httpx.ConnectTimeout("connect")) == "koneksi"
    assert _klasifikasi_error_api(httpx.ConnectError("refused")) == "koneksi"

    # google-genai terbaru memakai httpx2: kelas berbeda, nama sama -> tetap dikenali
    class TimeoutException(Exception): ...
    class ReadTimeout(TimeoutException): ...
    assert _klasifikasi_error_api(ReadTimeout("The read operation timed out")) == "timeout"
    assert _klasifikasi_error_api(ValueError("lain")) == "lainnya"



def test_timeout_tidak_dicoba_ulang_dan_pesannya_jelas():
    import httpx

    agen, models = _agen_dengan_galat([httpx.ReadTimeout("The read operation timed out")], model_cadangan=None)
    jawaban = agen.ask("Halo")
    assert models.jumlah_panggilan == 1
    assert "tidak merespons dalam 60 detik" in jawaban


# ---------------------------------------------------------------------------
# Peralihan otomatis ke model cadangan saat model utama lambat/sibuk
# ---------------------------------------------------------------------------
class _ModelsPerModel:
    """Perilaku per nama model: Exception dilempar, 'lambat' = tidur, selain itu respons teks."""

    def __init__(self, perilaku):
        self.perilaku = perilaku
        self.dipanggil: list[str] = []

    def generate_content(self, model, contents, config):
        import time as _time

        self.dipanggil.append(model)
        aksi = self.perilaku[model]
        if isinstance(aksi, Exception):
            raise aksi
        if aksi == "lambat":
            _time.sleep(1.0)
            return _resp_text("jawaban terlambat dari model utama")
        return _resp_text(aksi)


def _agen_dua_model(perilaku, **kw):
    models = _ModelsPerModel(perilaku)
    agen = EduDeskAgent(
        client=SimpleNamespace(models=models), verbose=False, retry_delays=(0, 0),
        model_name="utama", model_cadangan="cadangan", **kw,
    )
    return agen, models


def test_model_sibuk_langsung_beralih_ke_cadangan_tanpa_jeda():
    sibuk = _galat_gemini(503, "UNAVAILABLE", "high demand")
    agen, models = _agen_dua_model({"utama": sibuk, "cadangan": "Halo dari cadangan"})
    agen.retry_delays = (60, 60)  # jeda retry tidak boleh dipakai saat beralih model

    events = list(agen.ask_stream("Halo", stream=False))

    assert models.dipanggil == ["utama", "cadangan"]
    ganti = next(e for e in events if e["tipe"] == "retry")
    assert ganti["jenis"] == "ganti_model" and ganti["dari"] == "utama" and ganti["ke"] == "cadangan"
    assert events[-1] == {"tipe": "final", "teks": "Halo dari cadangan"}
    assert agen.last_trace[-1]["model"] == "cadangan"

    # Pesan berikutnya langsung memakai cadangan (model utama sedang dalam masa pemulihan)
    assert agen.ask("Lagi") == "Halo dari cadangan"
    assert models.dipanggil == ["utama", "cadangan", "cadangan"]


def test_model_utama_lambat_dialihkan_setelah_batas_respons_pertama():
    import time as _time

    agen, models = _agen_dua_model(
        {"utama": "lambat", "cadangan": "Jawaban cepat"}, batas_respons_pertama=0.2
    )
    mulai = _time.perf_counter()
    jawaban = agen.ask("Halo")

    assert jawaban == "Jawaban cepat"
    assert _time.perf_counter() - mulai < 0.9  # tidak menunggu model utama selesai (1 detik)
    assert models.dipanggil == ["utama", "cadangan"]
    assert agen.last_trace[-1]["model"] == "cadangan"


def test_model_utama_sehat_tetap_dipakai():
    agen, models = _agen_dua_model({"utama": "Halo dari utama", "cadangan": "x"})
    assert agen.ask("Halo") == "Halo dari utama"
    assert models.dipanggil == ["utama"]
    assert agen.last_trace[-1]["model"] == "utama"


def test_galat_permanen_tidak_memicu_peralihan_model():
    tidak_ada = _galat_gemini(404, "NOT_FOUND", "models/utama is not found")
    agen, models = _agen_dua_model({"utama": tidak_ada, "cadangan": "x"})
    jawaban = agen.ask("Halo")
    assert models.dipanggil == ["utama"]
    assert "GEMINI_MODEL" in jawaban


def test_model_cadangan_sama_dengan_utama_dianggap_tidak_ada():
    agen = EduDeskAgent(
        client=SimpleNamespace(models=_ModelsPerModel({})), verbose=False,
        model_name="m", model_cadangan="m",
    )
    assert agen.model_cadangan is None
