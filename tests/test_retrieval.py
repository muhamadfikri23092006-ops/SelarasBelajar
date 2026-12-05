import copy
import json

import pytest

from services.rag.retrieval import muat_kartu, retrieve


def _kartu_mentah_valid(
    *,
    id_kartu: str = "T01",
    modality: str = "Visual",
    strategy_name: str = "Strategi Uji",
    description: str = "Deskripsi uji.",
    how_to_apply: list[str] | None = None,
    suitable_for: str = "Cocok untuk uji.",
    example_for_college_task: str = "Contoh tugas kuliah.",
    jenis_tugas: list[str] | None = None,
) -> dict:
    data: dict = {
        "id": id_kartu,
        "modality": modality,
        "strategy_name": strategy_name,
        "description": description,
        "how_to_apply": ["Langkah 1"] if how_to_apply is None else how_to_apply,
        "suitable_for": suitable_for,
        "example_for_college_task": example_for_college_task,
    }
    if jenis_tugas is not None:
        data["jenis_tugas"] = jenis_tugas
    return data


def _tulis_json(tmp_path, data: list[dict]):
    berkas = tmp_path / "cards.json"
    berkas.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return berkas


# 1. muat_kartu() pada berkas asli: 20 kartu, semua modalitas valid
def test_muat_kartu_berkas_asli_20_kartu_dan_modalitas_valid():
    kartu = muat_kartu()
    assert len(kartu) == 20

    modalitas_sah = {"visual", "aural", "read_write", "kinestetik"}
    for item in kartu:
        assert item["modalitas"] in modalitas_sah
        assert isinstance(item["id"], str) and item["id"]
        assert isinstance(item["judul"], str) and item["judul"]
        assert isinstance(item["deskripsi"], str) and item["deskripsi"]
        assert isinstance(item["langkah"], list) and len(item["langkah"]) > 0
        assert isinstance(item["cocok_untuk"], str)
        assert isinstance(item["contoh"], str)
        assert isinstance(item["jenis_tugas"], list)
        assert item["sumber"] is None or isinstance(item["sumber"], str)


# 2. Pemetaan modalitas (Aural/Auditory -> aural, dan seterusnya) pakai berkas kecil di tmp_path
@pytest.mark.parametrize(
    ("modality_mentah", "modalitas_normal"),
    [
        ("Visual", "visual"),
        ("visual", "visual"),
        ("Aural/Auditory", "aural"),
        ("Aural", "aural"),
        ("Auditory", "aural"),
        ("Read/Write", "read_write"),
        ("read_write", "read_write"),
        ("Kinesthetic", "kinestetik"),
        ("kinestetik", "kinestetik"),
    ],
)
def test_muat_kartu_pemetaan_modalitas(tmp_path, modality_mentah, modalitas_normal):
    berkas = _tulis_json(tmp_path, [_kartu_mentah_valid(modality=modality_mentah)])
    hasil = muat_kartu(berkas)
    assert len(hasil) == 1
    assert hasil[0]["modalitas"] == modalitas_normal


# 3. Kartu tidak valid -> ValueError (satu kasus per tes)
@pytest.mark.parametrize(
    "field_hilang",
    [
        "id",
        "modality",
        "strategy_name",
        "description",
        "how_to_apply",
        "suitable_for",
        "example_for_college_task",
    ],
)
def test_muat_kartu_field_wajib_hilang_value_error(tmp_path, field_hilang):
    item = _kartu_mentah_valid()
    del item[field_hilang]
    berkas = _tulis_json(tmp_path, [item])
    with pytest.raises(ValueError):
        muat_kartu(berkas)


def test_muat_kartu_modality_asing_value_error(tmp_path):
    berkas = _tulis_json(tmp_path, [_kartu_mentah_valid(modality="Olfactory")])
    with pytest.raises(ValueError):
        muat_kartu(berkas)


def test_muat_kartu_how_to_apply_kosong_value_error(tmp_path):
    berkas = _tulis_json(tmp_path, [_kartu_mentah_valid(how_to_apply=[])])
    with pytest.raises(ValueError):
        muat_kartu(berkas)


def test_muat_kartu_id_duplikat_value_error(tmp_path):
    berkas = _tulis_json(
        tmp_path,
        [
            _kartu_mentah_valid(id_kartu="DUP01", modality="Visual"),
            _kartu_mentah_valid(id_kartu="DUP01", modality="Aural"),
        ],
    )
    with pytest.raises(ValueError):
        muat_kartu(berkas)


# 3b. Validasi jenis_tugas di muat_kartu (Tugas 22b)
def test_muat_kartu_jenis_tugas_asing_value_error_memuat_id_dan_nilai(tmp_path):
    berkas = _tulis_json(
        tmp_path,
        [_kartu_mentah_valid(id_kartu="K99", jenis_tugas=["ngawur"])],
    )
    with pytest.raises(ValueError) as exc_info:
        muat_kartu(berkas)

    pesan = str(exc_info.value)
    assert "K99" in pesan
    assert "ngawur" in pesan


