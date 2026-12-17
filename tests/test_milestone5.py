"""test_milestone5.py - Pengujian Milestone 5: streaming, human-in-the-loop, dan dashboard Gradio.

Gemini disimulasikan (tidak memakai kuota API); server FastMCP, SQLite, dan ChromaDB yang dipakai asli.
"""

import importlib.util
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import gradio as gr
import pytest
from google.genai import errors as genai_errors
from google.genai import types

from edudesk_ai_sekolahmart import mcp_server
from edudesk_ai_sekolahmart.agent_core import EduDeskAgent
from edudesk_ai_sekolahmart.init_db import init_database

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
_spec = importlib.util.spec_from_file_location("edudesk_app", APP_PATH)
app = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(app)

TANGGAL_UJI = date(2026, 12, 10)


@pytest.fixture(autouse=True)
def db_sementara(tmp_path, monkeypatch):
    db_tes = tmp_path / "sekolahmart_test.db"
    init_database(db_tes, hari_ini=TANGGAL_UJI)
    monkeypatch.setattr(mcp_server, "DB_PATH", db_tes)
    monkeypatch.setattr(mcp_server, "_hari_ini", lambda: TANGGAL_UJI)
    return db_tes


# ---------------------------------------------------------------------------
# Simulasi Gemini (streaming)
# ---------------------------------------------------------------------------
def _potongan(*parts):
    return SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model", parts=list(parts)))])


def _teks(t, thought=False):
    p = types.Part.from_text(text=t)
    if thought:
        p.thought = True
    return p


def _panggil(nama, **args):
    return types.Part(function_call=types.FunctionCall(name=nama, args=args))


class _ModelsStream:
    """Setiap item skrip = daftar potongan stream untuk satu panggilan model, atau Exception."""

    def __init__(self, skrip):
        self._skrip = list(skrip)
        self.panggilan = 0

    def generate_content_stream(self, model, contents, config):
        self.panggilan += 1
        item = self._skrip.pop(0)
        if isinstance(item, Exception):
            raise item
        return iter(item)

    def generate_content(self, model, contents, config):  # dipakai ask() non-stream
        potongan = list(self.generate_content_stream(model, contents, config))
        semua = [p for c in potongan for p in c.candidates[0].content.parts]
        return _potongan(*semua)


def _agen(skrip, **kw):
    models = _ModelsStream(skrip)
    agen = EduDeskAgent(client=SimpleNamespace(models=models), verbose=False, retry_delays=(0, 0), **kw)
    return agen, models


def _jumlah_retur(db):
    conn = mcp_server.get_db_connection(db)
    try:
        return conn.execute("SELECT COUNT(*) FROM pengajuan_retur").fetchone()[0]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Agen: streaming token
# ---------------------------------------------------------------------------
def test_ask_stream_mengalirkan_token_bertahap_setelah_tool():
    agen, _ = _agen(
        [
            [_potongan(_teks("Perlu cek status pesanan.", thought=True), _panggil("cek_status_pesanan", id_pesanan="SM-1002"))],
            [_potongan(_teks("Pesanan ")), _potongan(_teks("SM-1002 ")), _potongan(_teks("sudah Selesai."))],
        ]
    )

    events = list(agen.ask_stream("Cek SM-1002"))
    tipe = [e["tipe"] for e in events]

    assert [e["teks"] for e in events if e["tipe"] == "token"] == ["Pesanan ", "SM-1002 ", "sudah Selesai."]
    assert tipe.index("thought") < tipe.index("action") < tipe.index("observation") < tipe.index("token")
    assert events[-1] == {"tipe": "final", "teks": "Pesanan SM-1002 sudah Selesai."}
    obs = next(e for e in events if e["tipe"] == "observation")
    assert obs["result"]["sukses"] is True and obs["durasi"] >= 0
    assert [k.role for k in agen.history] == ["user", "model", "user", "model"]


