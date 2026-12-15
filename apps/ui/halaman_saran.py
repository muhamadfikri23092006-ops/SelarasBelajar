from __future__ import annotations

from datetime import datetime

import streamlit as st

from apps.ui.api_client import SelarasAPIError
from apps.ui.helpers import (
    format_jejak,
    label_sumber_penjelasan,
    pesan_error_ramah,
    rencana_masih_berlaku,
    slot_ke_dict,
    teks_sumber_kartu,
)

MAKS_BLOK_SARAN_MENIT = 60


def _ambil_maks_blok_menit() -> int:
    nilai_slider = st.session_state.get("maks_blok_aktif")
    if nilai_slider is None:
        nilai_slider = st.session_state.get("maks_blok_menit")
    if isinstance(nilai_slider, (int, float)) and int(nilai_slider) > 0:
        return int(nilai_slider)
    snap = st.session_state.get("current_plan_snapshot")
    if isinstance(snap, dict) and isinstance(snap.get("maks_blok_menit"), (int, float)):
        if int(snap["maks_blok_menit"]) > 0:
            return int(snap["maks_blok_menit"])
    return MAKS_BLOK_SARAN_MENIT


def _ambil_client():
    auth_state = st.session_state.get("auth")
    return auth_state.get("client") if isinstance(auth_state, dict) else None

def _tugas_sudah_dirancang_auto_planner(tugas: dict) -> bool:
    if not isinstance(tugas, dict):
        return False
    status_rencana = str(tugas.get("status_rencana") or "").strip().upper()
    blok = (
        tugas.get("blok")
        or tugas.get("blok_jadwal")
        or tugas.get("blocks")
        or tugas.get("jadwal")
        or []
    )
    return status_rencana == "TERJADWAL" or bool(blok)


def _format_waktu_blok(blok: dict) -> str:
    mulai = datetime.fromisoformat(blok["mulai"])
    selesai = datetime.fromisoformat(blok["selesai"])
    return f"{mulai:%d/%m/%Y} · {mulai:%H:%M} - {selesai:%H:%M}"


def _tampilkan_rencana(rencana: dict) -> None:
    st.markdown("#### Ringkasan rencana")
    kol_status, kol_estimasi, kol_tersedia = st.columns(3)
    kol_status.metric("Status", rencana["status"])
    kol_estimasi.metric("Estimasi", f"{rencana['estimasi_menit']} menit")
    kol_tersedia.metric("Waktu tersedia", f"{rencana['menit_tersedia']} menit")

    if rencana["status"] == "WAKTU_TIDAK_CUKUP":
        kurang = abs(rencana["kecukupan"]["selisih"])
        st.warning(f"Waktu luang sebelum tenggat kurang {kurang} menit dari kebutuhan tugas.")
    elif rencana["status"] == "GAGAL_VERIFIKASI":
        pelanggaran = ", ".join(rencana["verifikasi"]["pelanggaran"])
        st.error(f"Rencana melanggar aturan: {pelanggaran}")

    with st.expander(f"Lihat blok waktu ({len(rencana['blok'])} sesi)"):
        if not rencana["blok"]:
            st.write("Tidak ada sesi yang dapat dijadwalkan pada slot yang ada.")
        for nomor, blok in enumerate(rencana["blok"], start=1):
            st.markdown(f"- Sesi {nomor}: {_format_waktu_blok(blok)}")


def _tampilkan_kartu(daftar_kartu: list[dict]) -> None:
    st.markdown("#### Strategi belajar yang disarankan")
    if not daftar_kartu:
        st.info("Tidak ada kartu strategi yang cocok.")
        return
    for nomor_kartu, kartu in enumerate(daftar_kartu, start=1):
        with st.container(border=True):
            st.markdown(f"{nomor_kartu}. **{kartu['judul']}** · `{kartu['modalitas']}`")
            st.write(kartu["deskripsi"])
            with st.expander("Lihat langkah & contoh", expanded=False):
                st.markdown(
                    "\n".join(f"{nomor}. {langkah}" for nomor, langkah in enumerate(kartu["langkah"], start=1))
                )
                st.caption(kartu["cocok_untuk"])
                st.markdown(f"*Contoh:* {kartu['contoh']}")
                st.caption(teks_sumber_kartu(kartu["sumber"]))


