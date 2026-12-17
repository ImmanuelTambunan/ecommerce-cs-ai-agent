"""
conftest.py - Fixture bersama untuk seluruh pengujian EduDesk AI.

Tujuan utama: `pytest` harus lulus pada hasil *clone* bersih.

Folder `data/chroma_db/` sengaja tidak di-commit (.gitignore) karena merupakan
hasil build. Sebelumnya tes knowledge base & RAG hanya lulus di laptop yang
kebetulan sudah pernah menjalankan `knowledge_base.py`, dan gagal dengan
`NotFoundError: Collection [ecommerce_knowledge_base] does not exist` di mesin lain.

Fixture di bawah mengarahkan search engine ke folder sementara yang kosong.
Pada pencarian pertama, `search_engine._load_chroma_collection()` membangun
index secara otomatis dari `data/corpus/`, sehingga:
  1. tes tidak bergantung pada state lokal laptop mana pun,
  2. index yang diuji selalu dibangun dari korpus versi terbaru,
  3. `data/chroma_db/` milik pengembang tidak tersentuh oleh pengujian.
"""

import pytest

from edudesk_ai_sekolahmart import search_engine


@pytest.fixture(scope="session", autouse=True)
def chroma_db_sementara(tmp_path_factory):
    folder = tmp_path_factory.mktemp("chroma_db")
    mp = pytest.MonkeyPatch()
    mp.setattr(search_engine, "CHROMA_DB_DIR", folder)
    search_engine.reset_cache()
    yield folder
    search_engine.reset_cache()
    mp.undo()


@pytest.fixture(autouse=True)
def status_model_bersih():
    """Penanda 'model utama sedang lambat' bersifat global; jangan bocor antar-tes."""
    from edudesk_ai_sekolahmart import agent_core

    agent_core.reset_status_model()
    yield
    agent_core.reset_status_model()