def test_stream_dicoba_ulang_saat_server_sibuk_sebelum_token():
    sibuk = genai_errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})
    agen, models = _agen([sibuk, [_potongan(_teks("Halo!"))]])

    events = list(agen.ask_stream("Halo"))

    assert models.panggilan == 2
    assert any(e["tipe"] == "retry" and e["kode"] == 503 for e in events)
    assert events[-1]["teks"] == "Halo!"


# ---------------------------------------------------------------------------
# Agen: human-in-the-loop
# ---------------------------------------------------------------------------
_RETUR = dict(id_pesanan="SM-1002", alasan="Kekecilan", ukuran_baru="XL")


def test_aksi_pengubah_data_ditahan_sampai_disetujui(db_sementara):
    agen, _ = _agen(
        [
            [_potongan(_panggil("buat_pengajuan_retur", **_RETUR))],
            [_potongan(_teks("Mohon konfirmasi pengajuan tukar ke XL."))],
            # giliran 2 (pelanggan membalas "ya")
            [_potongan(_panggil("buat_pengajuan_retur", **_RETUR))],
            [_potongan(_teks("Pengajuan berhasil: RET-1."))],
        ],
        wajib_konfirmasi=True,
    )

    events = list(agen.ask_stream("Tolong tukar SM-1002 ke XL"))
    assert any(e["tipe"] == "konfirmasi" for e in events)
    assert agen.aksi_menunggu == {"tool": "buat_pengajuan_retur", "args": _RETUR}
    assert _jumlah_retur(db_sementara) == 0  # data belum berubah

    events = list(agen.ask_stream("Ya, lanjutkan"))
    obs = next(e for e in events if e["tipe"] == "observation")
    assert obs["result"]["sukses"] is True and obs["result"]["id_tiket"] == "RET-1"
    assert agen.aksi_menunggu is None
    assert _jumlah_retur(db_sementara) == 1


def test_pembatalan_dan_balasan_bukan_persetujuan_tidak_memberi_izin(db_sementara):
    agen, _ = _agen(
        [
            [_potongan(_panggil("buat_pengajuan_retur", **_RETUR))],
            [_potongan(_teks("Mohon konfirmasi."))],
            [_potongan(_panggil("buat_pengajuan_retur", **_RETUR))],
            [_potongan(_teks("Baik, menunggu keputusan Anda."))],
        ],
        wajib_konfirmasi=True,
    )
    list(agen.ask_stream("Tukar SM-1002 ke XL"))
    agen.batalkan_aksi()
    assert agen.aksi_menunggu is None

    events = list(agen.ask_stream("nanti dulu, saya pikir-pikir"))
    assert any(e["tipe"] == "konfirmasi" for e in events)  # tetap ditahan
    assert _jumlah_retur(db_sementara) == 0


def test_cli_tanpa_konfirmasi_tetap_menjalankan_aksi(db_sementara):
    agen, _ = _agen(
        [[_potongan(_panggil("buat_pengajuan_retur", **_RETUR))], [_potongan(_teks("Selesai."))]]
    )
    assert agen.ask("Tukar SM-1002 ke XL") == "Selesai."
    assert _jumlah_retur(db_sementara) == 1


def test_proses_dihentikan_memulihkan_memori_percakapan():
    agen, _ = _agen(
        [[_potongan(_panggil("cek_status_pesanan", id_pesanan="SM-1002"))], [_potongan(_teks("x"))]]
    )
    gen = agen.ask_stream("Cek SM-1002")
    next(gen)  # agen sudah mulai bekerja
    gen.close()  # pengguna menekan Hentikan
    assert agen.history == []
    assert agen.jumlah_giliran == 0


# ---------------------------------------------------------------------------
# Dashboard Gradio (app.py)
# ---------------------------------------------------------------------------
def _jalankan(gen):
    hasil = None
    for hasil in gen:
        pass
    return hasil