def test_muat_kartu_jenis_tugas_dinormalisasi_strip_dan_huruf_kecil(tmp_path):
    berkas = _tulis_json(
        tmp_path,
        [_kartu_mentah_valid(id_kartu="K10", jenis_tugas=["rangkuman", " Kuis "])],
    )
    hasil = muat_kartu(berkas)
    assert hasil[0]["jenis_tugas"] == ["rangkuman", "kuis"]


def test_muat_kartu_jenis_tugas_kosong_valid(tmp_path):
    berkas = _tulis_json(
        tmp_path,
        [_kartu_mentah_valid(id_kartu="K11", jenis_tugas=[])],
    )
    hasil = muat_kartu(berkas)
    assert hasil[0]["jenis_tugas"] == []


# 4. Urutan mengikuti skor VARK dominan
def test_retrieve_urutan_mengikuti_skor_vark_dominan():
    kartu_uji = [
        {"id": "V01", "modalitas": "visual", "judul": "V", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
        {"id": "A01", "modalitas": "aural", "judul": "A", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
        {"id": "R01", "modalitas": "read_write", "judul": "R", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
        {"id": "K01", "modalitas": "kinestetik", "judul": "K", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
    ]
    skor = {"visual": 3, "aural": 9, "read_write": 5, "kinestetik": 7}

    hasil = retrieve(skor_vark=skor, k=4, kartu=kartu_uji)
    assert [item["id"] for item in hasil] == ["A01", "K01", "R01", "V01"]


# 5. k membatasi jumlah hasil, dan k <= 0 -> ValueError
def test_retrieve_batas_k_dan_k_non_positif_value_error():
    kartu_uji = [
        {"id": f"V0{i}", "modalitas": "visual", "judul": f"V{i}", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None}
        for i in range(1, 5)
    ]

    hasil = retrieve(k=2, kartu=kartu_uji)
    assert len(hasil) == 2

    for k_invalid in (0, -1):
        with pytest.raises(ValueError):
            retrieve(k=k_invalid, kartu=kartu_uji)


# 6. Seri diurutkan menurut id secara menaik
def test_retrieve_seri_diurutkan_menurut_id():
    kartu_uji = [
        {"id": "K02", "modalitas": "kinestetik", "judul": "K2", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
        {"id": "A01", "modalitas": "aural", "judul": "A1", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
        {"id": "V01", "modalitas": "visual", "judul": "V1", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
    ]
    skor_seri = {"visual": 5, "aural": 5, "read_write": 5, "kinestetik": 5}

    hasil = retrieve(skor_vark=skor_seri, k=3, kartu=kartu_uji)
    assert [item["id"] for item in hasil] == ["A01", "K02", "V01"]


# 7. Filter jenis (eksplisit lebih atas, umum ikut, tidak cocok keluar)
def test_retrieve_filter_jenis_eksplisit_umum_dan_tidak_cocok():
    kartu_uji = [
        {"id": "V01", "modalitas": "visual", "judul": "Umum", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
        {"id": "V02", "modalitas": "visual", "judul": "Tidak Cocok", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": ["kuis"], "sumber": None},
        {"id": "V03", "modalitas": "visual", "judul": "Eksplisit", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": ["rangkuman", "makalah"], "sumber": None},
    ]
    skor = {"visual": 8, "aural": 4, "read_write": 4, "kinestetik": 4}

    hasil = retrieve(skor_vark=skor, jenis="rangkuman", k=5, kartu=kartu_uji)
    assert [item["id"] for item in hasil] == ["V03", "V01"]


# 8. skor_vark dengan kunci salah -> ValueError
@pytest.mark.parametrize(
    "skor_invalid",
    [
        {"visual": 8, "aural": 5, "read_write": 7},  # kunci kurang
        {"visual": 8, "aural": 5, "read_write": 7, "kinestetik": 4, "ekstra": 1},  # kunci asing
        {"visual": 8, "auditory": 5, "read_write": 7, "kinestetik": 4},  # nama kunci salah
    ],
)
def test_retrieve_skor_vark_kunci_salah_value_error(skor_invalid):
    kartu_uji = [
        {"id": "V01", "modalitas": "visual", "judul": "V", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
    ]
    with pytest.raises(ValueError):
        retrieve(skor_vark=skor_invalid, kartu=kartu_uji)


# 9. Daftar masukan tidak berubah
def test_retrieve_tidak_mengubah_daftar_masukan():
    kartu_asli = [
        {"id": "V02", "modalitas": "visual", "judul": "V2", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": [], "sumber": None},
        {"id": "A01", "modalitas": "aural", "judul": "A1", "deskripsi": "", "langkah": ["1"], "cocok_untuk": "", "contoh": "", "jenis_tugas": ["rangkuman"], "sumber": None},
    ]
    salinan_sebelum = copy.deepcopy(kartu_asli)
    skor = {"visual": 2, "aural": 9, "read_write": 4, "kinestetik": 4}

    _ = retrieve(skor_vark=skor, jenis="rangkuman", k=1, kartu=kartu_asli)
    assert kartu_asli == salinan_sebelum