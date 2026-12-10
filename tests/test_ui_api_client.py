import copy
from datetime import datetime, timezone
import json

import httpx
import pytest

from apps.ui.api_client import (
    APITidakTersedia,
    DataTidakValid,
    DilarangAkses,
    Konflik,
    SelarasAPIError,
    SelarasClient,
    TidakDitemukan,
    TidakTerautentikasi,
)

SKOR_CONTOH = {
    "visual": 7,
    "aural": 5,
    "read_write": 6,
    "kinestetik": 8,
}

SLOT_TIRUAN = [{"mulai": "2026-12-07T08:00:00", "selesai": "2026-12-07T10:00:00"}]


def _klien(handler, token=None, base_url="http://127.0.0.1:8000"):
    return SelarasClient(
        base_url=base_url,
        token=token,
        transport=httpx.MockTransport(handler),
    )


# 1. daftar_profil: PUT tanpa token, path & body sesuai kontrak
def test_daftar_profil_mengirim_request_yang_benar():
    tangkapan = {}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["headers"] = dict(request.headers)
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(201, json={"user_id": "u-1", "token": "tok-baru"})

    client = _klien(handler)
    client.daftar_profil("u-1", "Fikri", SKOR_CONTOH)

    assert tangkapan["method"] == "PUT"
    assert tangkapan["path"] == "/api/v1/profile/u-1"
    assert "authorization" not in {k.lower() for k in tangkapan["headers"]}
    assert tangkapan["body"] == {
        "nama": "Fikri",
        "skor": SKOR_CONTOH,
    }


# 2. Respons 201 memuat "token": client.token terisi & hasil mengembalikan token
def test_daftar_profil_menyimpan_dan_mengembalikan_token():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            201,
            json={"user_id": "u-1", "nama": "Fikri", "token": "jwt-rahasia-201"},
        )

    client = _klien(handler)
    hasil = client.daftar_profil("u-1", "Fikri", SKOR_CONTOH)

    assert client.token == "jwt-rahasia-201"
    assert hasil["token"] == "jwt-rahasia-201"


# 3. ubah_profil dengan token: kirim Bearer & token tidak berubah saat 200
def test_ubah_profil_mengirim_bearer_dan_mempertahankan_token():
    tangkapan = {}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"user_id": "u-1", "nama": "Fikri Baru"})

    client = _klien(handler, token="jwt-awal-123")
    client.ubah_profil("u-1", "Fikri Baru", SKOR_CONTOH)

    assert tangkapan["method"] == "PUT"
    assert tangkapan["path"] == "/api/v1/profile/u-1"
    assert tangkapan["auth"] == "Bearer jwt-awal-123"
    assert tangkapan["body"] == {
        "nama": "Fikri Baru",
        "skor": SKOR_CONTOH,
        "program_studi": "Informatika",
        "semester": 5,
        "tanggal_mulai_semester": "",
        "durasi_blok_maks": 60,
    }
    assert client.token == "jwt-awal-123"


# 4. ambil_profil (siap di-parametrize untuk metode terproteksi lainnya nanti)
@pytest.mark.parametrize(
    "aksi,expected_method,expected_path",
    [
        (lambda c: c.ambil_profil("u-1"), "GET", "/api/v1/profile/u-1"),
    ],
)
def test_metode_terproteksi_mengirim_header_bearer(
    aksi, expected_method, expected_path
):
    tangkapan = {}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        return httpx.Response(200, json={"user_id": "u-1", "nama": "Fikri"})

    client = _klien(handler, token="token-aktif-999")
    aksi(client)

    assert tangkapan["method"] == expected_method
    assert tangkapan["path"] == expected_path
    assert tangkapan["auth"] == "Bearer token-aktif-999"