def test_dashboard_multi_turn_streaming_sitasi_dan_persetujuan(db_sementara):
    agen, _ = _agen(
        [
            # Giliran 1: cek status + SOP (multi-langkah)
            [_potongan(_teks("Cek pesanan dulu.", thought=True), _panggil("cek_status_pesanan", id_pesanan="SM-1002"))],
            [_potongan(_panggil("cari_sop", query="syarat tukar ukuran seragam"))],
            [_potongan(_teks("Pesanan SM-1002 Selesai. ")), _potongan(_teks("Bisa ditukar maks 14 hari."))],
            # Giliran 2: ajukan retur -> ditahan
            [_potongan(_panggil("buat_pengajuan_retur", **_RETUR))],
            [_potongan(_teks("Silakan setujui pengajuan tukar ukuran ke XL."))],
            # Persetujuan lewat tombol
            [_potongan(_panggil("buat_pengajuan_retur", **_RETUR))],
            [_potongan(_teks("Pengajuan RET-1 berhasil dibuat."))],
        ],
        wajib_konfirmasi=True,
    )

    semua = list(app.stream_chat("SM-1002 kekecilan, apa syarat tukar ukuran?", [], agen))
    riwayat, teks, agen_out, sumber, alat, jejak, hitl, hitl_md, sesi, maskot, _, kirim, hentikan = semua[-1]
    # routing dikirim sekali di awal giliran (tidak diulang setiap token)
    rute = next(k[10] for k in semua if isinstance(k[10], str))
    # Kolom input dikosongkan sekali saat pesan diambil; pembaruan stream sesudahnya tidak
    # menyentuhnya, agar pesan berikutnya yang sedang diketik pelanggan tidak terhapus.
    assert semua[0][1] == ""
    assert all(k[1] == app.gr.update() for k in semua[1:])
    assert teks == app.gr.update() and agen_out is agen
    # Selama bekerja: Kirim nonaktif & Hentikan tampil; setelah selesai: sebaliknya
    assert all(k[11]["interactive"] is False and k[12]["visible"] is True for k in semua[:-1])
    assert kirim["interactive"] is True and hentikan["visible"] is False
    assert riwayat[0] == {"role": "user", "content": "SM-1002 kekecilan, apa syarat tukar ukuran?"}
    jejak_msg = riwayat[1]
    assert jejak_msg["metadata"]["status"] == "done" and "duration" in jejak_msg["metadata"]
    assert "Action 1" in jejak_msg["content"] and "Action 2" in jejak_msg["content"]
    assert "Final Answer" in jejak_msg["content"]
    # Kartu detail pesanan (data SQLite asli) tampil sebelum jawaban agen
    assert "Detail Pesanan SM-1002" in riwayat[2]["content"] and "order-card" in riwayat[2]["content"]
    assert riwayat[3] == {"role": "assistant", "content": "Pesanan SM-1002 Selesai. Bisa ditukar maks 14 hari."}
    # Kartu rujukan SOP ikut tampil di dalam obrolan, tepat di bawah jawaban (grounding interaktif)
    assert 'class="rujukan"' in riwayat[4]["content"] and "<details" in riwayat[4]["content"]
    assert "sop_tukar_ukuran.txt" in riwayat[4]["content"]
    assert "sop_tukar_ukuran.txt" in sumber and "src-card" in sumber
    assert "cek_status_pesanan" in alat and "Sukses" in alat
    assert len(jejak) == 3 and hitl["visible"] is False
    assert "1 giliran tersimpan" in sesi
    assert 'data-ekspresi="senang"' in maskot  # maskot ikut berubah ekspresi
    assert "Jalur: L2 Transaksi" in rute  # routing CSP/UCS Milestone 1-2

    keluar = _jalankan(app.stream_chat("Tolong ajukan tukar ke XL", riwayat, agen))
    riwayat, hitl, hitl_md, maskot = keluar[0], keluar[6], keluar[7], keluar[9]
    assert 'data-ekspresi="menunggu"' in maskot and "Slip Persetujuan" in hitl_md
    assert hitl["visible"] is True
    assert "buat_pengajuan_retur" in hitl_md and "SM-1002" in hitl_md
    assert _jumlah_retur(db_sementara) == 0

    riwayat, _, _, _, alat, _, hitl, _, sesi, _, rute, *_ = _jalankan(app.setujui_aksi(riwayat, agen))
    assert rute == app.gr.update()  # persetujuan tidak menghitung ulang routing
    assert hitl["visible"] is False
    assert riwayat[-1]["content"] == "Pengajuan RET-1 berhasil dibuat."
    assert _jumlah_retur(db_sementara) == 1
    assert "3 giliran tersimpan" in sesi  # memori multi-turn terjaga


