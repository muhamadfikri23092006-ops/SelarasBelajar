from __future__ import annotations

from datetime import datetime
import json
from typing import Any
from urllib.parse import quote

import httpx


class SelarasAPIError(Exception):
    """Pengecualian induk untuk seluruh kegagalan komunikasi dengan API SelarasBelajar."""

    def __init__(self, pesan: str, status_code: int | None = None) -> None:
        self.pesan: str = str(pesan)
        self.status_code: int | None = status_code
        super().__init__(self.pesan)


class APITidakTersedia(SelarasAPIError):
    """Server API tidak dapat dijangkau atau waktu tunggu habis."""


class TidakTerautentikasi(SelarasAPIError):
    """Token tidak tersedia, tidak valid, atau kedaluwarsa (401)."""


class DilarangAkses(SelarasAPIError):
    """Pengguna tidak memiliki izin mengakses resource ini (403)."""


class TidakDitemukan(SelarasAPIError):
    """Resource yang diminta tidak ditemukan di server (404)."""


class Konflik(SelarasAPIError):
    """Terjadi konflik data di server (409)."""


class DataTidakValid(SelarasAPIError):
    """Payload permintaan gagal validasi di server (422)."""


_PETA_STATUS_ERROR: dict[int, type[SelarasAPIError]] = {
    401: TidakTerautentikasi,
    403: DilarangAkses,
    404: TidakDitemukan,
    409: Konflik,
    422: DataTidakValid,
}


def _path_tugas(tugas_id: Any, akhiran: str = "") -> str:
    if not (isinstance(tugas_id, int) and not isinstance(tugas_id, bool)):
        raise ValueError(f"tugas_id harus berupa integer, bukan {type(tugas_id).__name__}.")
    return f"/api/v1/tasks/{tugas_id}{akhiran}"


def _slot_ke_json(slot_kosong: list[dict[str, Any]]) -> list[dict[str, Any]]:
    hasil: list[dict[str, Any]] = []
    for slot in slot_kosong:
        item_baru = {
            kunci: (nilai.isoformat() if isinstance(nilai, datetime) else nilai)
            for kunci, nilai in slot.items()
        }
        hasil.append(item_baru)
    return hasil