# 5 & U1b-9. Metode terproteksi tanpa token: langsung TidakTerautentikasi & handler tidak dipanggil
@pytest.mark.parametrize(
    "aksi",
    [
        lambda c: c.ambil_profil("u-1"),
        lambda c: c.ubah_profil("u-1", "Fikri", SKOR_CONTOH),
        lambda c: c.buat_tugas(
            judul="T1",
            jenis="makalah",
            bobot=3,
            tenggat="2026-12-10T23:59:00",
        ),
        lambda c: c.daftar_tugas(),
        lambda c: c.ambil_tugas(3),
        lambda c: c.ubah_status(3, "SELESAI"),
        lambda c: c.preview_jadwal(3, SLOT_TIRUAN),
        lambda c: c.konfirmasi_jadwal(3, SLOT_TIRUAN),
        lambda c: c.minta_saran(3, SLOT_TIRUAN),
    ],
)
def test_metode_terproteksi_tanpa_token_gagal_cepat_tanpa_request(aksi):
    dipanggil = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal dipanggil
        dipanggil = True
        return httpx.Response(200, json={})

    client = _klien(handler, token=None)

    with pytest.raises(TidakTerautentikasi) as exc_info:
        aksi(client)

    assert dipanggil is False
    assert exc_info.value.status_code == 401
    assert isinstance(exc_info.value.pesan, str)


# 6. Pemetaan status 401, 403, 404, 409, 422 ke subclass SelarasAPIError
@pytest.mark.parametrize(
    "status_code,kelas_error",
    [
        (401, TidakTerautentikasi),
        (403, DilarangAkses),
        (404, TidakDitemukan),
        (409, Konflik),
        (422, DataTidakValid),
    ],
)
def test_pemetaan_status_error_spesifik(status_code, kelas_error):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"detail": "Terjadi kesalahan"})

    client = _klien(handler, token="token-valid")

    with pytest.raises(kelas_error) as exc_info:
        client.ambil_profil("u-1")

    assert isinstance(exc_info.value, SelarasAPIError)
    assert exc_info.value.status_code == status_code
    assert isinstance(exc_info.value.pesan, str)


# 7. Detail string vs list (format 422 FastAPI): .pesan selalu str
@pytest.mark.parametrize(
    "payload_detail",
    [
        "Profil tidak ditemukan",
        [{"loc": ["body", "skor", "visual"], "msg": "Input should be a valid integer"}],
    ],
)
def test_detail_string_maupun_list_menghasilkan_pesan_str(payload_detail):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(422, json={"detail": payload_detail})

    client = _klien(handler, token="token-valid")

    with pytest.raises(DataTidakValid) as exc_info:
        client.ubah_profil("u-1", "Fikri", SKOR_CONTOH)

    assert isinstance(exc_info.value.pesan, str)
    assert len(exc_info.value.pesan) > 0


# 8. Kesalahan jaringan (ConnectError, ReadTimeout) -> APITidakTersedia
@pytest.mark.parametrize(
    "error_jaringan",
    [
        httpx.ConnectError("Koneksi ditolak"),
        httpx.ReadTimeout("Waktu tunggu habis"),
    ],
)
def test_error_jaringan_diterjemahkan_ke_api_tidak_tersedia(error_jaringan):
    def handler(request: httpx.Request) -> httpx.Response:
        raise error_jaringan

    client = _klien(handler, token="token-valid")

    with pytest.raises(APITidakTersedia) as exc_info:
        client.ambil_profil("u-1")

    assert isinstance(exc_info.value, SelarasAPIError)
    assert isinstance(exc_info.value.pesan, str)


# 9. Respons 500 -> SelarasAPIError induk, bukan salah satu subclass spesifik
def test_respons_500_melempar_selaras_api_error_induk():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"detail": "Internal Server Error"})

    client = _klien(handler, token="token-valid")

    with pytest.raises(SelarasAPIError) as exc_info:
        client.ambil_profil("u-1")

    assert type(exc_info.value) is SelarasAPIError
    assert exc_info.value.status_code == 500
    assert isinstance(exc_info.value.pesan, str)


# 10. Respons 200 bukan JSON (misal HTML dari proxy) -> SelarasAPIError, bukan JSONDecodeError
def test_respons_200_non_json_melempar_selaras_api_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html><body>502 Bad Gateway Proxy</body></html>",
            headers={"Content-Type": "text/html"},
        )

    client = _klien(handler, token="token-valid")

    with pytest.raises(SelarasAPIError) as exc_info:
        client.ambil_profil("u-1")

    assert not isinstance(exc_info.value, json.JSONDecodeError)
    assert isinstance(exc_info.value.pesan, str)


