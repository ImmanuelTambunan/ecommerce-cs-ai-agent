import inspect
import json
import os
import time
from typing import Any

import gradio as gr
from dotenv import load_dotenv

from ecommerce_cs_ai_agent.agent_core import DEFAULT_MODEL, EduDeskAgent
from ecommerce_cs_ai_agent.init_db import init_database

load_dotenv()

MCP_TOOLS = [
    "cek_status_pesanan",
    "cek_stok",
    "buat_pengajuan_retur",
    "cari_sop",
]

SAMPLE_PROMPTS = [
    "Halo, cek pesanan SM-1002 dan syarat tukar ukuran ke XL serta stoknya.",
    "Bagaimana prosedur retur atau refund jika barang diterima tidak sesuai?",
    "Tolong cek status pesanan SALAH-99",
    "Bagaimana cara membuat kue bolu pandan yang empuk?",
]

SOFT_TEAL_CSS = """
.gradio-container {
    max-width: 1320px !important;
    margin: 0 auto !important;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif !important;
}
.tosca-header {
    background: linear-gradient(125deg, #0d9488 0%, #0284c7 55%, #14b8a6 100%);
    color: #f8fafc !important;
    padding: 20px 24px;
    border-radius: 18px;
    margin-bottom: 16px;
    border: 1px solid rgba(153, 246, 228, 0.45);
    box-shadow: 0 10px 24px rgba(13, 148, 136, 0.16);
}
.tosca-badge {
    display: inline-block;
    background: rgba(255, 255, 255, 0.18);
    border: 1px solid rgba(255, 255, 255, 0.35);
    color: #ffffff !important;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    margin-bottom: 8px;
}
.tosca-header h1 {
    color: #ffffff !important;
    font-size: 1.55rem !important;
    font-weight: 700 !important;
    margin: 0 0 6px 0 !important;
    line-height: 1.25 !important;
}
.tosca-header p {
    color: #ecfdf5 !important;
    font-size: 0.94rem !important;
    margin: 0 !important;
    line-height: 1.5 !important;
}
.glass-panel {
    background: linear-gradient(180deg, rgba(240, 253, 250, 0.75) 0%, rgba(240, 249, 255, 0.75) 100%) !important;
    border: 1px solid #99f6e4 !important;
    border-radius: 16px !important;
    padding: 14px 16px !important;
    margin-bottom: 12px !important;
}
.dark .glass-panel {
    background: linear-gradient(180deg, rgba(17, 94, 89, 0.24) 0%, rgba(12, 74, 110, 0.24) 100%) !important;
    border: 1px solid rgba(94, 234, 212, 0.28) !important;
}
.section-caption {
    font-size: 0.84rem !important;
    opacity: 0.85;
    margin-bottom: 8px !important;
}
"""


def _create_agent() -> Any:
    """Membuat instance EduDeskAgent dengan kompatibilitas parameter yang aman."""
    model_name = os.getenv("GEMINI_MODEL") or DEFAULT_MODEL
    sig = inspect.signature(EduDeskAgent.__init__)
    params = sig.parameters
    kwargs: dict[str, Any] = {}
    if "model" in params:
        kwargs["model"] = model_name
    elif "model_name" in params:
        kwargs["model_name"] = model_name
    try:
        return EduDeskAgent(**kwargs)
    except TypeError:
        return EduDeskAgent()


def _format_mcp_status(active_tools: set[str], status_note: str) -> str:
    """Menyusun indikator status alat MCP agar mudah dibaca."""
    lines = [
        f"**Kondisi Sesi:** {status_note}",
        "_Pemantauan status alat operasional & pencarian SOP pada giliran aktif:_",
        "",
    ]
    for tool in MCP_TOOLS:
        if tool in active_tools:
            lines.append(f"- `{tool}` — **Aktif Digunakan**")
        else:
            lines.append(f"- `{tool}` — Siap / Tidak Dipanggil")
    return "\n".join(lines)


