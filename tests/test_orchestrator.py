import copy
import re
from datetime import datetime

from services.agent import orchestrator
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
            "langkah": ["Tulis topik utama di tengah.", "Buat cabang subkonsep."],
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
            "langkah": ["Pilih satu topik.", "Jelaskan tanpa melihat catatan."],
            "cocok_untuk": "Aural",
            "contoh": "Contoh A",
            "jenis_tugas": [],
            "sumber": None,
        },
        {
            "id": "R01",
            "modalitas": "read_write",
            "judul": "Metode Cornell",
            "deskripsi": "Catatan terstruktur.",
            "langkah": ["Bagi halaman jadi 3 bagian.", "Tulis rangkuman di bawah."],
            "cocok_untuk": "Read/Write",
            "contoh": "Contoh R",
            "jenis_tugas": [],
            "sumber": None,
        },
    ]


def _tugas_contoh(**override) -> dict:
    return {
        "id": 7,
        "user_id": "u_rahasia_99",
        "nama": "Muhamad Fikri Rahasia",
        "token": "tok_super_rahasia_xyz",
        "judul": "Laporan Rahasia Keamanan Jaringan",
        "matkul": "Kriptografi Terapan",
        "jenis": JENIS_VALID,
        "bobot": 0.0,
        "tenggat": datetime(2026, 12, 10, 23, 59),
        "status": "BARU",
        "status_rencana": "BELUM_DIRENCANAKAN",
        "blok": [],
        **override,
    }


def _slot_cukup() -> list[tuple[datetime, datetime]]:
    return [
        (datetime(2026, 12, 5, 8, 15), datetime(2026, 12, 5, 11, 45)),
    ]


# 1. Status TERJADWAL + MockLLM(balasan="X"): penjelasan == "X", sumber_penjelasan == "llm", len(kartu) == k
def test_susun_saran_terjadwal_memanggil_llm_dan_mengembalikan_k_kartu():
    llm = MockLLM(balasan="X")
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
    assert hasil["penjelasan"] == "X"
    assert hasil["sumber_penjelasan"] == "llm"
    assert len(hasil["kartu"]) == 2
    assert len(llm.panggilan) == 1


# 2. Urutan jejak = plan_task, retrieve, llm
def test_susun_saran_urutan_jejak_terjadwal():
    llm = MockLLM(balasan="Penjelasan terjadwal")
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    hasil = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=llm,
        kartu=_kartu_kecil(),
        k=2,
    )

    langkah = [item["langkah"] for item in hasil["jejak"]]
    assert langkah == ["plan_task", "retrieve", "llm"]
    assert hasil["jejak"][0]["status"] == "TERJADWAL"
    assert hasil["jejak"][1]["kartu_id"] == [c["id"] for c in hasil["kartu"]]


# 3. Waktu tidak cukup (slot sempit): llm.panggilan == [], sumber_penjelasan == "templat", menyebut kekurangan menit
def test_susun_saran_waktu_tidak_cukup_memakai_templat_dan_sebut_kekurangan():
    llm = MockLLM(balasan="Tidak boleh dipanggil")
    slot_sempit = [(datetime(2026, 12, 5, 8, 0), datetime(2026, 12, 5, 8, 10))]
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    hasil = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=slot_sempit,
        skor_vark=skor,
        llm=llm,
        kartu=_kartu_kecil(),
        k=2,
    )

    kekurangan = (
        hasil["rencana"]["estimasi_menit"] - hasil["rencana"]["menit_tersedia"]
    )
    assert hasil["rencana"]["status"] == "WAKTU_TIDAK_CUKUP"
    assert llm.panggilan == []
    assert hasil["sumber_penjelasan"] == "templat"
    assert isinstance(hasil["penjelasan"], str) and hasil["penjelasan"].strip()
    assert str(kekurangan) in hasil["penjelasan"]
    assert [item["langkah"] for item in hasil["jejak"]] == [
        "plan_task",
        "retrieve",
        "templat",
    ]


# 4. GAGAL_VERIFIKASI (pakai monkeypatch pada plan_task di modul orchestrator): LLM tidak dipanggil
def test_susun_saran_gagal_verifikasi_memakai_templat(monkeypatch):
    def _fake_plan_task(**kwargs):
        return {
            "status": "GAGAL_VERIFIKASI",
            "estimasi_menit": 60,
            "dasar": {"menit_dasar": 60, "bobot": 0.0},
            "menit_tersedia": 120,
            "kecukupan": {
                "cukup": True,
                "selisih": 60,
            },
            "blok": [],
            "verifikasi": {
                "valid": False,
                "pelanggaran": ["Simulasi pelanggaran aturan jadwal."],
            },
        }

    monkeypatch.setattr(orchestrator, "plan_task", _fake_plan_task)
    llm = MockLLM(balasan="Tidak boleh dipanggil")
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    hasil = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=llm,
        kartu=_kartu_kecil(),
        k=2,
    )

    assert hasil["rencana"]["status"] == "GAGAL_VERIFIKASI"
    assert llm.panggilan == []
    assert hasil["sumber_penjelasan"] == "templat"
    assert isinstance(hasil["penjelasan"], str) and hasil["penjelasan"].strip()
    assert [item["langkah"] for item in hasil["jejak"]] == [
        "plan_task",
        "retrieve",
        "templat",
    ]


