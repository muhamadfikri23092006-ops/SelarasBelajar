from datetime import date, datetime, time
import copy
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
    ambil_base_url,
    bersihkan_user_id,
    bisa_dikonfirmasi,
    buat_slot_kosong,
    format_blok,
    kekurangan_menit,
    pesan_error_ramah,
    petakan_skor_vark,
    preferensi_dominan,
    skor_server_ke_ui,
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

# U3-1. bersihkan_user_id(teks)
@pytest.mark.parametrize(
    "masukan,expected",
    [
        ("  fikri_01-ubj.id  ", "fikri_01-ubj.id"),
        ("abc", "abc"),
        ("a" * 32, "a" * 32),
    ],
)
def test_bersihkan_user_id_valid_menghapus_spasi_tepi(masukan, expected):
    assert bersihkan_user_id(masukan) == expected


@pytest.mark.parametrize(
    "masukan_tidak_valid",
    [
        "",          # kosong
        "  ",        # spasi saja
        "ab",        # terlalu pendek (< 3)
        "a" * 33,    # terlalu panjang (> 32)
        "fikri 01",  # spasi di tengah
        "fikri/01",  # mengandung slash
        "fikri?id=1",  # mengandung tanda tanya
        "fikri@mail",  # karakter selain huruf/angka/-/_/.
    ],
)
def test_bersihkan_user_id_tidak_valid_melempar_value_error(masukan_tidak_valid):
    with pytest.raises(ValueError):
        bersihkan_user_id(masukan_tidak_valid)


# U3-2. ambil_base_url(env)
@pytest.mark.parametrize(
    "env,expected",
    [
        ({"SELARAS_API_URL": "http://localhost:9000/"}, "http://localhost:9000"),
        ({}, "http://127.0.0.1:8000"),
        ({"SELARAS_API_URL": ""}, "http://127.0.0.1:8000"),
        ({"SELARAS_API_URL": "   "}, "http://127.0.0.1:8000"),
    ],
)
def test_ambil_base_url_membaca_env_atau_default(env, expected):
    assert ambil_base_url(env) == expected


# U3-3. skor_server_ke_ui(skor) & bolak-balik dengan petakan_skor_vark
def test_skor_server_ke_ui_dan_bolak_balik_dengan_petakan_skor_vark():
    skor_ui_awal = {
        "Visual": 6,
        "Aural": 3,
        "Read/Write": 5,
        "Kinesthetic": 2,
    }
    skor_server = petakan_skor_vark(skor_ui_awal)
    skor_ui_kembali = skor_server_ke_ui(skor_server)

    assert set(skor_ui_kembali.keys()) == {
        "Visual",
        "Aural",
        "Read/Write",
        "Kinesthetic",
    }
    assert skor_ui_kembali == skor_ui_awal
    assert petakan_skor_vark(skor_ui_kembali) == skor_server


@pytest.mark.parametrize(
    "skor_salah",
    [
        {"visual": 4, "aural": 3, "read_write": 2},  # kurang kinestetik
        {"visual": 4, "aural": 3, "read": 2, "kinestetik": 1},  # kunci asing
        {
            "visual": 4,
            "aural": 3,
            "read_write": 2,
            "kinestetik": 1,
            "extra": 0,
        },
    ],
)
def test_skor_server_ke_ui_kunci_salah_melempar_value_error(skor_salah):
    with pytest.raises(ValueError):
        skor_server_ke_ui(skor_salah)


# U3-4. preferensi_dominan(skor_ui)
@pytest.mark.parametrize(
    "skor_ui,expected",
    [
        # Normal: satu pemenang tertinggi
        (
            {"Visual": 2, "Aural": 7, "Read/Write": 4, "Kinesthetic": 3},
            "Aural",
        ),
        # Seri semua sama -> digabung sesuai urutan kunci UI
        (
            {"Visual": 4, "Aural": 4, "Read/Write": 4, "Kinesthetic": 4},
            "Visual & Aural & Read/Write & Kinesthetic",
        ),
        # Seri dua modalitas -> digabung dengan ' & '
        (
            {"Visual": 1, "Aural": 5, "Read/Write": 2, "Kinesthetic": 5},
            "Aural & Kinesthetic",
        ),
        # Seri Read/Write & Kinesthetic
        (
            {"Visual": 0, "Aural": 0, "Read/Write": 8, "Kinesthetic": 8},
            "Read/Write & Kinesthetic",
        ),
    ],
)
def test_preferensi_dominan_normal_dan_seri(skor_ui, expected):
    assert preferensi_dominan(skor_ui) == expected