def _extract_from_response(raw: Any) -> tuple[str, str, str, set[str]]:
    """Mengekstrak jawaban utama, jejak ReAct, sumber SOP, dan alat MCP dari respons agen."""
    active_tools: set[str] = set()
    sources_list: list[str] = []
    trace_parts: list[str] = []
    final_text = ""

    if isinstance(raw, dict):
        final_text = str(
            raw.get("response")
            or raw.get("answer")
            or raw.get("final_answer")
            or raw.get("text")
            or ""
        )
        raw_trace = raw.get("trace") or raw.get("reasoning_trace") or raw.get("steps") or []
        if isinstance(raw_trace, list):
            trace_parts.extend(str(item) for item in raw_trace if item)
        elif raw_trace:
            trace_parts.append(str(raw_trace))

        raw_sources = raw.get("sources") or raw.get("citations") or raw.get("sop_sources") or []
        if isinstance(raw_sources, list):
            for s in raw_sources:
                if isinstance(s, dict):
                    fname = s.get("source_file") or s.get("file") or "dokumen_sop"
                    chunk = s.get("chunk_index")
                    score = s.get("score")
                    info = f"`{fname}`"
                    if chunk is not None:
                        info += f" · chunk `#{chunk}`"
                    if score is not None:
                        info += f" · skor `{score}`"
                    sources_list.append(info)
                elif s:
                    sources_list.append(str(s))

        raw_tools = raw.get("tools_used") or raw.get("tool_calls") or []
        if isinstance(raw_tools, list):
            for t in raw_tools:
                if isinstance(t, dict):
                    t_name = t.get("name") or t.get("tool")
                    if t_name:
                        active_tools.add(str(t_name))
                elif t:
                    active_tools.add(str(t))
    else:
        final_text = str(raw or "")

    for tool in MCP_TOOLS:
        if tool in final_text or any(tool in part for part in trace_parts):
            active_tools.add(tool)

    if not trace_parts:
        if "[Thought" in final_text or "[Action" in final_text or "[Observation" in final_text:
            trace_parts.append(final_text)
        else:
            trace_parts.append(
                "Agen menganalisis maksud pesan, menentukan kebutuhan rujukan SOP atau data transaksi, "
                "lalu menyusun jawaban akhir secara terstruktur melalui loop ReAct."
            )

    if not sources_list:
        for line in final_text.splitlines():
            if "Sumber:" in line or ".txt" in line:
                sources_list.append(line.strip("- *"))

    trace_md = "\n\n".join(
        f"- {part}" if not part.startswith("-") else part for part in trace_parts
    )
    sources_md = (
        "\n".join(
            f"- {item}" if not item.startswith("-") else item
            for item in dict.fromkeys(sources_list)
        )
        if sources_list
        else "Belum ada kutipan dokumen SOP spesifik yang dilampirkan pada giliran ini."
    )
    return final_text.strip(), trace_md, sources_md, active_tools


def _ringkas_nilai(nilai: Any, batas: int = 220) -> str:
    teks = json.dumps(nilai, ensure_ascii=False, default=str)
    return teks if len(teks) <= batas else teks[:batas] + " …"


def _trace_dari_agen(agent: Any) -> tuple[str, str, set[str]] | None:
    """Menyusun panel transparansi dari jejak ReAct ASLI agen (`agent.last_trace`).

    Mengembalikan (trace_md, sources_md, active_tools), atau None bila agen tidak
    menyimpan jejak sehingga UI kembali ke ekstraksi berbasis teks jawaban.
    """
    langkah_list = getattr(agent, "last_trace", None)
    if not langkah_list:
        return None

    baris_trace: list[str] = []
    sumber: list[str] = []
    tools: set[str] = set()

    for langkah in langkah_list:
        no = langkah.get("step")
        if langkah.get("thought"):
            baris_trace.append(f"**[Thought #{no}]** {langkah['thought']}")
        for aksi in langkah.get("actions", []):
            tools.add(aksi["tool"])
            baris_trace.append(
                f"**[Action #{no} ({aksi.get('protocol', '?')})]** "
                f"`{aksi['tool']}({_ringkas_nilai(aksi.get('args', {}))})`"
            )
        for obs in langkah.get("observations", []):
            hasil = obs.get("result")
            baris_trace.append(f"**[Observation #{no}]** `{_ringkas_nilai(hasil)}`")
            if obs.get("tool") == "cari_sop" and isinstance(hasil, dict):
                for item in hasil.get("hasil", []):
                    info = f"`{item.get('source_file', 'dokumen_sop')}` · chunk `#{item.get('chunk_index')}`"
                    if item.get("score") is not None:
                        info += f" · skor `{float(item['score']):.4f}`"
                    sumber.append(info)
        if langkah.get("error"):
            err = langkah["error"]
            baris_trace.append(
                f"**[Error API #{no}]** `{err.get('jenis')}` (kode `{err.get('kode')}`), "
                f"gagal setelah {err.get('percobaan')} kali percobaan: {err.get('detail')}"
            )
        if langkah.get("final_answer"):
            baris_trace.append(f"**[Final Answer #{no}]** Jawaban akhir disusun dari observasi di atas.")

    trace_md = "\n\n".join(f"- {b}" for b in baris_trace)
    sources_md = (
        "\n".join(f"- {s}" for s in dict.fromkeys(sumber))
        if sumber
        else "Tidak ada dokumen SOP yang dirujuk pada giliran ini."
    )
    return trace_md, sources_md, tools