def test_dashboard_tanpa_api_key_tidak_crash(monkeypatch):
    monkeypatch.setattr(app, "_buat_agen", lambda **_: (None, "⚠️ GEMINI_API_KEY belum ditemukan."))
    riwayat, *_ = _jalankan(app.stream_chat("Halo", [], None))
    assert riwayat[-1]["role"] == "assistant" and "GEMINI_API_KEY" in riwayat[-1]["content"]


def test_dashboard_menangani_exception_tak_terduga():
    class _AgenRusak:
        last_trace = []
        aksi_menunggu = None
        model_name = "x"
        jumlah_giliran = 0

        def ask_stream(self, pesan):
            yield {"tipe": "action", "step": 1, "tool": "cek_stok", "protocol": "MCP", "args": {}}
            raise RuntimeError("koneksi putus")

    riwayat, *_ = _jalankan(app.stream_chat("Cek stok", [], _AgenRusak()))
    assert "kendala" in riwayat[-1]["content"].lower()
    assert riwayat[1]["metadata"]["status"] == "done"


def test_dashboard_menampilkan_error_api_dengan_jelas():
    sibuk = genai_errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})
    agen, _ = _agen([sibuk, sibuk, sibuk])
    riwayat, *_ = _jalankan(app.stream_chat("Halo", [], agen))
    assert "sedang sibuk" in riwayat[-1]["content"]
    assert "Error API" in riwayat[1]["content"] and "percobaan ke-" in riwayat[1]["content"]


def test_render_sumber_aman_dari_html_dan_menampilkan_skor():
    html_out = app.render_sumber(
        [{"source_file": "x.txt", "chunk_index": 2, "score": 0.61, "content": "<script>alert(1)</script>", "judul": "SOP X"}]
    )
    assert "<script>" not in html_out and "&lt;script&gt;" in html_out
    assert "0.610" in html_out and "width:61%" in html_out
    assert "Belum ada dokumen" in app.render_sumber([])


def test_ringkas_observasi():
    assert "menunggu konfirmasi persetujuan" in app._ringkas_observasi(
        "buat_pengajuan_retur", {"menunggu_konfirmasi": True}
    ).lower()
    assert "di luar domain" in app._ringkas_observasi(
        "cari_sop", {"ditemukan": False, "skor_tertinggi": 0.2, "threshold": 0.35}
    )
    assert app._ringkas_observasi("cek_stok", {"sukses": False, "error": "tidak ditemukan"}).startswith("[ERR]")


def test_tombol_hentikan_menutup_jejak_pending():
    riwayat, maskot = app.tandai_dihentikan(
        [{"role": "user", "content": "x"}, {"role": "assistant", "content": "…", "metadata": {"title": "t", "status": "pending"}}]
    )
    assert riwayat[1]["metadata"]["status"] == "done"
    assert "dihentikan" in riwayat[-1]["content"]


def test_skenario_demo_memakai_format_id_sm():
    gabungan = " ".join(app.SAMPLE_PROMPTS)
    assert "SM-1002" in gabungan and "BC-" not in gabungan


def test_build_app_dengan_status_sistem():
    demo = app.build_app({"LLM": (True, "gemini-3.5-flash"), "Database": (False, "gagal")})
    assert isinstance(demo, gr.Blocks)
    assert 'class="chip off"' in app.render_status_sistem({"Database": (False, "gagal")})


