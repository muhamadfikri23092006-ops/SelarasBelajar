from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from services.tools.effort import MENIT_DASAR

DEFAULT_CARDS_PATH = (
    Path(__file__).resolve().parents[2] / "knowledge" / "strategy_cards.json"
)

_PEMETAAN_MODALITAS: dict[str, str] = {
    "visual": "visual",
    "aural": "aural",
    "auditory": "aural",
    "aural/auditory": "aural",
    "read/write": "read_write",
    "read_write": "read_write",
    "readwrite": "read_write",
    "kinesthetic": "kinestetik",
    "kinestetik": "kinestetik",
}

_FIELD_WAJIB = (
    "id",
    "modality",
    "strategy_name",
    "description",
    "how_to_apply",
    "suitable_for",
    "example_for_college_task",
)

_KUNCI_VARK_SAH = {"visual", "aural", "read_write", "kinestetik"}


def _normalisasi_modalitas(nilai: Any) -> str:
    if not isinstance(nilai, str) or not nilai.strip():
        raise ValueError(f"Modalitas tidak valid: {nilai!r}")
    kunci = nilai.strip().lower()
    if kunci not in _PEMETAAN_MODALITAS:
        raise ValueError(f"Modalitas tidak dikenal: {nilai!r}")
    return _PEMETAAN_MODALITAS[kunci]