# 11. base_url berakhiran garis miring tidak menghasilkan //api/...
def test_base_url_trailing_slash_tidak_menghasilkan_double_slash():
    tangkapan = {}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["raw_path"] = request.url.raw_path.decode("ascii")
        return httpx.Response(200, json={"user_id": "u-1"})

    client = _klien(
        handler,
        token="token-valid",
        base_url="http://127.0.0.1:8000/",
    )
    client.ambil_profil("u-1")

    assert tangkapan["raw_path"] == "/api/v1/profile/u-1"
    assert "//" not in tangkapan["raw_path"]


# 12. repr(client) tidak membocorkan nilai token
def test_repr_client_tidak_memuat_token():
    token_rahasia = "super-secret-jwt-token-do-not-leak"
    client = _klien(lambda req: httpx.Response(200, json={}), token=token_rahasia)

    representasi = repr(client)
    assert token_rahasia not in representasi


# 13. _kirim menerima respons JSON berbentuk list (persiapan GET /api/v1/tasks)
def test_kirim_menerima_respons_json_berbentuk_list():
    payload_list = [
        {"task_id": "t-1", "judul": "Belajar VARK"},
        {"task_id": "t-2", "judul": "Kerjakan U1b"},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload_list)

    client = _klien(handler, token="token-valid")
    hasil = client._kirim("GET", "/api/v1/tasks", perlu_token=True)

    assert isinstance(hasil, list)
    assert hasil == payload_list


# 14. user_id dengan spasi/slash/tanda tanya di-encode aman di path URL
@pytest.mark.parametrize(
    "aksi,expected_raw_path",
    [
        (
            lambda c: c.ambil_profil("a b/c"),
            "/api/v1/profile/a%20b%2Fc",
        ),
        (
            lambda c: c.daftar_profil("a b/c", "Fikri", SKOR_CONTOH),
            "/api/v1/profile/a%20b%2Fc",
        ),
        (
            lambda c: c.ubah_profil("x?y", "Fikri", SKOR_CONTOH),
            "/api/v1/profile/x%3Fy",
        ),
    ],
)
def test_user_id_di_encode_pada_path_url(aksi, expected_raw_path):
    tangkapan = {}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["raw_path"] = request.url.raw_path.decode("ascii")
        return httpx.Response(200, json={"user_id": "ok"})

    client = _klien(handler, token="token-valid")
    aksi(client)

    assert tangkapan["raw_path"] == expected_raw_path


# U1b-1. buat_tugas: POST /api/v1/tasks, Bearer, body persis 5 kunci (extra="forbid")
def test_buat_tugas_mengirim_request_dan_mengembalikan_respons():
    tangkapan = {}
    respons_server = {"id": 10, "judul": "Laporan ML", "status": "BELUM"}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(201, json=respons_server)

    client = _klien(handler, token="token-tugas")
    hasil = client.buat_tugas(
        judul="Laporan ML",
        jenis="laporan_praktikum",
        bobot=4,
        tenggat="2026-12-10T23:59:00",
        matkul="Machine Learning",
    )

    assert tangkapan["method"] == "POST"
    assert tangkapan["path"] == "/api/v1/tasks"
    assert tangkapan["auth"] == "Bearer token-tugas"
    assert set(tangkapan["body"].keys()) == {
        "judul",
        "matkul",
        "jenis",
        "bobot",
        "tenggat",
    }
    assert tangkapan["body"] == {
        "judul": "Laporan ML",
        "matkul": "Machine Learning",
        "jenis": "laporan_praktikum",
        "bobot": 4,
        "tenggat": "2026-12-10T23:59:00",
    }
    assert hasil == respons_server


