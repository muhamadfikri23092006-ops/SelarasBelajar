from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, time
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
    """Menentukan modalitas VARK dominan mengikuti konvensi calculate_vark_scores di data.py."""
    if not isinstance(skor_ui, dict) or set(skor_ui.keys()) != set(_URUTAN_KUNCI_UI):
        raise ValueError(
            "Skor VARK UI harus memuat tepat empat kunci: Visual, Aural, Read/Write, dan Kinesthetic."
        )

    skor_terurut = {kunci: int(skor_ui[kunci]) for kunci in _URUTAN_KUNCI_UI}
    return max(skor_terurut, key=lambda k: skor_terurut[k])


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