def _invoke_agent(agent: Any, message: str, history: list[dict[str, str]]) -> Any:
    """Memanggil metode utama EduDeskAgent sesuai tanda tangan fungsi yang tersedia."""
    for method_name in ("chat", "run", "respond", "ask", "invoke"):
        method = getattr(agent, method_name, None)
        if not callable(method):
            continue
        sig = inspect.signature(method)
        params = list(sig.parameters.values())
        try:
            if len(params) >= 2:
                return method(message, history)
            if len(params) == 1:
                return method(message)
        except TypeError:
            continue
    raise AttributeError(
        "Metode pemrosesan pesan pada EduDeskAgent tidak ditemukan. "
        "Pastikan EduDeskAgent memiliki metode seperti chat(message, history) atau run(message)."
    )


def stream_chat(
    user_message: str,
    chat_history: list[dict[str, str]] | None,
    agent_state: Any,
):
    """Generator streaming untuk gr.Chatbot beserta pembaruan panel transparansi."""
    history = list(chat_history or [])
    if agent_state is None:
        agent_state = _create_agent()

    msg = (user_message or "").strip()
    if not msg:
        yield (
            history,
            "",
            agent_state,
            "Masukkan pertanyaan, ID pesanan, atau pilih salah satu contoh skenario.",
            "Belum ada dokumen SOP yang dirujuk pada giliran ini.",
            _format_mcp_status(set(), "Menunggu input pengguna"),
        )
        return

    history.append({"role": "user", "content": msg})
    history.append({"role": "assistant", "content": "Sedang meninjau pesan dan menyiapkan jawaban..."})
    yield (
        history,
        "",
        agent_state,
        "Menjalankan penalaran ReAct dan memeriksa kebutuhan rujukan SOP atau alat transaksi...",
        "Menelusuri basis pengetahuan SOP...",
        _format_mcp_status(set(), "Sedang memproses"),
    )

    try:
        raw_result = _invoke_agent(agent_state, msg, history[:-1])
        final_text, trace_md, sources_md, active_tools = _extract_from_response(raw_result)
        trace_asli = _trace_dari_agen(agent_state)
        if trace_asli is not None:
            trace_md, sources_md, active_tools = trace_asli
        if not final_text:
            final_text = "Maaf, saya belum dapat menghasilkan jawaban untuk permintaan tersebut."

        chunks = final_text.split(" ")
        accumulated = ""
        for idx, word in enumerate(chunks):
            accumulated = word if idx == 0 else f"{accumulated} {word}"
            history[-1] = {"role": "assistant", "content": accumulated}
            yield (
                history,
                "",
                agent_state,
                trace_md,
                sources_md,
                _format_mcp_status(active_tools, "Mengalirkan respons (Streaming)"),
            )
            if idx % 6 == 0:
                time.sleep(0.015)

        history[-1] = {"role": "assistant", "content": final_text}
        yield (
            history,
            "",
            agent_state,
            trace_md,
            sources_md,
            _format_mcp_status(active_tools, "Selesai"),
        )
    except Exception as exc:
        err_msg = (
            f"Maaf, terjadi kendala saat memproses permintaan (`{type(exc).__name__}: {exc}`). "
            "Silakan periksa konfigurasi `.env` atau coba ulangi pesan Anda."
        )
        history[-1] = {"role": "assistant", "content": err_msg}
        yield (
            history,
            "",
            agent_state,
            f"- Kendala tertangani secara aman: `{type(exc).__name__}: {exc}`",
            "Tidak ada rujukan SOP karena terjadi kendala eksekusi.",
            _format_mcp_status(set(), "Tertangani aman"),
        )


def reset_session():
    """Mereset riwayat percakapan multi-turn dan membuat sesi agen baru."""
    fresh_agent = _create_agent()
    return (
        [],
        "",
        fresh_agent,
        "Sesi baru dimulai. Jejak penalaran ReAct akan muncul setelah pesan dikirim.",
        "Belum ada dokumen SOP yang dirujuk pada sesi ini.",
        _format_mcp_status(set(), "Sesi baru siap"),
    )


