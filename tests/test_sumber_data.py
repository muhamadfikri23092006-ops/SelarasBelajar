from __future__ import annotations

from datetime import datetime
import pytest
from apps.ui.sumber_data import muat_tugas, hitung_estimasi_ui


class KlienTiruan:
    def __init__(self, respons=None, error=None):
        self._respons = respons if respons is not None else []
        self._error = error
        self.dipanggil = 0

    def daftar_tugas(self):
        self.dipanggil += 1
        if self._error is not None:
            raise self._error
        return self._respons


def test_muat_tugas_daftar_kosong():
    klien = KlienTiruan(respons=[])
    hasil = muat_tugas(klien, hitung_estimasi=lambda j, b: 60)
    assert hasil == []
    assert klien.dipanggil == 1


def test_muat_tugas_dua_tugas():
    data_api = [
        {
            "id": 1,
            "user_id": "u_01",
            "judul": "Kuis Struktur Data",
            "matkul": "Struktur Data",
            "jenis": "makalah",
            "bobot": 0.1,
            "tenggat": "2026-12-10T10:00:00",
            "status": "BARU",
            "status_rencana": "BELUM",
            "blok": [],
        },
        {
            "id": 2,
            "user_id": "u_01",
            "judul": "Makalah Keamanan",
            "matkul": "Keamanan Siber",
            "jenis": "Makalah",
            "bobot": 0.2,
            "tenggat": "2026-12-15T23:59:00",
            "status": "DIKERJAKAN",
            "status_rencana": "TERJADWAL",
            "blok": [
                {"mulai": "2026-12-11T08:00:00", "selesai": "2026-12-11T10:00:00"}
            ],
        },
    ]
    klien = KlienTiruan(respons=data_api)
    hasil = muat_tugas(klien, hitung_estimasi=lambda j, b: 120 if j == "Makalah" else 45)
    assert len(hasil) == 2
    assert hasil[0]["nama"] == "Kuis Struktur Data"
    assert hasil[0]["status"] == "Belum Dimulai"
    assert hasil[0]["estimasi_menit"] == 45
    assert hasil[1]["nama"] == "Makalah Keamanan"
    assert hasil[1]["status"] == "Sedang Dikerjakan"
    assert hasil[1]["estimasi_menit"] == 120
    assert hasil[1]["blok"] == [(datetime(2026, 12, 11, 8, 0), datetime(2026, 12, 11, 10, 0))]


def test_muat_tugas_error_api_dilempar_apa_adanya():
    class ErrorKlienKhusus(RuntimeError):
        pass

    klien = KlienTiruan(error=ErrorKlienKhusus("koneksi gagal"))
    with pytest.raises(ErrorKlienKhusus, match="koneksi gagal"):
        muat_tugas(klien, hitung_estimasi=lambda j, b: 60)


def test_hitung_estimasi_ui_mengembalikan_int():
    menit = hitung_estimasi_ui("makalah", 0.0)
    assert isinstance(menit, int)
    assert menit > 0