# U1b-2. buat_tugas dengan tenggat bertipe datetime dikonversi ke ISO string & default matkul=""
def test_buat_tugas_mengonversi_datetime_ke_iso_dan_default_matkul():
    tangkapan = {}
    waktu_tenggat = datetime(2026, 12, 12, 17, 30, tzinfo=timezone.utc)

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(201, json={"id": 11})

    client = _klien(handler, token="token-tugas")
    client.buat_tugas(
        judul="Kuis Jaringan",
        jenis="kuis",
        bobot=2,
        tenggat=waktu_tenggat,
    )

    assert tangkapan["body"]["tenggat"] == waktu_tenggat.isoformat()
    assert isinstance(tangkapan["body"]["tenggat"], str)
    assert tangkapan["body"]["matkul"] == ""


# U1b-3. daftar_tugas: GET /api/v1/tasks mengembalikan list
def test_daftar_tugas_mengembalikan_list():
    tangkapan = {}
    daftar_server = [
        {"id": 1, "judul": "Tugas A"},
        {"id": 2, "judul": "Tugas B"},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        return httpx.Response(200, json=daftar_server)

    client = _klien(handler, token="token-tugas")
    hasil = client.daftar_tugas()

    assert tangkapan["method"] == "GET"
    assert tangkapan["path"] == "/api/v1/tasks"
    assert tangkapan["auth"] == "Bearer token-tugas"
    assert isinstance(hasil, list)
    assert hasil == daftar_server


# U1b-4. ambil_tugas(3): GET /api/v1/tasks/3
def test_ambil_tugas_mengirim_get_dan_mengembalikan_dict():
    tangkapan = {}
    detail_server = {"id": 3, "judul": "Proyek Web", "status": "PROSES"}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        return httpx.Response(200, json=detail_server)

    client = _klien(handler, token="token-tugas")
    hasil = client.ambil_tugas(3)

    assert tangkapan["method"] == "GET"
    assert tangkapan["path"] == "/api/v1/tasks/3"
    assert tangkapan["auth"] == "Bearer token-tugas"
    assert hasil == detail_server


# U1b-5. ubah_status(3, "SELESAI"): PATCH /api/v1/tasks/3 dengan body {"status": "SELESAI"}
def test_ubah_status_mengirim_patch_dengan_body_status():
    tangkapan = {}
    respons_server = {"id": 3, "status": "SELESAI"}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=respons_server)

    client = _klien(handler, token="token-tugas")
    hasil = client.ubah_status(3, "SELESAI")

    assert tangkapan["method"] == "PATCH"
    assert tangkapan["path"] == "/api/v1/tasks/3"
    assert tangkapan["auth"] == "Bearer token-tugas"
    assert tangkapan["body"] == {"status": "SELESAI"}
    assert hasil == respons_server


# U1b-6. preview_jadwal: POST /api/v1/tasks/3/plan/preview (default 60 & custom 45)
@pytest.mark.parametrize(
    "kwargs,expected_maks",
    [
        ({}, 60),
        ({"maks_blok_menit": 45}, 45),
    ],
)
def test_preview_jadwal_mengirim_slot_dan_maks_blok(kwargs, expected_maks):
    tangkapan = {}
    respons_server = {"blok": [{"mulai": "08:00", "selesai": "08:45"}]}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=respons_server)

    client = _klien(handler, token="token-tugas")
    hasil = client.preview_jadwal(3, SLOT_TIRUAN, **kwargs)

    assert tangkapan["method"] == "POST"
    assert tangkapan["path"] == "/api/v1/tasks/3/plan/preview"
    assert tangkapan["auth"] == "Bearer token-tugas"
    assert tangkapan["body"] == {
        "slot_kosong": SLOT_TIRUAN,
        "maks_blok_menit": expected_maks,
    }
    assert hasil == respons_server


