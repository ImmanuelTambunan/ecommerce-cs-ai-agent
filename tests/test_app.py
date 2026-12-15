"""test_app.py - Pengujian panel transparansi ReAct pada antarmuka Gradio (app.py)."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
_spec = importlib.util.spec_from_file_location("edudesk_app", APP_PATH)
app = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(app)


def test_panel_trace_memakai_jejak_asli_agen():
    agen = SimpleNamespace(
        last_trace=[
            {
                "step": 1,
                "thought": "Saya perlu mengecek status pesanan SM-1002.",
                "actions": [{"tool": "cek_status_pesanan", "protocol": "MCP", "args": {"id_pesanan": "SM-1002"}}],
                "observations": [{"tool": "cek_status_pesanan", "result": {"sukses": True}}],
            },
            {
                "step": 2,
                "thought": "Cari SOP tukar ukuran.",
                "actions": [{"tool": "cari_sop", "protocol": "RAG", "args": {"query": "tukar ukuran"}}],
                "observations": [
                    {
                        "tool": "cari_sop",
                        "result": {
                            "ditemukan": True,
                            "hasil": [{"source_file": "sop_tukar_ukuran.txt", "chunk_index": 1, "score": 0.61}],
                        },
                    }
                ],
            },
            {"step": 3, "thought": "", "actions": [], "observations": [], "final_answer": "Bisa ditukar."},
        ]
    )

    trace_md, sources_md, tools = app._trace_dari_agen(agen)

    assert "[Thought #1]" in trace_md and "[Action #1 (MCP)]" in trace_md
    assert "[Action #2 (RAG)]" in trace_md and "[Observation #2]" in trace_md
    assert "sop_tukar_ukuran.txt" in sources_md and "#1" in sources_md
    assert tools == {"cek_status_pesanan", "cari_sop"}


def test_panel_trace_fallback_jika_agen_tanpa_jejak():
    assert app._trace_dari_agen(SimpleNamespace(last_trace=[])) is None


def test_contoh_skenario_ui_memakai_format_id_sm():
    gabungan = " ".join(app.SAMPLE_PROMPTS)
    assert "SM-1002" in gabungan
    assert "BC-" not in gabungan


def test_panel_trace_menampilkan_error_api():
    agen = SimpleNamespace(
        last_trace=[
            {
                "step": 1, "thought": "", "actions": [], "observations": [],
                "error": {"jenis": "server_sibuk", "kode": 503, "percobaan": 3, "detail": "high demand"},
            }
        ]
    )
    trace_md, _, tools = app._trace_dari_agen(agen)
    assert "[Error API #1]" in trace_md and "503" in trace_md and "3 kali" in trace_md
    assert tools == set()