def muat_kartu(path: str | Path = DEFAULT_CARDS_PATH) -> list[dict[str, Any]]:
    """Memuat dan menormalkan daftar kartu strategi belajar dari berkas JSON."""
    lokasi = Path(path)
    if not lokasi.exists():
        raise ValueError(f"Berkas kartu tidak ditemukan: {lokasi}")

    try:
        data_mentah = json.loads(lokasi.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise ValueError(f"Format JSON tidak valid: {err}") from err

    if not isinstance(data_mentah, list):
        raise ValueError("Isi berkas kartu harus berupa list JSON.")

    jenis_tugas_sah = set(MENIT_DASAR.keys())
    hasil: list[dict[str, Any]] = []
    id_terlihat: set[str] = set()

    for indeks, item in enumerate(data_mentah):
        if not isinstance(item, dict):
            raise ValueError(f"Elemen kartu ke-{indeks} bukan objek dict.")

        for field in _FIELD_WAJIB:
            if field not in item or item[field] is None:
                raise ValueError(
                    f"Field wajib '{field}' hilang pada kartu indeks {indeks}."
                )

        id_kartu = item["id"]
        if not isinstance(id_kartu, str) or not id_kartu.strip():
            raise ValueError(f"Field 'id' tidak valid pada kartu indeks {indeks}.")
        id_kartu = id_kartu.strip()
        if id_kartu in id_terlihat:
            raise ValueError(f"ID kartu duplikat terdeteksi: '{id_kartu}'.")
        id_terlihat.add(id_kartu)

        modalitas = _normalisasi_modalitas(item["modality"])

        langkah = item["how_to_apply"]
        if (
            not isinstance(langkah, list)
            or len(langkah) == 0
            or not all(isinstance(s, str) and s.strip() for s in langkah)
        ):
            raise ValueError(
                f"Field 'how_to_apply' harus berupa list non-kosong pada kartu '{id_kartu}'."
            )

        for field_teks in (
            "strategy_name",
            "description",
            "suitable_for",
            "example_for_college_task",
        ):
            if not isinstance(item[field_teks], str) or not item[field_teks].strip():
                raise ValueError(
                    f"Field '{field_teks}' tidak valid pada kartu '{id_kartu}'."
                )

        jenis_tugas_mentah = item.get("jenis_tugas", [])
        if jenis_tugas_mentah is None:
            jenis_tugas: list[str] = []
        elif isinstance(jenis_tugas_mentah, list) and all(
            isinstance(j, str) for j in jenis_tugas_mentah
        ):
            jenis_tugas = []
            for nilai_mentah in jenis_tugas_mentah:
                nilai_bersih = nilai_mentah.strip().lower()
                if not nilai_bersih:
                    continue
                if nilai_bersih not in jenis_tugas_sah:
                    raise ValueError(
                        f"Nilai jenis_tugas '{nilai_mentah}' tidak valid pada kartu '{id_kartu}'. "
                        f"Pilihan sah: {sorted(jenis_tugas_sah)}."
                    )
                jenis_tugas.append(nilai_bersih)
        else:
            raise ValueError(
                f"Field 'jenis_tugas' harus berupa list string pada kartu '{id_kartu}'."
            )

        sumber = item.get("sumber", None)
        if sumber is not None and not isinstance(sumber, str):
            raise ValueError(
                f"Field 'sumber' harus berupa string atau None pada kartu '{id_kartu}'."
            )

        hasil.append(
            {
                "id": id_kartu,
                "modalitas": modalitas,
                "judul": item["strategy_name"].strip(),
                "deskripsi": item["description"].strip(),
                "langkah": [s.strip() for s in langkah],
                "cocok_untuk": item["suitable_for"].strip(),
                "contoh": item["example_for_college_task"].strip(),
                "jenis_tugas": jenis_tugas,
                "sumber": sumber,
            }
        )

    return hasil


def retrieve(
    *,
    skor_vark: dict[str, int | float] | None = None,
    jenis: str | None = None,
    k: int = 3,
    kartu: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Mengambil k kartu strategi terbaik berdasarkan skor VARK dan kecocokan jenis tugas."""
    if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
        raise ValueError("Parameter 'k' harus berupa bilangan bulat lebih besar dari 0.")

    if skor_vark is not None:
        if not isinstance(skor_vark, dict) or set(skor_vark.keys()) != _KUNCI_VARK_SAH:
            raise ValueError(
                "Parameter 'skor_vark' harus memiliki tepat kunci: "
                "visual, aural, read_write, kinestetik."
            )
        for nama_kunci, nilai_skor in skor_vark.items():
            if isinstance(nilai_skor, bool) or not isinstance(nilai_skor, (int, float)):
                raise ValueError(
                    f"Skor VARK untuk '{nama_kunci}' harus berupa angka."
                )

    sumber_kartu = muat_kartu() if kartu is None else list(kartu)

    jenis_normal = (
        jenis.strip().lower() if isinstance(jenis, str) and jenis.strip() else None
    )

    kandidat: list[tuple[int, float, str, dict[str, Any]]] = []
    for item in sumber_kartu:
        jenis_kartu = [
            j.strip().lower()
            for j in item.get("jenis_tugas", [])
            if isinstance(j, str) and j.strip()
        ]

        if jenis_normal is None:
            prioritas_jenis = 0
        else:
            if len(jenis_kartu) == 0:
                prioritas_jenis = 0
            elif jenis_normal in jenis_kartu:
                prioritas_jenis = 1
            else:
                continue

        skor_modalitas = (
            float(skor_vark[item["modalitas"]]) if skor_vark is not None else 0.0
        )

        kandidat.append((prioritas_jenis, skor_modalitas, item["id"], item))

    kandidat.sort(key=lambda tup: (-tup[0], -tup[1], tup[2]))
    terurut = [tup[3] for tup in kandidat]
    if k <= 1 or len(terurut) <= 1:
        return terurut[:k]

    hasil: list[dict[str, Any]] = [terurut[0]]
    modalitas_terpakai: set[str] = {str(terurut[0].get("modalitas") or "").lower()}
    terpakai_id: set[str] = {str(terurut[0].get("id") or id(terurut[0]))}

    for item in terurut[1:]:
        if len(hasil) >= k:
            break
        mod = str(item.get("modalitas") or "").lower()
        cid = str(item.get("id") or id(item))
        if cid not in terpakai_id and mod not in modalitas_terpakai:
            hasil.append(item)
            modalitas_terpakai.add(mod)
            terpakai_id.add(cid)

    for item in terurut[1:]:
        if len(hasil) >= k:
            break
        cid = str(item.get("id") or id(item))
        if cid not in terpakai_id:
            hasil.append(item)
            terpakai_id.add(cid)

    return hasil[:k]