# 5. Prompt tidak memuat identitas maupun jam blok
def test_susun_saran_prompt_tidak_memuat_identitas_atau_jam_blok():
    llm = MockLLM(balasan="Oke")
    tugas = _tugas_contoh()
    skor = {"visual": 8, "aural": 3, "read_write": 5, "kinestetik": 4}

    susun_saran(
        tugas=tugas,
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=llm,
        kartu=_kartu_kecil(),
        k=2,
    )

    assert len(llm.panggilan) == 1
    gabungan_prompt = (
        llm.panggilan[0]["sistem"] + "\n" + llm.panggilan[0]["pengguna"]
    )

    for rahasia in (
        tugas["judul"],
        tugas["matkul"],
        tugas["user_id"],
        tugas["nama"],
        tugas["token"],
    ):
        assert rahasia not in gabungan_prompt

    assert re.search(r"\d{1,2}:\d{2}", gabungan_prompt) is None


# 6. Prompt memuat fakta kunci: estimasi_menit, status, dan judul kartu terpilih
def test_susun_saran_prompt_memuat_fakta_kunci():
    llm = MockLLM(balasan="Oke")
    skor = {"visual": 9, "aural": 2, "read_write": 4, "kinestetik": 3}

    hasil = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor,
        llm=llm,
        kartu=_kartu_kecil(),
        k=2,
    )

    gabungan_prompt = (
        llm.panggilan[0]["sistem"] + "\n" + llm.panggilan[0]["pengguna"]
    )
    estimasi = str(hasil["rencana"]["estimasi_menit"])

    assert estimasi in gabungan_prompt
    assert "TERJADWAL" in gabungan_prompt
    for kartu_terpilih in hasil["kartu"]:
        assert kartu_terpilih["judul"] in gabungan_prompt


# 7. Kartu mengikuti retrieve: skor VARK aural dominan -> kartu pertama bermodalitas aural
def test_susun_saran_kartu_mengikuti_retrieve_aural_dominan():
    llm = MockLLM(balasan="Oke")
    skor_aural = {"visual": 2, "aural": 10, "read_write": 4, "kinestetik": 3}

    hasil = susun_saran(
        tugas=_tugas_contoh(),
        slot_kosong=_slot_cukup(),
        skor_vark=skor_aural,
        llm=llm,
        kartu=_kartu_kecil(),
        k=2,
    )

    assert hasil["kartu"][0]["modalitas"] == "aural"
    assert hasil["kartu"][0]["id"] == "A01"


# 8. Deterministik: dua panggilan identik menghasilkan hasil identik
def test_susun_saran_deterministik():
    skor = {"visual": 7, "aural": 9, "read_write": 4, "kinestetik": 3}
    tugas = _tugas_contoh()
    slot = _slot_cukup()
    kartu = _kartu_kecil()

    hasil_1 = susun_saran(
        tugas=tugas,
        slot_kosong=slot,
        skor_vark=skor,
        llm=MockLLM(balasan="Saran konsisten"),
        kartu=kartu,
        k=2,
    )
    hasil_2 = susun_saran(
        tugas=tugas,
        slot_kosong=slot,
        skor_vark=skor,
        llm=MockLLM(balasan="Saran konsisten"),
        kartu=kartu,
        k=2,
    )

    assert hasil_1 == hasil_2


# 9. Masukan tidak berubah (tugas, slot_kosong, kartu sama dengan salinan sebelumnya)
def test_susun_saran_tidak_mengubah_masukan():
    tugas = _tugas_contoh()
    slot = _slot_cukup()
    kartu = _kartu_kecil()

    salinan_tugas = copy.deepcopy(tugas)
    salinan_slot = copy.deepcopy(slot)
    salinan_kartu = copy.deepcopy(kartu)

    susun_saran(
        tugas=tugas,
        slot_kosong=slot,
        skor_vark={"visual": 6, "aural": 8, "read_write": 4, "kinestetik": 3},
        llm=MockLLM(balasan="Oke"),
        kartu=kartu,
        k=2,
    )

    assert tugas == salinan_tugas
    assert slot == salinan_slot
    assert kartu == salinan_kartu