def test_stream_gagal_tak_terduga_dialihkan_ke_non_stream():
    class _ModelsStreamRusak(_ModelsStream):
        def generate_content_stream(self, model, contents, config):
            self.panggilan += 1
            raise RuntimeError("perilaku stream tak terduga")

        def generate_content(self, model, contents, config):
            return _potongan(_teks("Jawaban mode biasa."))

    models = _ModelsStreamRusak([])
    agen = EduDeskAgent(client=SimpleNamespace(models=models), verbose=False, retry_delays=(0, 0))

    events = list(agen.ask_stream("Halo"))

    assert any(e["tipe"] == "retry" and e["jenis"] == "fallback_non_stream" for e in events)
    assert events[-1] == {"tipe": "final", "teks": "Jawaban mode biasa."}
    riwayat, *_ = _jalankan(app.stream_chat("Halo", [], EduDeskAgent(
        client=SimpleNamespace(models=_ModelsStreamRusak([])), verbose=False, retry_delays=(0, 0))))
    assert "beralih ke mode standar" in riwayat[1]["content"]
    assert riwayat[-1]["content"] == "Jawaban mode biasa."


def test_riwayat_membaca_isi_pesan_format_gradio_6():
    # Gradio 6 mengirim isi pesan sebagai daftar bagian, bukan string
    riwayat = [{"role": "user", "content": [{"type": "text", "text": "SM-1002"}]}]
    assert app._pertanyaan(riwayat) == ["SM-1002"]
    assert app.judul_sesi(riwayat) == "Pesanan SM-1002"
    assert app.judul_sesi([{"role": "user", "content": "Bagaimana cara retur ukuran?"}]) == "Bagaimana cara retur ukuran?"
    assert app.judul_sesi([]) == "Percakapan baru"


def test_simpan_dan_muat_sesi_riwayat():
    class _Agen:
        last_trace = []
        aksi_menunggu = None
        model_name = "x"
        jumlah_giliran = 1
        _pesanan_terakhir = {"id_pesanan": "SM-1002", "item": "Celana Seragam SMP Biru", "ukuran": "L"}

    agen = _Agen()
    riwayat = [{"role": "user", "content": "Cek SM-1002"}, {"role": "assistant", "content": "Selesai."}]
    daftar, aktif, radio, judul, saran, *_ = app.simpan_sesi(riwayat, agen, [], None)
    assert aktif == "1" and len(daftar) == 1 and "Pesanan SM-1002" in judul
    assert radio["choices"][0][1] == "1"
    assert "ukuran XL" in saran[1]  # saran lanjutan mengikuti ukuran pesanan (L -> XL)
    # label chip aksi = keluaran gr.update yang punya "value" (urutannya bisa bertambah)
    assert "Ajukan tukar ukuran" in [x["value"] for x in _ if isinstance(x, dict) and "value" in x]

    # giliran berikutnya memperbarui sesi yang sama, bukan membuat sesi baru
    daftar, aktif, *_ = app.simpan_sesi(riwayat + [{"role": "user", "content": "lagi"}], agen, daftar, aktif)
    assert len(daftar) == 1

    hasil = app.muat_sesi("1", daftar)
    assert hasil[0][-1]["content"] == "lagi" and hasil[1] is agen and hasil[2] == "1"


def test_kartu_pesanan_aman_dan_lengkap():
    kartu = app.render_kartu_pesanan(
        {"id_pesanan": "SM-1002", "nama_pelanggan": "<b>Siti</b>", "item": "Celana", "ukuran": "L", "jumlah": 1,
         "total_harga": 95000, "status": "Selesai", "tanggal_pesan": "2026-12-08", "tanggal_terima": None,
         "kurir": "J&T Express", "no_resi": "JT1", "kota_tujuan": "Medan"}
    )
    assert "&lt;b&gt;Siti" in kartu and "<b>Siti" not in kartu
    assert "Rp95.000" in kartu and "8 Desember 2026" in kartu and "Belum diterima" in kartu
    assert 'class="stempel selesai">SELESAI' in kartu  # stempel miring menggantikan badge


def test_daftar_dokumen_sop_untuk_tab_sop():
    dokumen = app.daftar_dokumen_sop()
    assert len(dokumen) >= 10
    assert any("SOP" in judul and berkas == "sop_tukar_ukuran.txt" for judul, _, berkas in dokumen)


