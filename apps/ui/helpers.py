from __future__ import annotations
from collections.abc import Callable, Mapping
from datetime import date, datetime, time, timedelta

import html
import os
import re
from typing import Any

from apps.ui.api_client import (
    APITidakTersedia,
    DataTidakValid,
    DilarangAkses,
    Konflik,
    SelarasAPIError,
    TidakDitemukan,
    TidakTerautentikasi,
)

_NAMA_HARI = (
    "Senin",
    "Selasa",
    "Rabu",
    "Kamis",
    "Jumat",
    "Sabtu",
    "Minggu",
)

_NAMA_BULAN = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Agu",
    "Sep",
    "Okt",
    "Nov",
    "Des",
)

_URUTAN_KUNCI_UI: tuple[str, ...] = (
    "Visual",
    "Aural",
    "Read/Write",
    "Kinesthetic",
)

_PETA_KUNCI_VARK: dict[str, str] = {
    "Visual": "visual",
    "Aural": "aural",
    "Read/Write": "read_write",
    "Kinesthetic": "kinestetik",
}

_PETA_KUNCI_SERVER_KE_UI: dict[str, str] = {
    kunci_server: kunci_ui for kunci_ui, kunci_server in _PETA_KUNCI_VARK.items()
}

_POLA_USER_ID = re.compile(r"^[A-Za-z0-9._-]{3,32}$")


def bersihkan_user_id(teks: str) -> str:
    """Membersihkan spasi tepi user_id dan memvalidasi karakter serta panjang (3-32)."""
    if not isinstance(teks, str):
        raise ValueError("User ID harus berupa teks.")
    bersih = teks.strip()
    if not _POLA_USER_ID.fullmatch(bersih):
        raise ValueError(
            "User ID harus 3-32 karakter dan hanya boleh memuat huruf, angka, '-', '_', atau '.'."
        )
    return bersih


def ambil_base_url(env: Mapping[str, str] | None = None) -> str:
    """Membaca SELARAS_API_URL dari environment, default ke http://127.0.0.1:8000."""
    sumber = os.environ if env is None else env
    nilai = sumber.get("SELARAS_API_URL", "").strip()
    if not nilai:
        return "http://127.0.0.1:8000"
    return nilai.rstrip("/")


def petakan_skor_vark(skor_ui: dict[str, int]) -> dict[str, int]:
    """Mengubah skor kuesioner VARK dari format UI ke empat kunci server."""
    if not isinstance(skor_ui, dict) or set(skor_ui.keys()) != set(_PETA_KUNCI_VARK.keys()):
        raise ValueError(
            "Skor VARK UI harus memuat tepat empat kunci: Visual, Aural, Read/Write, dan Kinesthetic."
        )

    return {
        kunci_server: int(skor_ui[kunci_ui])
        for kunci_ui, kunci_server in _PETA_KUNCI_VARK.items()
    }


def skor_server_ke_ui(skor: dict[str, int]) -> dict[str, int]:
    """Kebalikan petakan_skor_vark: mengubah 4 kunci server ke 4 kunci UI."""
    if not isinstance(skor, dict) or set(skor.keys()) != set(_PETA_KUNCI_SERVER_KE_UI.keys()):
        raise ValueError(
            "Skor server harus memuat tepat empat kunci: visual, aural, read_write, dan kinestetik."
        )

    return {
        kunci_ui: int(skor[kunci_server])
        for kunci_ui, kunci_server in _PETA_KUNCI_VARK.items()
    }


def preferensi_dominan(skor_ui: dict[str, int]) -> str:
    """Menentukan modalitas VARK dominan (atau gabungan seri dengan ' & ') dari skor UI."""
    if not isinstance(skor_ui, dict) or set(skor_ui.keys()) != set(_URUTAN_KUNCI_UI):
        raise ValueError(
            "Skor VARK UI harus memuat tepat empat kunci: Visual, Aural, Read/Write, dan Kinesthetic."
        )

    skor_terurut = {kunci: int(skor_ui[kunci]) for kunci in _URUTAN_KUNCI_UI}
    nilai_tertinggi = max(skor_terurut.values())
    if nilai_tertinggi <= 0:
        return "Belum Dites"
    teratas = [kunci for kunci, nilai in skor_terurut.items() if nilai == nilai_tertinggi]
    return " & ".join(teratas)


def buat_slot_kosong(
    tanggal: date,
    jam_mulai: time,
    jam_selesai: time,
) -> list[dict[str, datetime]]:
    """Membentuk daftar satu slot kosong dari tanggal dan rentang jam."""
    mulai = datetime.combine(tanggal, jam_mulai)
    selesai = datetime.combine(tanggal, jam_selesai)
    if selesai <= mulai:
        raise ValueError("Jam selesai harus lebih lambat daripada jam mulai.")
    return [{"mulai": mulai, "selesai": selesai}]