# === U4a: Adapter Server <-> UI ===
from datetime import datetime
import pytest
from services.storage.db import VALID_STATUS_TUGAS
from apps.ui.helpers import (
    status_server_ke_ui,
    status_ui_ke_server,
    tugas_api_ke_ui,
    slot_ke_dict,
    rencana_api_ke_ui,
    rencana_masih_berlaku,
)


def test_pemetaan_status_dua_arah_dan_penjaga_db():
    pasangan = [
        ("BARU", "Belum Dimulai"),
        ("DIKERJAKAN", "Sedang Dikerjakan"),
        ("SELESAI", "Selesai"),
    ]
    assert {srv for srv, _ in pasangan} == set(VALID_STATUS_TUGAS)
    for srv, ui in pasangan:
        assert status_server_ke_ui(srv) == ui
        assert status_ui_ke_server(ui) == srv


@pytest.mark.parametrize("nilai_asing", ["", "PENDING", "baru", "Tertunda", None])
def test_pemetaan_status_nilai_asing_error(nilai_asing):
    with pytest.raises(ValueError):
        status_server_ke_ui(nilai_asing)
    with pytest.raises(ValueError):
        status_ui_ke_server(nilai_asing)


def test_tugas_api_ke_ui_lengkap():
    tugas_api = {
        "id": 101,
        "user_id": "u_01",
        "judul": "Makalah Keamanan Jaringan",
        "matkul": "Keamanan Siber",
        "jenis": "Makalah",
        "bobot": 0.2,
        "tenggat": "2026-12-15T23:59:00",
        "status": "DIKERJAKAN",
        "status_rencana": "TERJADWAL",
        "blok": [
            {"mulai": "2026-12-10T09:00:00", "selesai": "2026-12-10T11:00:00"},
            {"mulai": "2026-12-11T13:00:00", "selesai": "2026-12-11T14:30:00"},
        ],
    }
    hasil = tugas_api_ke_ui(tugas_api, hitung_estimasi=lambda j, b: 180)
    assert hasil["id"] == 101
    assert hasil["nama"] == "Makalah Keamanan Jaringan"
    assert hasil["matkul"] == "Keamanan Siber"
    assert hasil["jenis"] == "Makalah"
    assert hasil["bobot"] == 0.2
    assert hasil["status"] == "Sedang Dikerjakan"
    assert hasil["estimasi_menit"] == 180
    assert hasil["tenggat"] == datetime(2026, 12, 15, 23, 59, 0)
    assert hasil["blok"] == [
        (datetime(2026, 12, 10, 9, 0), datetime(2026, 12, 10, 11, 0)),
        (datetime(2026, 12, 11, 13, 0), datetime(2026, 12, 11, 14, 30)),
    ]


def test_tugas_api_ke_ui_blok_kosong():
    tugas_api = {
        "id": 102,
        "user_id": "u_01",
        "judul": "Kuis Mandiri",
        "matkul": "Struktur Data",
        "jenis": "Kuis",
        "bobot": 0.1,
        "tenggat": datetime(2026, 12, 12, 10, 0),
        "status": "BARU",
        "status_rencana": "BELUM",
        "blok": [],
    }
    hasil = tugas_api_ke_ui(tugas_api, hitung_estimasi=lambda j, b: 60)
    assert hasil["status"] == "Belum Dimulai"
    assert hasil["blok"] == []
    assert hasil["tenggat"] == datetime(2026, 12, 12, 10, 0)


def test_tugas_api_ke_ui_status_asing():
    tugas_api = {
        "id": 103,
        "user_id": "u_01",
        "judul": "Tugas Rusak",
        "matkul": "Basis Data",
        "jenis": "Praktikum",
        "bobot": 0.15,
        "tenggat": "2026-12-12T10:00:00",
        "status": "TIDAK_VALID",
        "status_rencana": "BELUM",
        "blok": [],
    }
    with pytest.raises(ValueError):
        tugas_api_ke_ui(tugas_api, hitung_estimasi=lambda j, b: 90)


def test_slot_ke_dict_normal_dan_kosong():
    assert slot_ke_dict([]) == []
    m1, s1 = datetime(2026, 12, 8, 8, 0), datetime(2026, 12, 8, 10, 0)
    m2, s2 = datetime(2026, 12, 9, 14, 0), datetime(2026, 12, 9, 16, 30)
    assert slot_ke_dict([(m1, s1), (m2, s2)]) == [
        {"mulai": m1, "selesai": s1},
        {"mulai": m2, "selesai": s2},
    ]