def test_routing_csp_ucs_milestone_1_2():
    from edudesk_ai_sekolahmart.routing import rutekan_pesan

    cek = rutekan_pesan("Halo, tolong cek status pesanan SM-1002 saya.")
    assert cek.level == "L2" and cek.label == "Transaksi"
    assert cek.jalur == ["Diterima", "Level_1", "Level_2", "Selesai"] and cek.estimasi_menit == 32
    assert "," in cek.confidence_id  # koma desimal ala Indonesia

    luar = rutekan_pesan("Bagaimana cara membuat kue bolu pandan yang empuk?")
    assert luar.level == "L1" and luar.confidence < 0.6  # confidence rendah -> L3 dicoret oleh CSP

    cacat = rutekan_pesan("Saya mau retur tas dari pesanan SM-1003 karena resletingnya rusak.")
    assert cacat.kategori == "Cacat_Produk" and cacat.level != "L1"  # C_kategori Milestone 2

    # tanpa ID pesanan: pertanyaan aturan -> L1 (SOP), permintaan aksi -> L2 (transaksi)
    assert rutekan_pesan("Apa syarat tukar ukuran seragam?").level == "L1"
    assert rutekan_pesan("Tolong ajukan tukar ke XL").level == "L2"

    html_rute = app.render_routing(cek)
    assert "Jalur: L2 Transaksi" in html_rute and 'class="tepi aktif"' in html_rute


def test_banner_musiman_dan_chip_retur():
    from datetime import date

    assert "tahun ajaran baru" in app.banner_musiman(date(2026, 7, 10)).lower()
    assert "semester genap" in app.banner_musiman(date(2026, 12, 16)).lower()
    assert app.banner_musiman(date(2026, 3, 1)) == ""

    class _Agen:
        _konteks_terakhir = "retur"
        _pesanan_terakhir = {"id_pesanan": "SM-1002", "status": "Selesai"}

    label = [x for x, _ in app.hitung_saran(_Agen())]
    assert label[0] == "Lacak resi"  # setelah retur muncul "Lacak resi"


def test_catatan_tempel_dan_maskot():
    catatan = app.render_catatan(
        [{"jenis": "thought", "label": "💭 Thought 1", "isi": "x"}, {"jenis": "action", "label": "🛠️ Action 1", "isi": "y"}]
    )
    assert catatan.count("ct-baris") == 2 and catatan.count(" baru") == 1  # hanya baris terbaru yang dianimasikan
    assert " baru" not in app.render_catatan([{"jenis": "final", "label": "✅", "isi": ""}], selesai=True)
    assert 'id="maskot"' in app.render_maskot("mencari") and 'id="maskot"' not in app.render_maskot(live=False)
    assert "&lt;b&gt;" in app.render_maskot("siaga", "<b>x</b>")


def _teks_user_di_memori(agen):
    return [
        p.text
        for k in agen.history
        if k.role == "user"
        for p in (k.parts or [])
        if getattr(p, "text", None)
    ]


def test_sunting_pesan_terakhir_tidak_menghapus_memori_sebelumnya(db_sementara):
    agen, _ = _agen(
        [
            [_potongan(_panggil("cek_status_pesanan", id_pesanan="SM-1002"))],
            [_potongan(_teks("SM-1002 sudah selesai."))],
            [_potongan(_teks("Ukuran L kekecilan ya."))],
            [_potongan(_teks("Bisa, XL tersedia untuk SM-1002."))],
        ]
    )
    riwayat = _jalankan(app.stream_chat("Cek pesanan SM-1002", [], agen))[0]
    riwayat = _jalankan(app.stream_chat("Ukurannya kekecilan", riwayat, agen))[0]
    assert agen.jumlah_giliran == 2

    keluar = _jalankan(app.kirim_edit_pesan("Kalau ke XL bisa?", riwayat, agen))
    riwayat_baru, agen_baru = keluar[0], keluar[2]
    assert agen_baru is agen  # agen yang sama, bukan dibuat ulang
    # giliran pertama (konteks SM-1002) tetap diingat, giliran yang disunting diganti
    assert _teks_user_di_memori(agen) == ["Cek pesanan SM-1002", "Kalau ke XL bisa?"]
    assert app._pertanyaan(riwayat_baru) == ["Cek pesanan SM-1002", "Kalau ke XL bisa?"]
    assert riwayat_baru[-1]["content"] == "Bisa, XL tersedia untuk SM-1002."


