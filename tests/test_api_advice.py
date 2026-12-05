from apps.api.main import app, get_llm
from services.llm.adapter import MockLLM
from services.tools.effort import MENIT_DASAR
from tests.conftest import buat_profil_dengan_token

JENIS_VALID = next(iter(MENIT_DASAR.keys()))


def _buat_tugas(
    client,
    headers: dict[str, str],
    *,
    judul: str = "Tugas Rahasia Kriptografi",
    matkul: str = "Keamanan Informasi",
    bobot: float = 0.0,
    tenggat: str = "2026-12-15T23:59:00",
) -> int:
    resp = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "judul": judul,
            "matkul": matkul,
            "jenis": JENIS_VALID,
            "bobot": bobot,
            "tenggat": tenggat,
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _slot_cukup_json() -> list[dict[str, str]]:
    return [
        {
            "mulai": "2026-12-06T08:00:00",
            "selesai": "2026-12-06T12:00:00",
        }
    ]


def _slot_sempit_json() -> list[dict[str, str]]:
    return [
        {
            "mulai": "2026-12-06T08:00:00",
            "selesai": "2026-12-06T08:05:00",
        }
    ]


# 1. Tanpa token -> 401
def test_advice_tanpa_token_401(client):
    headers = buat_profil_dengan_token(client, user_id="u01")
    tugas_id = _buat_tugas(client, headers)

    resp = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        json={"slot_kosong": _slot_cukup_json()},
    )
    assert resp.status_code == 401


# 2. Tugas milik user lain -> 404
def test_advice_tugas_milik_user_lain_404(client):
    headers_u01 = buat_profil_dengan_token(client, user_id="u01")
    headers_u02 = buat_profil_dengan_token(client, user_id="u02", nama="Budi")
    tugas_u01 = _buat_tugas(client, headers_u01)

    mock = MockLLM(balasan="Tidak boleh terpanggil")
    app.dependency_overrides[get_llm] = lambda: mock

    resp = client.post(
        f"/api/v1/tasks/{tugas_u01}/advice",
        headers=headers_u02,
        json={"slot_kosong": _slot_cukup_json()},
    )
    assert resp.status_code == 404
    assert mock.panggilan == []


# 3. Sukses (MockLLM(balasan="X") lewat override): 200, rencana.status == "TERJADWAL",
#    penjelasan == "X", sumber_penjelasan == "llm", jumlah kartu = k, urutan jejak benar,
#    dan rencana.blok berisi string (bukan datetime)
def test_advice_sukses_200(client):
    headers = buat_profil_dengan_token(client, user_id="u01")
    tugas_id = _buat_tugas(client, headers)

    mock = MockLLM(balasan="X")
    app.dependency_overrides[get_llm] = lambda: mock

    resp = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={
            "slot_kosong": _slot_cukup_json(),
            "maks_blok_menit": 60,
            "k": 3,
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["rencana"]["status"] == "TERJADWAL"
    assert len(data["rencana"]["blok"]) >= 1
    for blok in data["rencana"]["blok"]:
        assert isinstance(blok["mulai"], str)
        assert isinstance(blok["selesai"], str)

    assert data["penjelasan"] == "X"
    assert data["sumber_penjelasan"] == "llm"
    assert len(data["kartu"]) == 3
    for kartu in data["kartu"]:
        assert {
            "id",
            "modalitas",
            "judul",
            "deskripsi",
            "langkah",
            "cocok_untuk",
            "contoh",
            "sumber",
        }.issubset(kartu.keys())

    assert [j["langkah"] for j in data["jejak"]] == ["plan_task", "retrieve", "llm"]
    assert len(mock.panggilan) == 1


# 4. Waktu tidak cukup: 200, sumber_penjelasan == "templat", dan mock.panggilan == []
def test_advice_waktu_tidak_cukup_200_templat(client):
    headers = buat_profil_dengan_token(client, user_id="u01")
    tugas_id = _buat_tugas(client, headers)

    mock = MockLLM(balasan="Tidak boleh terpanggil")
    app.dependency_overrides[get_llm] = lambda: mock

    resp = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={"slot_kosong": _slot_sempit_json()},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["rencana"]["status"] == "WAKTU_TIDAK_CUKUP"
    assert data["sumber_penjelasan"] == "templat"
    assert isinstance(data["penjelasan"], str) and data["penjelasan"].strip()
    assert mock.panggilan == []
    assert [j["langkah"] for j in data["jejak"]] == [
        "plan_task",
        "retrieve",
        "templat",
    ]


# 5. Tidak menulis DB: sesudah advice, GET /tasks/{id} masih blok == [] dan BELUM_DIRENCANAKAN
def test_advice_tidak_menulis_ke_database(client):
    headers = buat_profil_dengan_token(client, user_id="u01")
    tugas_id = _buat_tugas(client, headers)

    mock = MockLLM(balasan="Saran simulasi")
    app.dependency_overrides[get_llm] = lambda: mock

    resp_advice = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={"slot_kosong": _slot_cukup_json()},
    )
    assert resp_advice.status_code == 200
    assert resp_advice.json()["rencana"]["status"] == "TERJADWAL"

    resp_get = client.get(f"/api/v1/tasks/{tugas_id}", headers=headers)
    assert resp_get.status_code == 200
    tugas_db = resp_get.json()
    assert tugas_db["blok"] == []
    assert tugas_db["status_rencana"] == "BELUM_DIRENCANAKAN"


