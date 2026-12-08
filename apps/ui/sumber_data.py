from __future__ import annotations

from collections.abc import Callable
from typing import Any

from apps.ui.helpers import tugas_api_ke_ui
from services.tools.effort import estimate_effort


def hitung_estimasi_ui(jenis: str, bobot: float) -> int:
    return int(estimate_effort(jenis, bobot))


def muat_tugas(
    client: Any,
    hitung_estimasi: Callable[[str, float], int] = hitung_estimasi_ui,
) -> list[dict]:
    """Mengambil daftar tugas dari client API dan mengadaptasinya ke format UI."""
    daftar_raw = client.daftar_tugas()
    return [tugas_api_ke_ui(item, hitung_estimasi=hitung_estimasi) for item in daftar_raw]