def test_batalkan_giliran_terakhir_pada_memori_kosong():
    agen, _ = _agen([])
    assert agen.batalkan_giliran_terakhir() is False
    assert agen.history == []


def test_ringkasan_percakapan_mencantumkan_alat_yang_dipakai():
    class _Agen:
        jumlah_giliran = 1
        last_trace = [
            {"step": 1, "actions": [{"tool": "cek_status_pesanan", "protocol": "MCP", "args": {}}]},
            {"step": 2, "actions": [{"tool": "cari_sop", "protocol": "RAG", "args": {}},
                                    {"tool": "cek_stok", "protocol": "MCP", "args": {}}]},
            {"step": 3, "actions": []},
        ]

    riwayat = [{"role": "user", "content": "Cek SM-1002"}, {"role": "assistant", "content": "Selesai."}]
    ringkasan = app.buat_ringkasan_percakapan("Pesanan SM-1002", riwayat, _Agen())
    assert "Alat Dipakai : cari_sop, cek_status_pesanan, cek_stok" in ringkasan
    assert "[Pelanggan] Cek SM-1002" in ringkasan and "[EduDesk AI] Selesai." in ringkasan


_SUMBER_UJI = [
    {"source_file": "sop_tukar_ukuran.txt", "chunk_index": 1, "score": 0.71,
     "judul": "SOP Penukaran Ukuran", "content": "Penukaran ukuran maksimal 14 hari <b>setelah</b> diterima."},
    {"source_file": "sop_tukar_ukuran.txt", "chunk_index": 1, "score": 0.71,
     "judul": "SOP Penukaran Ukuran", "content": "duplikat"},
    {"source_file": "faq_umum.txt", "chunk_index": 4, "score": 0.48, "judul": "FAQ", "content": "FAQ umum."},
]


def test_sitasi_dalam_jawaban_menjadi_chip_bernomor():
    teks = app.tautkan_sitasi(
        "Maks 14 hari [Sumber: sop_tukar_ukuran.txt, chunk #1]. Lihat juga [Sumber: faq_umum.txt, chunk #4].",
        _SUMBER_UJI,
    )
    assert teks.count('class="cite"') == 2
    assert '<b class="cite-no">1</b>sop_tukar_ukuran.txt #1' in teks
    assert '<b class="cite-no">2</b>faq_umum.txt #4' in teks  # duplikat tidak menggeser nomor
    assert "&lt;b&gt;setelah" in teks  # cuplikan di tooltip di-escape
    # Sitasi ke dokumen yang tidak diambil tetap tampil, tetapi tanpa nomor
    lain = app.tautkan_sitasi("[Sumber: lain.txt]", _SUMBER_UJI)
    assert 'class="cite"' in lain and "cite-no" not in lain


def test_kartu_rujukan_unik_aman_dan_interaktif():
    rujukan = app.render_rujukan(_SUMBER_UJI)
    assert rujukan.count('<details class="rj-item">') == 2  # potongan ganda dibuang
    assert "<b>setelah</b>" not in rujukan and "&lt;b&gt;setelah" in rujukan
    assert "0.71" in rujukan and "chunk #4" in rujukan
    assert app.render_rujukan([]) == ""


def test_mode_demo_membuka_panel_transparansi():
    rute, tombol, panel, tampil = app.ganti_mode("Demo")
    assert rute["visible"] and tombol["visible"] and panel["visible"] and tampil is True
    rute, tombol, panel, tampil = app.ganti_mode("Pelanggan")
    assert not rute["visible"] and not panel["visible"] and tampil is False