# 6. Tugas SELESAI -> 409
def test_advice_tugas_selesai_409(client):
    headers = buat_profil_dengan_token(client, user_id="u01")
    tugas_id = _buat_tugas(client, headers)

    resp_patch = client.patch(
        f"/api/v1/tasks/{tugas_id}",
        headers=headers,
        json={"status": "SELESAI"},
    )
    assert resp_patch.status_code == 200

    mock = MockLLM(balasan="Tidak boleh terpanggil")
    app.dependency_overrides[get_llm] = lambda: mock

    resp = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={"slot_kosong": _slot_cukup_json()},
    )
    assert resp.status_code == 409
    assert mock.panggilan == []


# 7. Body berisi field tambahan (misal blok) -> 422, dan k=0 -> 422
def test_advice_validasi_body_dan_k_422(client):
    headers = buat_profil_dengan_token(client, user_id="u01")
    tugas_id = _buat_tugas(client, headers)

    mock = MockLLM(balasan="Tidak boleh terpanggil")
    app.dependency_overrides[get_llm] = lambda: mock

    resp_extra = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={"slot_kosong": _slot_cukup_json(), "blok": []},
    )
    assert resp_extra.status_code == 422

    resp_k_nol = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={"slot_kosong": _slot_cukup_json(), "k": 0},
    )
    assert resp_k_nol.status_code == 422
    assert mock.panggilan == []


# 8. Privasi ujung ke ujung: mock.panggilan[0] tidak memuat judul tugas, nama profil, user_id, atau token
def test_advice_privasi_ujung_ke_ujung(client):
    user_id_rahasia = "user_rahasia_77"
    nama_rahasia = "Muhamad Fikri Rahasia"
    judul_rahasia = "Proposal Rahasia Proyek Akhir"
    matkul_rahasia = "Keamanan Siber Lanjut"

    headers = buat_profil_dengan_token(
        client,
        user_id=user_id_rahasia,
        nama=nama_rahasia,
    )
    token_rahasia = headers["Authorization"].removeprefix("Bearer ")
    tugas_id = _buat_tugas(
        client,
        headers,
        judul=judul_rahasia,
        matkul=matkul_rahasia,
    )

    mock = MockLLM(balasan="Penjelasan aman")
    app.dependency_overrides[get_llm] = lambda: mock

    resp = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={"slot_kosong": _slot_cukup_json()},
    )
    assert resp.status_code == 200
    assert len(mock.panggilan) == 1

    prompt_terkirim = (
        mock.panggilan[0]["sistem"] + "\n" + mock.panggilan[0]["pengguna"]
    )
    for rahasia in (
        judul_rahasia,
        matkul_rahasia,
        nama_rahasia,
        user_id_rahasia,
        token_rahasia,
    ):
        assert rahasia not in prompt_terkirim


# 9. Skor VARK dari profil: profil dengan skor aural dominan -> kartu pertama bermodalitas aural
def test_advice_menggunakan_skor_vark_dari_profil(client):
    skor_aural_dominan = {
        "visual": 2,
        "aural": 10,
        "read_write": 3,
        "kinestetik": 4,
    }
    headers = buat_profil_dengan_token(
        client,
        user_id="u_aural",
        nama="Pendengar Aktif",
        skor=skor_aural_dominan,
    )
    tugas_id = _buat_tugas(client, headers)

    mock = MockLLM(balasan="Saran untuk profil aural")
    app.dependency_overrides[get_llm] = lambda: mock

    resp = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={"slot_kosong": _slot_cukup_json(), "k": 2},
    )
    assert resp.status_code == 200
    kartu = resp.json()["kartu"]
    assert len(kartu) == 2
    assert kartu[0]["modalitas"] == "aural"

# 10. Ujung ke ujung (Tugas 19): MockLLM(gagal=True) lewat dependency_overrides -> 200, sumber_penjelasan == "templat"
def test_advice_llm_gagal_fallback_templat_200(client):
    headers = buat_profil_dengan_token(client, user_id="u01")
    tugas_id = _buat_tugas(client, headers)

    mock = MockLLM(balasan="Tidak akan tampil", gagal=True)
    app.dependency_overrides[get_llm] = lambda: mock

    resp = client.post(
        f"/api/v1/tasks/{tugas_id}/advice",
        headers=headers,
        json={"slot_kosong": _slot_cukup_json()},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["sumber_penjelasan"] == "templat"
    assert isinstance(data["penjelasan"], str) and data["penjelasan"].strip()
    assert len(mock.panggilan) == 1
    assert [j["langkah"] for j in data["jejak"]] == [
        "plan_task",
        "retrieve",
        "llm_gagal",
        "templat",
    ]