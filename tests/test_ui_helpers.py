from datetime import date, datetime, time
import pytest

from apps.ui.api_client import (
    APITidakTersedia,
    DataTidakValid,
    DilarangAkses,
    Konflik,
    SelarasAPIError,
    TidakDitemukan,
    TidakTerautentikasi,
)
from apps.ui.helpers import (
    aman_html,
    bisa_dikonfirmasi,
    buat_slot_kosong,
    format_blok,
    kekurangan_menit,
    pesan_error_ramah,
    petakan_skor_vark,
)


# 1. petakan_skor_vark(skor_ui) — sesuai kunci asli di apps/ui/data.py
def test_petakan_skor_vark_memetakan_kunci_ui_ke_kunci_server():
    skor_ui = {
        "Visual": 5,
        "Aural": 3,
        "Read/Write": 4,
        "Kinesthetic": 2,
    }
    hasil = petakan_skor_vark(skor_ui)

    assert set(hasil.keys()) == {"visual", "aural", "read_write", "kinestetik"}
    assert hasil == {
        "visual": 5,
        "aural": 3,
        "read_write": 4,
        "kinestetik": 2,
    }


@pytest.mark.parametrize(
    "skor_invalid",
    [
        # Hilang satu kunci ("Kinesthetic")
        {"Visual": 5, "Aural": 3, "Read/Write": 4},
        # Kunci asing ("Audio")
        {"Visual": 5, "Audio": 3, "Read/Write": 4, "Kinesthetic": 2},
        # Kunci berlebih
        {
            "Visual": 5,
            "Aural": 3,
            "Read/Write": 4,
            "Kinesthetic": 2,
            "Extra": 1,
        },
    ],
)
def test_petakan_skor_vark_kunci_hilang_atau_asing_melempar_value_error(skor_invalid):
    with pytest.raises(ValueError):
        petakan_skor_vark(skor_invalid)


# 2. buat_slot_kosong(tanggal, jam_mulai, jam_selesai)
def test_buat_slot_kosong_mengembalikan_list_satu_dict_dengan_dua_kunci():
    hasil = buat_slot_kosong(date(2026, 12, 7), time(8, 0), time(10, 0))

    assert isinstance(hasil, list)
    assert len(hasil) == 1
    assert set(hasil[0].keys()) == {"mulai", "selesai"}
    assert hasil[0]["mulai"] == datetime(2026, 12, 7, 8, 0)
    assert hasil[0]["selesai"] == datetime(2026, 12, 7, 10, 0)


@pytest.mark.parametrize(
    "jam_mulai,jam_selesai",
    [
        (time(10, 0), time(10, 0)),  # selesai == mulai
        (time(11, 0), time(9, 30)),   # selesai < mulai
    ],
)
def test_buat_slot_kosong_selesai_kurang_atau_sama_dengan_mulai_value_error(
    jam_mulai, jam_selesai
):
    with pytest.raises(ValueError):
        buat_slot_kosong(date(2026, 12, 7), jam_mulai, jam_selesai)


# 3. bisa_dikonfirmasi(rencana)
@pytest.mark.parametrize(
    "rencana,expected",
    [
        (
            {"status": "TERJADWAL", "verifikasi": {"valid": True}},
            True,
        ),
        (
            {"status": "WAKTU_TIDAK_CUKUP", "verifikasi": {"valid": True}},
            False,
        ),
        (
            {"status": "GAGAL_VERIFIKASI", "verifikasi": {"valid": False}},
            False,
        ),
        (
            {"status": "TERJADWAL", "verifikasi": {"valid": False}},
            False,
        ),
    ],
)
def test_bisa_dikonfirmasi_memeriksa_status_dan_validitas_verifikasi(
    rencana, expected
):
    assert bisa_dikonfirmasi(rencana) is expected


# 4. kekurangan_menit(rencana)
@pytest.mark.parametrize(
    "estimasi,tersedia,expected_kurang",
    [
        (180, 120, 60),   # kurang
        (120, 120, 0),    # pas
        (90, 150, 0),     # berlebih
    ],
)
def test_kekurangan_menit_menghitung_selisih_non_negatif(
    estimasi, tersedia, expected_kurang
):
    rencana = {
        "estimasi_menit": estimasi,
        "menit_tersedia": tersedia,
    }
    assert kekurangan_menit(rencana) == expected_kurang

def test_kekurangan_menit_kunci_hilang_melempar_key_error():
    with pytest.raises(KeyError):
        kekurangan_menit({"estimasi_menit": 60})

# 5. format_blok(blok)
@pytest.mark.parametrize(
    "blok,expected",
    [
        (
            {
                "mulai": datetime(2026, 12, 7, 8, 0),
                "selesai": datetime(2026, 12, 7, 10, 0),
            },
            "Senin, 7 Des 2026, 08:00-10:00",
        ),
        (
            {
                "mulai": "2026-12-31T23:00:00",
                "selesai": "2027-01-01T01:00:00",
            },
            "Kamis, 31 Des 2026, 23:00-01:00",
        ),
    ],
)
def test_format_blok_satu_blok_dan_lintas_bulan(blok, expected):
    assert format_blok(blok) == expected


# 6. pesan_error_ramah(exc)
@pytest.mark.parametrize(
    "exc,kata_kunci",
    [
        (APITidakTersedia("Connection refused"), "uvicorn"),
        (TidakTerautentikasi("Invalid token", status_code=401), "token"),
        (DilarangAkses("Forbidden", status_code=403), "akses"),
        (TidakDitemukan("Not found", status_code=404), "ditemukan"),
        (Konflik("Conflict", status_code=409), "konflik"),
        (DataTidakValid("Unprocessable", status_code=422), "valid"),
        (SelarasAPIError("Internal error", status_code=500), "server"),
    ],
)
def test_pesan_error_ramah_memetakan_setiap_kelas_ke_kalimat_indonesia(exc, kata_kunci):
    pesan = pesan_error_ramah(exc)

    assert isinstance(pesan, str)
    assert len(pesan) > 0
    assert kata_kunci in pesan.lower()


# 7. aman_html(teks)
def test_aman_html_mengescape_tag_berbahaya():
    masukan = '<script>alert("x")</script>'
    keluaran = aman_html(masukan)

    assert "<script>" not in keluaran
    assert "&lt;script&gt;" in keluaran