import pytest
from apps.ui import sumber_data
from services.tools.effort import estimate_effort


def test_hitung_estimasi_ui_selaras_dengan_estimate_effort():
    assert sumber_data.hitung_estimasi_ui("kuis", 0.2) == estimate_effort("kuis", 0.2)


def test_hitung_estimasi_ui_tidak_menyembunyikan_kontrak_dict(monkeypatch):
    monkeypatch.setattr(sumber_data, "estimate_effort", lambda jenis, bobot: {"estimasi_menit": 99})
    with pytest.raises(TypeError):
        sumber_data.hitung_estimasi_ui("kuis", 0.2)