def bisa_dikonfirmasi(rencana: dict[str, Any]) -> bool:
    """Mengembalikan True hanya jika status TERJADWAL dan verifikasi valid."""
    verifikasi = rencana.get("verifikasi")
    return (
        rencana.get("status") == "TERJADWAL"
        and isinstance(verifikasi, dict)
        and bool(verifikasi.get("valid")) is True
    )


def kekurangan_menit(rencana: dict[str, Any]) -> int:
    """Menghitung selisih kekurangan waktu belajar dalam menit (minimal 0)."""
    estimasi = int(rencana["estimasi_menit"])
    tersedia = int(rencana["menit_tersedia"])
    return max(0, estimasi - tersedia)


def _ke_datetime(nilai: datetime | str) -> datetime:
    if isinstance(nilai, datetime):
        return nilai
    return datetime.fromisoformat(nilai)


def format_blok(blok: dict[str, datetime | str]) -> str:
    """Memformat satu blok jadwal ke 'Hari, Tgl Bln Tahun, HH:MM-HH:MM' tanpa locale OS."""
    mulai = _ke_datetime(blok["mulai"])
    selesai = _ke_datetime(blok["selesai"])

    nama_hari = _NAMA_HARI[mulai.weekday()]
    nama_bulan = _NAMA_BULAN[mulai.month]
    return (
        f"{nama_hari}, {mulai.day} {nama_bulan} {mulai.year}, "
        f"{mulai:%H:%M}-{selesai:%H:%M}"
    )


def pesan_error_ramah(exc: Exception) -> str:
    """Menerjemahkan exception API menjadi satu kalimat ramah berbahasa Indonesia."""
    if isinstance(exc, APITidakTersedia):
        return (
            "Server API tidak dapat dihubungi; pastikan backend uvicorn sudah dijalankan."
        )
    if isinstance(exc, TidakTerautentikasi):
        return "Sesi berakhir atau token tidak valid, silakan masuk kembali."
    if isinstance(exc, DilarangAkses):
        return "Anda tidak memiliki izin akses untuk melakukan tindakan ini."
    if isinstance(exc, TidakDitemukan):
        return "Data atau tugas yang diminta tidak ditemukan di server."
    if isinstance(exc, Konflik):
        return "Terjadi konflik status atau jadwal pada data tugas ini."
    if isinstance(exc, DataTidakValid):
        return "Data yang dikirimkan tidak valid, periksa kembali isian formulir Anda."
    if isinstance(exc, SelarasAPIError):
        return f"Terjadi gangguan pada server API: {exc.pesan}"
    return f"Terjadi kesalahan tak terduga: {exc}"


def aman_html(teks: Any) -> str:
    """Melakukan escape karakter HTML untuk teks dinamis dari API."""
    return html.escape(str(teks), quote=True)


# === U4a: Adapter Server <-> UI ===

_STATUS_SERVER_KE_UI: dict[str, str] = {
    "BARU": "Belum Dimulai",
    "DIKERJAKAN": "Sedang Dikerjakan",
    "SELESAI": "Selesai",
}
_STATUS_UI_KE_SERVER: dict[str, str] = {v: k for k, v in _STATUS_SERVER_KE_UI.items()}


def status_server_ke_ui(status: str) -> str:
    """Memetakan kode status server ke label status UI."""
    if status not in _STATUS_SERVER_KE_UI:
        raise ValueError(f"Status server tidak dikenal: {status!r}")
    return _STATUS_SERVER_KE_UI[status]


def status_ui_ke_server(status: str) -> str:
    """Memetakan label status UI ke kode status server."""
    if status not in _STATUS_UI_KE_SERVER:
        raise ValueError(f"Status UI tidak dikenal: {status!r}")
    return _STATUS_UI_KE_SERVER[status]


def _ke_datetime(nilai: str | datetime) -> datetime:
    if isinstance(nilai, datetime):
        return nilai
    if isinstance(nilai, str):
        return datetime.fromisoformat(nilai)
    raise TypeError(f"Nilai waktu harus str ISO atau datetime, bukan {type(nilai).__name__}")


def tugas_api_ke_ui(
    tugas: dict,
    hitung_estimasi: Callable[[str, float], int],
) -> dict:
    """Mengubah dict TaskOut dari API menjadi struktur tugas untuk tampilan UI."""
    jenis = tugas["jenis"]
    bobot = tugas["bobot"]
    estimasi = int(hitung_estimasi(jenis, bobot))
    blok_ui = [
        (_ke_datetime(b["mulai"]), _ke_datetime(b["selesai"]))
        for b in tugas["blok"]
    ]
    return {
        "id": tugas["id"],
        "nama": tugas["judul"],
        "matkul": tugas["matkul"],
        "jenis": jenis,
        "bobot": bobot,
        "tenggat": _ke_datetime(tugas["tenggat"]),
        "status": status_server_ke_ui(tugas["status"]),
        "estimasi_menit": estimasi,
        "blok": blok_ui,
    }


