from datetime import datetime

import pytest

from services.agent.guardrails import periksa_penjelasan
from services.agent.orchestrator import susun_saran
from services.llm.adapter import MockLLM
from services.tools.effort import MENIT_DASAR

JENIS_VALID = next(iter(MENIT_DASAR.keys()))


def _kartu_kecil() -> list[dict]:
    return [
        {
            "id": "V01",
            "modalitas": "visual",
            "judul": "Mind Mapping Konsep",
            "deskripsi": "Peta bercabang.",
            "langkah": ["Tulis 3 cabang utama.", "Tambahkan subkonsep."],
            "cocok_untuk": "Visual",
            "contoh": "Contoh V",
            "jenis_tugas": [],
            "sumber": None,
        },
        {
            "id": "A01",
            "modalitas": "aural",
            "judul": "Menjelaskan dengan Suara Sendiri",
            "deskripsi": "Penjelasan lisan.",
            "langkah": ["Pilih satu topik.", "Jelaskan selama 5 menit."],
            "cocok_untuk": "Aural",
            "contoh": "Contoh A",
            "jenis_tugas": [],
            "sumber": None,
        },
    ]


def _tugas_contoh() -> dict:
    return {
        "id": 10,
        "user_id": "u01",
        "judul": "Tugas Algoritma",
        "matkul": "Struktur Data",
        "jenis": JENIS_VALID,
        "bobot": 0.0,
        "tenggat": datetime(2026, 12, 15, 23, 59),
        "status": "BARU",
        "status_rencana": "BELUM_DIRENCANAKAN",
        "blok": [],
    }


def _slot_cukup() -> list[tuple[datetime, datetime]]:
    return [
        (datetime(2026, 12, 6, 8, 0), datetime(2026, 12, 6, 12, 0)),
    ]


# 1. periksa_penjelasan: teks kosong dan "   " ditolak, alasan "kosong"
@pytest.mark.parametrize("teks_kosong", ["", "   ", "\n\t  "])
def test_periksa_penjelasan_kosong_ditolak(teks_kosong):
    lolos, alasan = periksa_penjelasan(teks_kosong, prompt="Estimasi 60 menit.")
    assert lolos is False
    assert alasan == "kosong"


# 2. Angka yang ada di prompt lolos, angka asing (999) ditolak "angka_asing", teks tanpa angka lolos
def test_periksa_penjelasan_validasi_angka():
    prompt = "Estimasi durasi: 60 menit dalam 1 blok belajar. Langkah: Tulis 3 cabang utama."

    lolos_tanpa_angka, alasan_tanpa_angka = periksa_penjelasan(
        "Gunakan teknik peta konsep untuk merangkum materi ini.",
        prompt=prompt,
    )
    assert lolos_tanpa_angka is True
    assert alasan_tanpa_angka is None

    lolos_angka_valid, alasan_angka_valid = periksa_penjelasan(
        "Kerjakan tugas selama 60 menit dalam 1 blok dengan membagi menjadi 3 cabang.",
        prompt=prompt,
    )
    assert lolos_angka_valid is True
    assert alasan_angka_valid is None

    lolos_angka_asing, alasan_angka_asing = periksa_penjelasan(
        "Siapkan waktu 999 menit untuk menyelesaikan tugas ini.",
        prompt=prompt,
    )
    assert lolos_angka_asing is False
    assert alasan_angka_asing == "angka_asing"


# 3. Jam ditolak (08:00, pukul 8, jam 9), alasan "jam"
@pytest.mark.parametrize(
    "teks_jam",
    [
        "Mulai belajar pada 08:00 agar lebih fokus.",
        "Sebaiknya kerjakan pada pukul 8 pagi.",
        "Jadwalkan sesi belajar pada jam 9 sampai selesai.",
        "Target selesai sekitar JAM 10 malam.",
    ],
)
def test_periksa_penjelasan_jam_ditolak(teks_jam):
    prompt = "Estimasi 60 menit. Angka 8, 9, 10, 08, 00 ada di prompt."
    lolos, alasan = periksa_penjelasan(teks_jam, prompt=prompt)
    assert lolos is False
    assert alasan == "jam"


