from datetime import datetime

import pytest

from apps.ui.helpers import buat_slot_default


def _dt(tgl, jam, menit=0):
    return datetime(2026, 12, tgl, jam, menit)


def test_pagi_hari_semua_slot_hari_ini_utuh():
    assert buat_slot_default(_dt(8, 8)) == [
        (_dt(8, 14), _dt(8, 17)),
        (_dt(9, 9), _dt(9, 12)),
        (_dt(9, 14), _dt(9, 17)),
        (_dt(10, 9), _dt(10, 12)),
        (_dt(10, 13), _dt(10, 16)),
    ]


def test_siang_slot_hari_ini_dipangkas_ke_jam_bulat_berikutnya():
    slot = buat_slot_default(_dt(8, 15, 20))
    assert slot[0] == (_dt(8, 16), _dt(8, 17))
    assert len(slot) == 5


def test_slot_hari_ini_dibuang_bila_sisa_kurang_dari_60_menit():
    slot = buat_slot_default(_dt(8, 16, 30))
    assert slot[0] == (_dt(9, 9), _dt(9, 12))
    assert len(slot) == 4


def test_malam_hari_ini_tidak_ada_slot_hari_ini():
    slot = buat_slot_default(_dt(8, 18))
    assert slot[0] == (_dt(9, 9), _dt(9, 12))
    assert len(slot) == 4


def test_tepat_jam_bulat_tidak_digeser():
    assert buat_slot_default(_dt(8, 14))[0] == (_dt(8, 14), _dt(8, 17))


def test_satu_detik_setelah_jam_bulat_digeser_ke_jam_berikutnya():
    sekarang = datetime(2026, 12, 8, 14, 0, 1)
    assert buat_slot_default(sekarang)[0] == (_dt(8, 15), _dt(8, 17))


@pytest.mark.parametrize(
    "sekarang",
    [_dt(8, 0), _dt(8, 8), _dt(8, 13, 59), _dt(8, 15, 20), _dt(8, 16, 30), _dt(8, 18), _dt(8, 23, 59)],
)
def test_tidak_ada_slot_di_masa_lalu_dan_semua_minimal_60_menit(sekarang):
    for mulai, selesai in buat_slot_default(sekarang):
        assert mulai >= sekarang
        assert (selesai - mulai).total_seconds() >= 3600