def test_slot_ke_dict_terbalik_atau_sama_error():
    t1 = datetime(2026, 12, 8, 10, 0)
    t2 = datetime(2026, 12, 8, 9, 0)
    with pytest.raises(ValueError):
        slot_ke_dict([(t1, t2)])
    with pytest.raises(ValueError):
        slot_ke_dict([(t1, t1)])


# === U4c: Adapter Rencana & Validasi Snapshot Planner ===

RESP_CONTOH = {
    "status": "TERJADWAL",
    "estimasi_menit": 120,
    "dasar": {},
    "menit_tersedia": 180,
    "kecukupan": {"cukup": True, "selisih": 60},
    "blok": [{"mulai": "2026-12-09T08:00:00", "selesai": "2026-12-09T09:00:00"}],
    "verifikasi": {"valid": True, "pelanggaran": []},
}


def test_rencana_api_ke_ui_blok_terisi():
    hasil = rencana_api_ke_ui(RESP_CONTOH)
    assert hasil["blok"] == [(datetime(2026, 12, 9, 8, 0), datetime(2026, 12, 9, 9, 0))]


def test_rencana_api_ke_ui_kunci_lain_sama():
    hasil = rencana_api_ke_ui(RESP_CONTOH)
    for kunci in ("status", "estimasi_menit", "menit_tersedia", "kecukupan", "verifikasi"):
        assert hasil[kunci] == RESP_CONTOH[kunci]


def test_rencana_api_ke_ui_blok_kosong():
    resp_kosong = copy.deepcopy(RESP_CONTOH)
    resp_kosong["blok"] = []
    hasil = rencana_api_ke_ui(resp_kosong)
    assert hasil["blok"] == []


def test_rencana_api_ke_ui_masukan_tidak_berubah():
    salinan_awal = copy.deepcopy(RESP_CONTOH)
    rencana_api_ke_ui(RESP_CONTOH)
    assert RESP_CONTOH == salinan_awal


def test_rencana_api_ke_ui_tanpa_kunci_blok_error():
    resp_tanpa_blok = copy.deepcopy(RESP_CONTOH)
    del resp_tanpa_blok["blok"]
    with pytest.raises(KeyError):
        rencana_api_ke_ui(resp_tanpa_blok)


def _contoh_slot_dict():
    return [
        {"mulai": datetime(2026, 12, 9, 8, 0), "selesai": datetime(2026, 12, 9, 10, 0)},
        {"mulai": datetime(2026, 12, 10, 13, 0), "selesai": datetime(2026, 12, 10, 15, 0)},
    ]


def test_rencana_masih_berlaku_semuanya_sama():
    slot = _contoh_slot_dict()
    snapshot = {"tugas_id": 3, "slot": copy.deepcopy(slot), "maks_blok_menit": 60}
    assert rencana_masih_berlaku(snapshot, 3, slot, 60) is True


def test_rencana_masih_berlaku_tugas_id_beda():
    slot = _contoh_slot_dict()
    snapshot = {"tugas_id": 3, "slot": copy.deepcopy(slot), "maks_blok_menit": 60}
    assert rencana_masih_berlaku(snapshot, 99, slot, 60) is False


def test_rencana_masih_berlaku_slot_beda_jam_atau_jumlah():
    slot = _contoh_slot_dict()
    snapshot = {"tugas_id": 3, "slot": copy.deepcopy(slot), "maks_blok_menit": 60}

    # Jam berbeda
    slot_jam_beda = copy.deepcopy(slot)
    slot_jam_beda[0]["selesai"] = datetime(2026, 12, 9, 11, 0)
    assert rencana_masih_berlaku(snapshot, 3, slot_jam_beda, 60) is False

    # Jumlah elemen berbeda
    slot_jumlah_beda = slot[:1]
    assert rencana_masih_berlaku(snapshot, 3, slot_jumlah_beda, 60) is False


def test_rencana_masih_berlaku_maks_blok_menit_beda():
    slot = _contoh_slot_dict()
    snapshot = {"tugas_id": 3, "slot": copy.deepcopy(slot), "maks_blok_menit": 60}
    assert rencana_masih_berlaku(snapshot, 3, slot, 90) is False


def test_rencana_masih_berlaku_snapshot_none():
    slot = _contoh_slot_dict()
    assert rencana_masih_berlaku(None, 3, slot, 60) is False