def slot_ke_dict(free_slots: list[tuple[datetime, datetime]]) -> list[dict[str, datetime]]:
    """Mengubah daftar tuple slot (mulai, selesai) menjadi list dict datetime untuk API."""
    hasil: list[dict[str, datetime]] = []
    for slot in free_slots:
        if not isinstance(slot, tuple) or len(slot) != 2:
            raise ValueError("Setiap slot harus berupa tuple (mulai, selesai).")
        mulai, selesai = slot
        if not isinstance(mulai, datetime) or not isinstance(selesai, datetime):
            raise ValueError("Nilai mulai dan selesai pada slot harus bertipe datetime.")
        if selesai <= mulai:
            raise ValueError("Waktu selesai slot harus lebih besar dari waktu mulai.")
        hasil.append({"mulai": mulai, "selesai": selesai})
    return hasil


# === U4c: Adapter Rencana & Validasi Snapshot Planner ===

def rencana_api_ke_ui(resp: dict) -> dict:
    """Mengubah respons rencana dari API menjadi struktur yang siap ditampilkan UI."""
    blok_mentah = resp["blok"]
    blok_ui = [
        (_ke_datetime(b["mulai"]), _ke_datetime(b["selesai"]))
        for b in blok_mentah
    ]
    return {**resp, "blok": blok_ui}


def rencana_masih_berlaku(
    snapshot: dict | None,
    tugas_id: int,
    slot_dict: list[dict],
    maks_blok_menit: int,
) -> bool:
    """Memeriksa apakah pratinjau rencana pada snapshot masih sesuai dengan input saat ini."""
    if snapshot is None:
        return False
    return (
        snapshot["tugas_id"] == tugas_id
        and snapshot["slot"] == slot_dict
        and snapshot["maks_blok_menit"] == maks_blok_menit
    )

DURASI_MINIMAL_SLOT_MENIT = 60

# (selisih hari dari hari ini, jam mulai, jam selesai)
_POLA_SLOT_DEFAULT = (
    (0, 14, 17),
    (1, 9, 12),
    (1, 14, 17),
    (2, 9, 12),
    (2, 13, 16),
)


def _bulatkan_ke_atas_jam(waktu: datetime) -> datetime:
    dasar = waktu.replace(minute=0, second=0, microsecond=0)
    return dasar if dasar == waktu else dasar + timedelta(hours=1)




def buat_slot_default(sekarang: datetime) -> list[tuple[datetime, datetime]]:
    awal_hari = sekarang.replace(hour=0, minute=0, second=0, microsecond=0)
    kandidat = [
        (awal_hari.replace(hour=14, minute=0), awal_hari.replace(hour=17, minute=0)),
        ((awal_hari + timedelta(days=1)).replace(hour=9, minute=0), (awal_hari + timedelta(days=1)).replace(hour=12, minute=0)),
        ((awal_hari + timedelta(days=1)).replace(hour=14, minute=0), (awal_hari + timedelta(days=1)).replace(hour=17, minute=0)),
        ((awal_hari + timedelta(days=2)).replace(hour=9, minute=0), (awal_hari + timedelta(days=2)).replace(hour=12, minute=0)),
        ((awal_hari + timedelta(days=2)).replace(hour=13, minute=0), (awal_hari + timedelta(days=2)).replace(hour=16, minute=0)),
    ]

    hasil: list[tuple[datetime, datetime]] = []
    for mulai, selesai in kandidat:
        if selesai <= sekarang:
            continue
        mulai_efektif = mulai
        if mulai < sekarang:
            if mulai.date() == sekarang.date():
                mulai_efektif = _bulatkan_ke_atas_jam(sekarang)
            else:
                mulai_efektif = sekarang
        if (selesai - mulai_efektif).total_seconds() < 3600:
            continue
        hasil.append((mulai_efektif, selesai))
    return hasil
_LABEL_SUMBER_PENJELASAN = {
    "templat": "Penjelasan otomatis (templat)",
    "llm": "Penjelasan dari penyedia LLM terkonfigurasi",
}


def label_sumber_penjelasan(sumber: str) -> str:
    try:
        return _LABEL_SUMBER_PENJELASAN[sumber]
    except KeyError:
        raise ValueError(f"sumber_penjelasan tidak dikenal: {sumber!r}") from None


def teks_sumber_kartu(sumber: str | None) -> str:
    if sumber is None or not sumber.strip():
        return "Sumber: Disusun oleh Tim SelarasBelajar"
    return f"Sumber: {sumber.strip()}"


def format_jejak(jejak: list[dict]) -> list[str]:
    hasil: list[str] = []
    for langkah in jejak:
        nama = langkah["langkah"]
        if nama == "plan_task":
            hasil.append(f"Rencana dihitung oleh kode (status: {langkah['status']}).")
        elif nama == "retrieve":
            id_kartu = ", ".join(langkah["kartu_id"]) or "tidak ada"
            hasil.append(f"Kartu strategi dipilih: {id_kartu}.")
        elif nama == "llm_gagal":
            hasil.append("LLM tidak tersedia, memakai penjelasan templat.")
        elif nama == "templat":
            hasil.append("Penjelasan disusun dari templat.")
        else:
            hasil.append(nama)
    return hasil