# U1b-6b. slot bertipe datetime dikonversi ke ISO string tanpa mengubah list/dict input asli
@pytest.mark.parametrize(
    "aksi",
    [
        lambda c, s: c.preview_jadwal(3, s),
        lambda c, s: c.konfirmasi_jadwal(3, s),
        lambda c, s: c.minta_saran(3, s),
    ],
)
def test_slot_bertipe_datetime_dikonversi_ke_iso_dan_input_tidak_berubah(aksi):
    tangkapan = {}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={})

    slot = [
        {
            "mulai": datetime(2026, 12, 7, 8, 0),
            "selesai": datetime(2026, 12, 7, 10, 0),
        }
    ]
    salinan = copy.deepcopy(slot)

    aksi(_klien(handler, token="t"), slot)

    assert tangkapan["body"]["slot_kosong"] == [
        {"mulai": "2026-12-07T08:00:00", "selesai": "2026-12-07T10:00:00"}
    ]
    assert slot == salinan


# U1b-7. konfirmasi_jadwal: POST /api/v1/tasks/3/plan/confirm
def test_konfirmasi_jadwal_mengirim_post_confirm():
    tangkapan = {}
    respons_server = {"status": "TERJADWAL", "blok": []}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=respons_server)

    client = _klien(handler, token="token-tugas")
    hasil = client.konfirmasi_jadwal(3, SLOT_TIRUAN)

    assert tangkapan["method"] == "POST"
    assert tangkapan["path"] == "/api/v1/tasks/3/plan/confirm"
    assert tangkapan["auth"] == "Bearer token-tugas"
    assert tangkapan["body"] == {
        "slot_kosong": SLOT_TIRUAN,
        "maks_blok_menit": 60,
    }
    assert hasil == respons_server


# U1b-8. minta_saran: POST /api/v1/tasks/3/advice dengan k=2 default
def test_minta_saran_mengirim_post_advice_dengan_k_default():
    tangkapan = {}
    respons_server = {"saran": ["Gunakan diagram alur"]}

    def handler(request: httpx.Request) -> httpx.Response:
        tangkapan["method"] = request.method
        tangkapan["path"] = request.url.path
        tangkapan["auth"] = request.headers.get("Authorization")
        tangkapan["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=respons_server)

    client = _klien(handler, token="token-tugas")
    hasil = client.minta_saran(3, SLOT_TIRUAN)

    assert tangkapan["method"] == "POST"
    assert tangkapan["path"] == "/api/v1/tasks/3/advice"
    assert tangkapan["auth"] == "Bearer token-tugas"
    assert tangkapan["body"] == {
        "slot_kosong": SLOT_TIRUAN,
        "maks_blok_menit": 60,
        "k": 2,
    }
    assert hasil == respons_server


# U1b-10. Pemetaan konteks error: konfirmasi_jadwal 409 -> Konflik, minta_saran 404 -> TidakDitemukan
@pytest.mark.parametrize(
    "aksi,status_code,kelas_error",
    [
        (lambda c: c.konfirmasi_jadwal(3, SLOT_TIRUAN), 409, Konflik),
        (lambda c: c.minta_saran(3, SLOT_TIRUAN), 404, TidakDitemukan),
    ],
)
def test_pemetaan_error_konteks_jadwal_dan_saran(aksi, status_code, kelas_error):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"detail": "Konflik atau tidak ditemukan"})

    client = _klien(handler, token="token-tugas")

    with pytest.raises(kelas_error) as exc_info:
        aksi(client)

    assert exc_info.value.status_code == status_code


# U1b-11. tugas_id harus int dan bukan bool -> ValueError dan tidak ada request terkirim
@pytest.mark.parametrize(
    "aksi",
    [
        lambda c: c.ambil_tugas("1/2"),
        lambda c: c.ambil_tugas(3.9),
        lambda c: c.ambil_tugas(True),
        lambda c: c.ubah_status("abc", "SELESAI"),
        lambda c: c.preview_jadwal("3?x=1", SLOT_TIRUAN),
        lambda c: c.konfirmasi_jadwal("1/2", SLOT_TIRUAN),
        lambda c: c.minta_saran("1/2", SLOT_TIRUAN),
    ],
)
def test_tugas_id_bukan_bilangan_bulat_melempar_value_error_tanpa_request(aksi):
    dipanggil = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal dipanggil
        dipanggil = True
        return httpx.Response(200, json={})

    client = _klien(handler, token="token-tugas")

    with pytest.raises(ValueError):
        aksi(client)

    assert dipanggil is False