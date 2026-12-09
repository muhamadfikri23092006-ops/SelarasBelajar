from __future__ import annotations

import os
from typing import Any, Protocol, runtime_checkable


class LLMError(Exception):
    """Galat yang dilempar ketika pemanggilan layanan LLM gagal."""


@runtime_checkable
class LLMClient(Protocol):
    """Antarmuka penyedia LLM dengan satu metode pembangkitan teks."""

    def generate(self, *, sistem: str, pengguna: str) -> str:
        ...


def _validasi_teks(nilai: Any, nama_field: str) -> str:
    """Memastikan masukan berupa string non-kosong (bukan hanya spasi)."""
    if not isinstance(nilai, str) or not nilai.strip():
        raise ValueError(
            f"Parameter '{nama_field}' harus berupa string yang tidak kosong."
        )
    return nilai


class MockLLM:
    """Implementasi LLM tiruan yang deterministik untuk pengujian tanpa internet."""

    def __init__(
        self,
        balasan: str = "Penjelasan strategi belajar dari MockLLM.",
        gagal: bool = False,
    ) -> None:
        if not isinstance(balasan, str):
            raise ValueError("Parameter 'balasan' harus berupa string.")
        self.balasan = balasan
        self.gagal = gagal
        self.panggilan: list[dict[str, str]] = []

    def generate(self, *, sistem: str, pengguna: str) -> str:
        _validasi_teks(sistem, "sistem")
        _validasi_teks(pengguna, "pengguna")

        self.panggilan.append({"sistem": sistem, "pengguna": pengguna})

        if self.gagal:
            raise LLMError("Simulasi kegagalan pemanggilan LLM pada MockLLM.")

        return self.balasan


class TanpaLLM:
    """Klien LLM nonaktif: selalu gagal agar orkestrator memakai penjelasan templat."""

    def generate(self, *, sistem: str, pengguna: str) -> str:
        raise LLMError(
            "LLM dinonaktifkan (SELARAS_LLM=templat); memakai penjelasan templat."
        )


def buat_llm() -> LLMClient:
    """Pabrik penyedia LLM berdasarkan variabel lingkungan SELARAS_LLM."""
    nilai_env = os.getenv("SELARAS_LLM", "mock")
    nama_penyedia = nilai_env.strip().lower()

    if nama_penyedia == "mock":
        return MockLLM()

    if nama_penyedia == "templat":
        return TanpaLLM()

    raise ValueError(f"Penyedia LLM tidak dikenal: {nilai_env!r}")