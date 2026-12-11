import copy
import pytest

from apps.ui.helpers import format_jejak, label_sumber_penjelasan, teks_sumber_kartu


def test_format_jejak_plan_task_memuat_status():
    assert format_jejak([{"langkah": "plan_task", "status": "TERJADWAL"}]) == [
        "Rencana dihitung oleh kode (status: TERJADWAL)."
    ]


def test_format_jejak_retrieve_menggabungkan_id_kartu():
    assert format_jejak([{"langkah": "retrieve", "kartu_id": ["A01", "A02"]}]) == [
        "Kartu strategi dipilih: A01, A02."
    ]


def test_format_jejak_retrieve_kosong():
    assert format_jejak([{"langkah": "retrieve", "kartu_id": []}]) == [
        "Kartu strategi dipilih: tidak ada."
    ]


def test_format_jejak_llm_gagal_dan_templat_netral():
    assert format_jejak([{"langkah": "llm_gagal"}, {"langkah": "templat"}]) == [
        "LLM tidak tersedia, memakai penjelasan templat.",
        "Penjelasan disusun dari templat.",
    ]


def test_format_jejak_langkah_tak_dikenal_tampil_apa_adanya():
    assert format_jejak([{"langkah": "langkah_baru"}]) == ["langkah_baru"]


def test_format_jejak_jejak_nyata_dari_api_urutan_terjaga():
    jejak = [
        {"langkah": "plan_task", "status": "TERJADWAL"},
        {"langkah": "retrieve", "kartu_id": ["A01", "A02"]},
        {"langkah": "llm_gagal"},
        {"langkah": "templat"},
    ]
    assert format_jejak(jejak) == [
        "Rencana dihitung oleh kode (status: TERJADWAL).",
        "Kartu strategi dipilih: A01, A02.",
        "LLM tidak tersedia, memakai penjelasan templat.",
        "Penjelasan disusun dari templat.",
    ]


def test_format_jejak_kosong():
    assert format_jejak([]) == []


@pytest.mark.parametrize(
    "langkah", [{"langkah": "plan_task"}, {"langkah": "retrieve"}, {}]
)
def test_format_jejak_kunci_hilang_key_error(langkah):
    with pytest.raises(KeyError):
        format_jejak([langkah])


def test_format_jejak_tidak_mengubah_masukan():
    jejak = [
        {"langkah": "plan_task", "status": "TERJADWAL"},
        {"langkah": "retrieve", "kartu_id": ["A01"]},
    ]
    salinan = copy.deepcopy(jejak)
    format_jejak(jejak)
    assert jejak == salinan


def test_label_sumber_penjelasan_dua_nilai_sah():
    assert label_sumber_penjelasan("templat") == "Penjelasan otomatis (templat)"
    assert (
        label_sumber_penjelasan("llm") == "Penjelasan dari penyedia LLM terkonfigurasi"
    )


@pytest.mark.parametrize("nilai", ["", "gemini", "LLM", None])
def test_label_sumber_penjelasan_nilai_lain_value_error(nilai):
    with pytest.raises(ValueError):
        label_sumber_penjelasan(nilai)


@pytest.mark.parametrize("nilai", [None, "", "   "])
def test_teks_sumber_kartu_kosong_ditulis_jujur(nilai):
    assert teks_sumber_kartu(nilai) == "Sumber: Disusun oleh Tim SelarasBelajar"


def test_teks_sumber_kartu_berisi_dipangkas_spasinya():
    assert (
        teks_sumber_kartu("  Penulis, A. (Tahun). Judul.  ")
        == "Sumber: Penulis, A. (Tahun). Judul."
    )