def build_app() -> gr.Blocks:
    with gr.Blocks(title="EduDesk AI — Asisten Layanan Pelanggan SekolahMart") as demo:
        agent_state = gr.State(value=None)

        gr.HTML(
            """
            <div class="tosca-header">
                <div class="tosca-badge">SEKOLAHMART · CUSTOMER SERVICE AI</div>
                <h1>EduDesk AI — Asisten Layanan Pelanggan Interaktif</h1>
                <p>
                    Layanan informasi produk, pengecekan pesanan &amp; stok, pengajuan retur, serta rujukan SOP resmi
                    berbasis <strong>ReAct Agent</strong>, <strong>RAG (ChromaDB)</strong>, dan <strong>MCP Tools</strong>.
                </p>
            </div>
            """
        )

        with gr.Row(equal_height=False):
            with gr.Column(scale=7):
                with gr.Group(elem_classes=["glass-panel"]):
                    gr.Markdown("### Ruang Percakapan Layanan Pelanggan")
                    gr.Markdown(
                        "Ajukan pertanyaan seputar pesanan, stok seragam/perlengkapan sekolah, atau aturan retur secara *multi-turn*.",
                        elem_classes=["section-caption"],
                    )
                    chatbot = gr.Chatbot(
                        label="Dialog Interaktif EduDesk AI",
                        height=430,
                    )
                    with gr.Row():
                        msg_input = gr.Textbox(
                            placeholder="Ketik pertanyaan atau ID pesanan (misalnya: SM-1002)...",
                            label="Pesan Pelanggan",
                            scale=6,
                        )
                        send_btn = gr.Button("Kirim Pesan", variant="primary", scale=1)

                    gr.Markdown("**Contoh Skenario Cepat:**", elem_classes=["section-caption"])
                    with gr.Row():
                        for sample in SAMPLE_PROMPTS:
                            short_label = (
                                "Cek SM-1002 & Retur XL"
                                if "SM-1002" in sample
                                else "SOP Retur & Refund"
                                if "retur atau refund" in sample
                                else "Uji ID SALAH-99"
                                if "SALAH-99" in sample
                                else "Uji Luar Domain"
                            )
                            btn = gr.Button(short_label, size="sm", variant="secondary")
                            btn.click(fn=lambda s=sample: s, inputs=[], outputs=[msg_input])

                    clear_btn = gr.Button("Mulai Sesi Baru / Reset Percakapan", variant="secondary")

            with gr.Column(scale=5):
                with gr.Group(elem_classes=["glass-panel"]):
                    gr.Markdown("### Transparansi Penalaran & Rujukan")
                    gr.Markdown(
                        "Pantau alur berpikir agen, dokumen SOP yang dikutip, serta alat yang aktif pada sesi ini.",
                        elem_classes=["section-caption"],
                    )
                    with gr.Accordion("Jejak Penalaran Agen (ReAct Trace)", open=False):
                        trace_box = gr.Markdown(
                            "Jejak langkah penalaran agen akan ditampilkan setelah permintaan diproses."
                        )
                    with gr.Group():
                        gr.Markdown("#### Dokumen Rujukan Terhubung (Grounded Sources)")
                        sources_box = gr.Markdown(
                            "Belum ada dokumen SOP yang dirujuk pada sesi ini."
                        )

                with gr.Group(elem_classes=["glass-panel"]):
                    gr.Markdown("### Indikator Status Alat MCP")
                    mcp_box = gr.Markdown(
                        _format_mcp_status(set(), "Siap digunakan")
                    )

        outputs = [chatbot, msg_input, agent_state, trace_box, sources_box, mcp_box]

        send_btn.click(
            fn=stream_chat,
            inputs=[msg_input, chatbot, agent_state],
            outputs=outputs,
        )
        msg_input.submit(
            fn=stream_chat,
            inputs=[msg_input, chatbot, agent_state],
            outputs=outputs,
        )
        clear_btn.click(
            fn=reset_session,
            inputs=[],
            outputs=outputs,
        )

    return demo


if __name__ == "__main__":
    # Data simulasi direset setiap aplikasi demo dijalankan: tanggal pesanan dihitung
    # relatif dari hari ini dan pengajuan retur sesi sebelumnya dibersihkan.
    init_database()
    app = build_app()
    soft_theme = gr.themes.Soft(
        primary_hue="teal",
        secondary_hue="cyan",
        neutral_hue="slate",
        radius_size="lg",
    )
    app.launch(
        server_name="127.0.0.1",
        share=False,
        theme=soft_theme,
        css=SOFT_TEAL_CSS,
    )