class SelarasClient:
    """Klien HTTP sinkron untuk menghubungkan UI Streamlit dengan backend FastAPI."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        token: str | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._base_url: str = base_url.rstrip("/")
        self._token: str | None = token
        self._transport: httpx.BaseTransport | None = transport
        self._timeout: float = timeout

    @property
    def token(self) -> str | None:
        return self._token

    def __repr__(self) -> str:
        status_token = "terpasang" if self._token else "kosong"
        return f"SelarasClient(base_url={self._base_url!r}, token=<{status_token}>)"

    def _ekstrak_pesan_error(self, response: httpx.Response) -> str:
        try:
            data = response.json()
        except (ValueError, json.JSONDecodeError):
            return f"Server mengembalikan respons non-JSON (HTTP {response.status_code})."

        if isinstance(data, dict) and "detail" in data:
            detail = data["detail"]
            if isinstance(detail, str):
                return detail
            if isinstance(detail, list):
                potongan = []
                for item in detail:
                    if isinstance(item, dict) and "msg" in item:
                        potongan.append(str(item["msg"]))
                    else:
                        potongan.append(str(item))
                return "; ".join(potongan) if potongan else "Data tidak valid."
            return str(detail)

        return f"Permintaan gagal dengan status HTTP {response.status_code}."

    def _kirim(
        self,
        method: str,
        path: str,
        *,
        perlu_token: bool = True,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any] | list[Any]:
        if perlu_token and not self._token:
            raise TidakTerautentikasi(
                "Token autentikasi belum tersedia. Silakan daftar atau masuk terlebih dahulu.",
                status_code=401,
            )

        headers: dict[str, str] = {}
        if perlu_token and self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        url = f"{self._base_url}/{path.lstrip('/')}"

        try:
            with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
                response = client.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=json_body,
                )
        except httpx.RequestError as exc:
            raise APITidakTersedia(
                f"Layanan SelarasBelajar tidak dapat dihubungi: {exc}"
            ) from exc

        if response.status_code >= 400:
            pesan = self._ekstrak_pesan_error(response)
            kelas_error = _PETA_STATUS_ERROR.get(response.status_code, SelarasAPIError)
            raise kelas_error(pesan, status_code=response.status_code)

        if response.status_code == 204 or not response.content:
            return {}

        try:
            payload = response.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise SelarasAPIError(
                "Respons server tidak berformat JSON yang valid.",
                status_code=response.status_code,
            ) from exc

        if not isinstance(payload, (dict, list)):
            raise SelarasAPIError(
                "Format JSON dari server tidak sesuai.",
                status_code=response.status_code,
            )

        return payload

    def daftar_profil(
        self,
        user_id: str,
        nama: str,
        skor: dict[str, int],
    ) -> dict[str, Any]:
        user_id_aman = quote(user_id, safe="")
        hasil = self._kirim(
            "PUT",
            f"/api/v1/profile/{user_id_aman}",
            perlu_token=False,
            json_body={"nama": nama, "skor": skor},
        )
        if not isinstance(hasil, dict):
            raise SelarasAPIError("Respons profil harus berupa objek JSON.")
        if "token" in hasil and hasil["token"]:
            self._token = str(hasil["token"])
        return hasil

    def ubah_profil(
        self,
        user_id: str,
        nama: str,
        skor: dict[str, int],
        *,
        program_studi: str = "Informatika",
        semester: int = 5,
        tanggal_mulai_semester: str = "",
        durasi_blok_maks: int = 60,
    ) -> dict[str, Any]:
        user_id_aman = quote(user_id, safe="")
        hasil = self._kirim(
            "PUT",
            f"/api/v1/profile/{user_id_aman}",
            perlu_token=True,
            json_body={
                "nama": nama,
                "skor": skor,
                "program_studi": program_studi,
                "semester": int(semester),
                "tanggal_mulai_semester": tanggal_mulai_semester,
                "durasi_blok_maks": int(durasi_blok_maks),
            },
        )
        if not isinstance(hasil, dict):
            raise SelarasAPIError("Respons profil harus berupa objek JSON.")
        return hasil

    def ambil_profil(self, user_id: str) -> dict[str, Any]:
        user_id_aman = quote(user_id, safe="")
        hasil = self._kirim(
            "GET",
            f"/api/v1/profile/{user_id_aman}",
            perlu_token=True,
        )
        if not isinstance(hasil, dict):
            raise SelarasAPIError("Respons profil harus berupa objek JSON.")
        return hasil

    def buat_tugas(
        self,
        *,
        judul: str,
        jenis: str,
        bobot: int,
        tenggat: datetime | str,
        matkul: str = "",
    ) -> dict[str, Any]:
        tenggat_iso = tenggat.isoformat() if isinstance(tenggat, datetime) else tenggat
        return self._kirim(  # type: ignore[return-value]
            "POST",
            "/api/v1/tasks",
            perlu_token=True,
            json_body={
                "judul": judul,
                "matkul": matkul,
                "jenis": jenis,
                "bobot": bobot,
                "tenggat": tenggat_iso,
            },
        )

    def daftar_tugas(self) -> list[dict[str, Any]]:
        return self._kirim(  # type: ignore[return-value]
            "GET",
            "/api/v1/tasks",
            perlu_token=True,
        )

    def ambil_tugas(self, tugas_id: int) -> dict[str, Any]:
        return self._kirim(  # type: ignore[return-value]
            "GET",
            _path_tugas(tugas_id),
            perlu_token=True,
        )

    def ubah_status(self, tugas_id: int, status: str) -> dict[str, Any]:
        return self._kirim(  # type: ignore[return-value]
            "PATCH",
            _path_tugas(tugas_id),
            perlu_token=True,
            json_body={"status": status},
        )

    def hapus_tugas(self, tugas_id: int) -> None:
        self._kirim(
            "DELETE",
            _path_tugas(tugas_id),
            perlu_token=True,
        )

    def preview_jadwal(
        self,
        tugas_id: int,
        slot_kosong: list[dict[str, Any]],
        maks_blok_menit: int = 60,
    ) -> dict[str, Any]:
        return self._kirim(  # type: ignore[return-value]
            "POST",
            _path_tugas(tugas_id, "/plan/preview"),
            perlu_token=True,
            json_body={
                "slot_kosong": _slot_ke_json(slot_kosong),
                "maks_blok_menit": maks_blok_menit,
            },
        )

    def konfirmasi_jadwal(
        self,
        tugas_id: int,
        slot_kosong: list[dict[str, Any]],
        maks_blok_menit: int = 60,
    ) -> dict[str, Any]:
        return self._kirim(  # type: ignore[return-value]
            "POST",
            _path_tugas(tugas_id, "/plan/confirm"),
            perlu_token=True,
            json_body={
                "slot_kosong": _slot_ke_json(slot_kosong),
                "maks_blok_menit": maks_blok_menit,
            },
        )

    def minta_saran(
        self,
        tugas_id: int,
        slot_kosong: list[dict[str, Any]],
        maks_blok_menit: int = 60,
        k: int = 2,
    ) -> dict[str, Any]:
        return self._kirim(  # type: ignore[return-value]
            "POST",
            _path_tugas(tugas_id, "/advice"),
            perlu_token=True,
            json_body={
                "slot_kosong": _slot_ke_json(slot_kosong),
                "maks_blok_menit": maks_blok_menit,
                "k": k,
            },
        )