import pytest

from services.llm.adapter import LLMClient, LLMError, MockLLM, buat_llm


# 1. MockLLM mengembalikan balasan yang dikonfigurasi
def test_mock_llm_mengembalikan_balasan_terkonfigurasi():
    llm = MockLLM(balasan="Gunakan teknik Mind Mapping untuk merangkum bab ini.")
    hasil = llm.generate(
        sistem="Kamu adalah asisten belajar.",
        pengguna="Bagaimana cara mempelajari materi basis data?",
    )
    assert hasil == "Gunakan teknik Mind Mapping untuk merangkum bab ini."


# 2. Masukan sama menghasilkan keluaran sama (dua panggilan identik)
def test_mock_llm_deterministik_untuk_masukan_identik():
    llm = MockLLM(balasan="Penjelasan terstruktur langkah demi langkah.")
    hasil_pertama = llm.generate(sistem="Instruksi sistem", pengguna="Pertanyaan sama")
    hasil_kedua = llm.generate(sistem="Instruksi sistem", pengguna="Pertanyaan sama")

    assert hasil_pertama == hasil_kedua == "Penjelasan terstruktur langkah demi langkah."


# 3. sistem atau pengguna kosong atau bukan string menimbulkan ValueError
@pytest.mark.parametrize(
    ("sistem", "pengguna"),
    [
        ("", "Pertanyaan sah"),
        ("   ", "Pertanyaan sah"),
        (None, "Pertanyaan sah"),
        (123, "Pertanyaan sah"),
        ("Instruksi sah", ""),
        ("Instruksi sah", "   "),
        ("Instruksi sah", None),
        ("Instruksi sah", ["daftar"]),
    ],
)
def test_mock_llm_sistem_atau_pengguna_invalid_value_error(sistem, pengguna):
    llm = MockLLM(balasan="Tidak akan tercapai")
    with pytest.raises(ValueError):
        llm.generate(sistem=sistem, pengguna=pengguna)


# 4. MockLLM(gagal=True) melempar LLMError
def test_mock_llm_gagal_melempar_llm_error():
    llm = MockLLM(balasan="Balasan cadangan", gagal=True)
    with pytest.raises(LLMError):
        llm.generate(sistem="Instruksi sistem", pengguna="Pertanyaan pengguna")


# 5. Panggilan tercatat (sistem dan pengguna persis seperti dikirim)
def test_mock_llm_mencatat_riwayat_panggilan_persis():
    llm = MockLLM(balasan="Oke")
    assert llm.panggilan == []

    llm.generate(sistem="Sys 1", pengguna="User 1")
    llm.generate(sistem="Sys 2", pengguna="User 2")

    assert len(llm.panggilan) == 2
    assert llm.panggilan[0] == {"sistem": "Sys 1", "pengguna": "User 1"}
    assert llm.panggilan[1] == {"sistem": "Sys 2", "pengguna": "User 2"}


# 5b. Riwayat panggilan tidak dibagi antar instans
def test_mock_llm_riwayat_tidak_dibagi_antar_instans():
    a = MockLLM(balasan="A")
    b = MockLLM(balasan="B")
    a.generate(sistem="S", pengguna="U")
    assert len(a.panggilan) == 1
    assert b.panggilan == []


# 6. buat_llm() tanpa env mengembalikan MockLLM, dan dengan SELARAS_LLM=mock juga
def test_buat_llm_default_dan_env_mock(monkeypatch):
    monkeypatch.delenv("SELARAS_LLM", raising=False)
    llm_default = buat_llm()
    assert isinstance(llm_default, MockLLM)
    assert isinstance(llm_default, LLMClient)

    monkeypatch.setenv("SELARAS_LLM", "mock")
    llm_env = buat_llm()
    assert isinstance(llm_env, MockLLM)
    assert isinstance(llm_env, LLMClient)

def test_mock_llm_balasan_kosong_diizinkan():
    llm = MockLLM(balasan="")
    hasil = llm.generate(sistem="Instruksi sistem", pengguna="Pertanyaan pengguna")
    assert hasil == ""


# 7. buat_llm() dengan nama tidak dikenal menimbulkan ValueError
@pytest.mark.parametrize("nilai_env", ["llm_ngawur", "openai", "tidak_ada", "   "])
def test_buat_llm_nama_tidak_dikenal_value_error(monkeypatch, nilai_env):
    monkeypatch.setenv("SELARAS_LLM", nilai_env)
    with pytest.raises(ValueError):
        buat_llm()
# 8. Mode "templat": klien selalu gagal agar orkestrator memakai penjelasan templat
@pytest.mark.parametrize("nilai_env", ["templat", " TEMPLAT ", "Templat"])
def test_buat_llm_mode_templat_klien_selalu_llmerror(monkeypatch, nilai_env):
    monkeypatch.setenv("SELARAS_LLM", nilai_env)
    llm = buat_llm()
    assert isinstance(llm, LLMClient)
    with pytest.raises(LLMError):
        llm.generate(sistem="Instruksi sistem", pengguna="Pertanyaan pengguna")