# 4. Orchestrator: MockLLM(gagal=True) -> tidak melempar, sumber_penjelasan == "templat", jejak llm_gagal lalu templat
def test_orchestrator_llm_gagal_fallback_ke_templat():
    llm = MockLLM(balasan="Tidak terpakai", gagal=True)
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    hasil = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=llm,
        kartu=_kartu_kecil(),
        k=2,
    )

    assert hasil["rencana"]["status"] == "TERJADWAL"
    assert hasil["sumber_penjelasan"] == "templat"
    assert isinstance(hasil["penjelasan"], str) and hasil["penjelasan"].strip()
    assert hasil["jejak"] == [
        {"langkah": "plan_task", "status": "TERJADWAL"},
        {"langkah": "retrieve", "kartu_id": ["V01", "A01"]},
        {"langkah": "llm_gagal"},
        {"langkah": "templat"},
    ]


# 5. Balasan kosong -> templat, jejak llm_ditolak dengan alasan "kosong"
def test_orchestrator_balasan_kosong_ditolak_ke_templat():
    llm = MockLLM(balasan="   ")
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    hasil = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=llm,
        kartu=_kartu_kecil(),
        k=2,
    )

    assert hasil["sumber_penjelasan"] == "templat"
    assert hasil["jejak"] == [
        {"langkah": "plan_task", "status": "TERJADWAL"},
        {"langkah": "retrieve", "kartu_id": ["V01", "A01"]},
        {"langkah": "llm_ditolak", "alasan": "kosong"},
        {"langkah": "templat"},
    ]


# 6. Balasan berisi angka karangan -> templat; balasan mengulang estimasi dari prompt -> tetap llm
def test_orchestrator_angka_karangan_ditolak_dan_estimasi_asli_diterima():
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    llm_ngarang = MockLLM(balasan="Kerjakan selama 999 menit tanpa henti.")
    hasil_ditolak = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=llm_ngarang,
        kartu=_kartu_kecil(),
        k=2,
    )
    assert hasil_ditolak["sumber_penjelasan"] == "templat"
    assert hasil_ditolak["jejak"][2] == {
        "langkah": "llm_ditolak",
        "alasan": "angka_asing",
    }
    assert hasil_ditolak["jejak"][3] == {"langkah": "templat"}

    estimasi_asli = hasil_ditolak["rencana"]["estimasi_menit"]
    teks_valid = f"Fokus belajar selama {estimasi_asli} menit dengan Mind Mapping Konsep."
    llm_valid = MockLLM(balasan=teks_valid)
    hasil_diterima = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=llm_valid,
        kartu=_kartu_kecil(),
        k=2,
    )
    assert hasil_diterima["sumber_penjelasan"] == "llm"
    assert hasil_diterima["penjelasan"] == teks_valid
    assert hasil_diterima["jejak"][-1] == {"langkah": "llm"}


# 7. llm.panggilan berisi tepat satu panggilan di semua jalur fallback (tanpa retry)
def test_orchestrator_hanya_satu_panggilan_llm_di_semua_jalur_fallback():
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    for llm in (
        MockLLM(balasan="Gagal", gagal=True),
        MockLLM(balasan=""),
        MockLLM(balasan="Angka palsu 888"),
        MockLLM(balasan="Mulai jam 9 pagi"),
    ):
        susun_saran(
            tugas=_tugas_contoh(),
            slot_kosong=_slot_cukup(),
            skor_vark=skor,
            llm=llm,
            kartu=_kartu_kecil(),
            k=2,
        )
        assert len(llm.panggilan) == 1


# 8. Fallback deterministik: dua panggilan identik menghasilkan teks templat yang sama
def test_orchestrator_fallback_deterministik():
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    hasil_1 = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=MockLLM(balasan="Gagal", gagal=True),
        kartu=_kartu_kecil(),
        k=2,
    )
    hasil_2 = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=MockLLM(balasan="Angka ngarang 777"),
        kartu=_kartu_kecil(),
        k=2,
    )

    assert hasil_1["sumber_penjelasan"] == "templat"
    assert hasil_2["sumber_penjelasan"] == "templat"
    assert hasil_1["penjelasan"] == hasil_2["penjelasan"]