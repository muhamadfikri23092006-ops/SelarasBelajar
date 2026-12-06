from __future__ import annotations

from datetime import date, datetime, time
import html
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

_PETA_KUNCI_VARK: dict[str, str] = {
    "Visual": "visual",
    "Aural": "aural",
    "Read/Write": "read_write",
    "Kinesthetic": "kinestetik",
}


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
    estimasi = int(rencana.get("estimasi_menit", 0))
    tersedia = int(rencana.get("menit_tersedia", 0))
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