def test_ringkasan_tidak_memuat_kartu_rujukan():
    riwayat = [
        {"role": "user", "content": "Syarat tukar ukuran?"},
        {"role": "assistant", "content": "Maks 14 hari."},
        {"role": "assistant", "content": app.render_rujukan(_SUMBER_UJI)},
    ]
    ringkasan = app.buat_ringkasan_percakapan("Uji", riwayat, None)
    assert "Maks 14 hari." in ringkasan and "Rujukan SOP" not in ringkasan


def _stream_putus_di_tengah(teks_awal, galat):
    """Potongan stream: sebagian jawaban terkirim, lalu server memutus dengan galat."""
    yield _potongan(_teks(teks_awal))
    raise galat


def test_gangguan_di_tengah_stream_dicoba_ulang_dan_teks_setengah_dibuang():
    sibuk = genai_errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})
    agen, models = _agen([
        _stream_putus_di_tengah("Jawaban setengah ", sibuk),
        [_potongan(_teks("Jawaban utuh."))],
    ])

    events = list(agen.ask_stream("Halo"))

    assert models.panggilan == 2
    retry = next(e for e in events if e["tipe"] == "retry")
    assert retry["buang_output"] is True
    assert events[-1] == {"tipe": "final", "teks": "Jawaban utuh."}
    assert [k.role for k in agen.history] == ["user", "model"]

    # Dashboard: teks setengah jadi tidak tertinggal di obrolan
    agen2, _ = _agen([
        _stream_putus_di_tengah("Jawaban setengah ", sibuk),
        [_potongan(_teks("Jawaban utuh."))],
    ])
    riwayat, *_ = _jalankan(app.stream_chat("Halo", [], agen2))
    isi = " ".join(str(m["content"]) for m in riwayat)
    assert "Jawaban setengah" not in isi
    assert riwayat[-1]["content"] == "Jawaban utuh."


def test_judul_room_mengikuti_pesan_yang_disunting_kecuali_nama_manual():
    agen, _ = _agen([])
    awal = [{"role": "user", "content": "Cek status SM-1002"}, {"role": "assistant", "content": "ok"}]
    daftar, aktif, *_ = app.simpan_sesi(awal, agen, [], None)
    assert daftar[0]["judul"] == "Pesanan SM-1002"

    # Pesan satu-satunya disunting menjadi topik lain -> judul ikut berubah
    disunting = [{"role": "user", "content": "kekmana buat bolu kukus"}, {"role": "assistant", "content": "maaf"}]
    daftar, aktif, _, judul_html, *_ = app.simpan_sesi(disunting, agen, daftar, aktif)
    assert daftar[0]["judul"] == "kekmana buat bolu kukus"
    assert "kekmana buat bolu kukus" in judul_html

    # Nama yang diberi pengguna tidak ditimpa judul otomatis
    daftar, aktif, *_ = app.simpan_nama_room("Room Demo Dosen", disunting, agen, daftar, aktif)
    daftar, aktif, *_ = app.simpan_sesi(awal, agen, daftar, aktif)
    assert daftar[0]["judul"] == "Room Demo Dosen"


def test_hentikan_saat_tidak_ada_proses_tidak_menambah_pesan():
    selesai = [
        {"role": "user", "content": "Halo"},
        {"role": "assistant", "content": "jejak", "metadata": {"title": "t", "status": "done"}},
        {"role": "assistant", "content": "Halo juga!"},
    ]
    riwayat = selesai
    for _ in range(5):  # diklik berkali-kali saat agen sedang diam
        riwayat, maskot = app.tandai_dihentikan(riwayat)
    assert riwayat == selesai
    assert maskot == app.gr.update()

    # Dihentikan tepat setelah pesan terkirim (belum ada balasan): tetap diberi keterangan, sekali saja
    riwayat, _ = app.tandai_dihentikan([{"role": "user", "content": "Halo"}])
    riwayat, _ = app.tandai_dihentikan(riwayat)
    assert sum("dihentikan" in str(m["content"]) for m in riwayat) == 1