def _tampilkan_penjelasan(saran: dict) -> None:
    """Bagian penjelasan disembunyikan sesuai kebutuhan UI."""
    pass


def _tampilkan_jejak(jejak: list[dict]) -> None:
    """Jejak proses disembunyikan di UI pengguna."""
    pass


def render_saran() -> None:
    st.markdown("<div class='editorial-header-title'>Saran Strategi Belajar</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Rencana waktu dihitung oleh kode, strategi dipilih dari "
        "katalog, penjelasan disusun otomatis.</div>",
        unsafe_allow_html=True,
    )

    client = _ambil_client()
    if client is None:
        st.error("Silakan masuk terlebih dahulu untuk meminta saran.")
        return

    tugas_aktif = [t for t in st.session_state.tasks if t["status"] != "Selesai"]
    if not tugas_aktif:
        st.info("Belum ada tugas aktif. Tambahkan atau buka kembali tugas di halaman Tugas.")
        return

    peta_tugas = {t["id"]: t for t in tugas_aktif}
    daftar_id = list(peta_tugas)
    terpilih = st.session_state.get("selected_task_id")
    tugas_id = st.selectbox(
        "Pilih tugas",
        options=daftar_id,
        index=daftar_id.index(terpilih) if terpilih in peta_tugas else 0,
        format_func=lambda i: f"{peta_tugas[i]['nama']} · {peta_tugas[i]['jenis'].replace('_', ' ')}",
    )
    st.session_state.selected_task_id = tugas_id

    tugas_terpilih = peta_tugas[tugas_id]
    sudah_terjadwal = _tugas_sudah_dirancang_auto_planner(tugas_terpilih)
    if not sudah_terjadwal:
        st.warning(
            "Waktu belajar tugas ini belum dirancang di Auto-Planner. "
            "Rancang dan konfirmasi jadwalnya dulu di halaman Rancang Jadwal sebelum meminta saran."
        )

    if st.button("Minta saran", type="primary", disabled=not sudah_terjadwal):
        try:
            slot_dict = slot_ke_dict(st.session_state.free_slots)
            _val = _ambil_maks_blok_menit()
            print(f"[KLIK SARAN] tugas={tugas_id} maks={_val} aktif={st.session_state.get('maks_blok_aktif')} slider={st.session_state.get('slider_maks_blok_jadwal')}")
            hasil = client.minta_saran(tugas_id, slot_dict, _val, k=5)
        except ValueError as err:
            st.session_state.saran_terakhir = None
            st.session_state.saran_snapshot = None
            st.error(str(err))
        except SelarasAPIError as exc:
            st.session_state.saran_terakhir = None
            st.session_state.saran_snapshot = None
            st.error(pesan_error_ramah(exc))
        else:
            st.session_state.saran_terakhir = hasil
            st.session_state.saran_snapshot = {
                "tugas_id": tugas_id,
                "slot": slot_dict,
                "maks_blok_menit": _ambil_maks_blok_menit(),
            }

    try:
        slot_sekarang = slot_ke_dict(st.session_state.free_slots)
    except ValueError:
        slot_sekarang = None
    if not rencana_masih_berlaku(
        st.session_state.get("saran_snapshot"), tugas_id, slot_sekarang, _ambil_maks_blok_menit()
    ):
        st.session_state.saran_terakhir = None
        st.session_state.saran_snapshot = None

    saran = st.session_state.get("saran_terakhir")
    if not saran:
        st.caption("Pilih tugas lalu tekan \"Minta saran\". Slot waktu luang diambil dari halaman Rancang Jadwal.")
        return

    _tampilkan_rencana(saran["rencana"])
    _tampilkan_kartu(saran["kartu"])
    _tampilkan_penjelasan(saran)
    _tampilkan_jejak(saran["jejak"])
    st.caption("Untuk menyimpan jadwal, buka halaman Rancang Jadwal.")
