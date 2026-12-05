from __future__ import annotations

import re

_POLA_JAM_TITIK_DUA = re.compile(r"\b\d{1,2}:\d{2}\b")
_POLA_JAM_KATA = re.compile(r"\b(?:jam|pukul)\s*\d{1,2}\b", re.IGNORECASE)
_POLA_ANGKA = re.compile(r"\d+")


def periksa_penjelasan(teks: str, *, prompt: str) -> tuple[bool, str | None]:
    """Memvalidasi keluaran LLM secara murni sebelum ditampilkan ke pengguna.

    Mengembalikan pasangan (lolos, alasan).
    """
    if not isinstance(teks, str) or not teks.strip():
        return False, "kosong"

    if _POLA_JAM_TITIK_DUA.search(teks) or _POLA_JAM_KATA.search(teks):
        return False, "jam"

    angka_teks = set(_POLA_ANGKA.findall(teks))
    angka_prompt = set(_POLA_ANGKA.findall(prompt))
    if angka_teks - angka_prompt:
        return False, "angka_asing"

    return True, None