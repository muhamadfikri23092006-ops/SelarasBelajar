from __future__ import annotations

import streamlit as st

from apps.ui.api_client import (
    DilarangAkses,
    SelarasAPIError,
    SelarasClient,
    TidakDitemukan,
    TidakTerautentikasi,
)
from apps.ui.sumber_data import muat_tugas
from apps.ui.helpers import (
    ambil_base_url,
    bersihkan_user_id,
    pesan_error_ramah,
    petakan_skor_vark,
    preferensi_dominan,
    skor_server_ke_ui,
)


def _masuk_ke_sesi(
    client: SelarasClient,
    user_id: str,
    nama: str,
    skor_ui: dict[str, int],
    profil_server: dict | None = None,
) -> None:
    st.session_state.auth = {
        "client": client,
        "user_id": user_id,
        "nama": nama,
    }
    try:
        st.query_params["uid"] = str(user_id)
        st.query_params["tok"] = str(client.token())
    except Exception:
        pass
    st.session_state.user["name"] = nama
    st.session_state.user["vark_scores"] = skor_ui
    st.session_state.user["dominant_preference"] = preferensi_dominan(skor_ui)
    st.session_state.user["has_tested"] = True
    if isinstance(profil_server, dict):
        if profil_server.get("program_studi"):
            st.session_state.user["study_program"] = str(profil_server["program_studi"])
        if profil_server.get("semester") is not None:
            st.session_state.user["semester"] = int(profil_server["semester"])
        if profil_server.get("tanggal_mulai_semester"):
            st.session_state.user["semester_start"] = str(profil_server["tanggal_mulai_semester"])
        if profil_server.get("durasi_blok_maks") is not None:
            st.session_state.user["max_block_minutes"] = int(profil_server["durasi_blok_maks"])
    try:
        tugas_server = muat_tugas(client)
    except SelarasAPIError as exc:
        st.error(pesan_error_ramah(exc))
        tugas_server = []
    st.session_state.tasks = tugas_server
    st.session_state._tugas_sudah_dimuat = True
    tugas_aktif = [t for t in tugas_server if t["status"] != "Selesai"]
    st.session_state.selected_task_id = (
        tugas_aktif[0]["id"] if tugas_aktif else (tugas_server[0]["id"] if tugas_server else None)
    )


def _proses_masuk(input_uid: str, input_token: str) -> None:
    try:
        user_id_bersih = bersihkan_user_id(input_uid)
    except ValueError as err:
        st.error(str(err))
        return

    token_bersih = input_token.strip()
    if not token_bersih:
        st.error("Token tidak boleh kosong.")
        return

    client = SelarasClient(base_url=ambil_base_url(), token=token_bersih)
    try:
        profil = client.ambil_profil(user_id_bersih)
        skor_ui = skor_server_ke_ui(profil["skor"])
        nama_server = str(profil.get("nama") or user_id_bersih)
    except (TidakTerautentikasi, DilarangAkses, TidakDitemukan):
        st.error("User ID atau token salah.")
        return
    except SelarasAPIError as exc:
        st.error(pesan_error_ramah(exc))
        return
    except (KeyError, ValueError) as exc:
        st.error(f"Format data profil dari server tidak sesuai: {exc}")
        return

    _masuk_ke_sesi(
        client=client,
        user_id=user_id_bersih,
        nama=nama_server,
        skor_ui=skor_ui,
        profil_server=profil,
    )
    st.session_state.current_page = "Dashboard"
    st.rerun()


def _proses_daftar(daftar_uid: str, daftar_nama: str, user_state: dict) -> None:
    try:
        user_id_bersih = bersihkan_user_id(daftar_uid)
    except ValueError as err:
        st.error(str(err))
        return

    nama_bersih = daftar_nama.strip()
    if not nama_bersih:
        st.error("Nama lengkap tidak boleh kosong.")
        return

    try:
        skor_ui_saat_ini = dict(user_state["vark_scores"])
        skor_server = petakan_skor_vark(skor_ui_saat_ini)
    except (KeyError, ValueError) as err:
        st.error(f"Skor VARK belum valid: {err}")
        return

    client = SelarasClient(base_url=ambil_base_url())
    try:
        hasil = client.daftar_profil(
            user_id=user_id_bersih,
            nama=nama_bersih,
            skor=skor_server,
        )
    except TidakTerautentikasi:
        st.error(
            "ID ini sudah terdaftar. Kalau milikmu, pakai tab Masuk dengan tokenmu."
        )
        return
    except SelarasAPIError as exc:
        st.error(pesan_error_ramah(exc))
        return

    token_baru = hasil.get("token")
    if not token_baru:
        st.error("Server tidak mengembalikan token pendaftaran.")
        return

    st.session_state.token_tampil = {
        "user_id": user_id_bersih,
        "nama": str(hasil.get("nama") or nama_bersih),
        "token": str(token_baru),
        "skor_ui": skor_ui_saat_ini,
    }
    st.session_state.token_disimpan = False
    st.rerun()


def render_masuk() -> None:
    st.markdown("## Masuk & Pendaftaran Akun")
    st.caption(
        "Masuk atau buat akun baru untuk menyimpan profil preferensi belajar, daftar tugas, dan jadwal belajarmu."
    )

    # Jika pendaftaran baru saja berhasil, tahan di layar konfirmasi token sampai dicentang
    if st.session_state.get("token_tampil"):
        info_pending = st.session_state.token_tampil
        st.warning(
            "**Simpan token ini. Tidak bisa dilihat lagi.** "
            "Token dipakai untuk masuk kembali pada sesi berikutnya."
        )
        st.code(info_pending["token"], language=None)

        isi_berkas_token = (
            f"SelarasBelajar - Token Akses\n"
            f"User ID : {info_pending['user_id']}\n"
            f"Token   : {info_pending['token']}\n"
        )
        st.download_button(
            label="Unduh token (.txt)",
            data=isi_berkas_token,
            file_name=f"token_{info_pending['user_id']}.txt",
            mime="text/plain",
            use_container_width=True,
        )

        sudah_simpan = st.checkbox(
            "Saya sudah menyimpan token",
            value=bool(st.session_state.get("token_disimpan", False)),
            key="chk_token_disimpan",
        )
        st.session_state.token_disimpan = sudah_simpan

        if st.button(
            "Lanjut ke Aplikasi",
            type="primary",
            disabled=not sudah_simpan,
            use_container_width=True,
        ):
            client = SelarasClient(
                base_url=ambil_base_url(),
                token=info_pending["token"],
            )
            _masuk_ke_sesi(
                client=client,
                user_id=info_pending["user_id"],
                nama=info_pending["nama"],
                skor_ui=info_pending["skor_ui"],
            )
            st.session_state.token_tampil = None
            st.session_state.token_disimpan = False
            st.session_state.current_page = "Dashboard"
            st.rerun()
        return

    tab_masuk, tab_daftar = st.tabs(["Masuk dengan Token", "Daftar Akun Baru"])

    with tab_masuk:
        with st.form("form_masuk_token"):
            input_uid = st.text_input(
                "User ID",
                placeholder="contoh: pelajar_01",
                help="3-32 karakter (huruf, angka, '-', '_', '.').",
            )
            input_token = st.text_input(
                "Token Akses",
                type="password",
                placeholder="Tempel token yang Anda simpan saat pendaftaran",
            )
            submit_masuk = st.form_submit_button(
                "Masuk",
                type="primary",
                use_container_width=True,
            )

        if submit_masuk:
            _proses_masuk(input_uid, input_token)

    with tab_daftar:
        user_state = st.session_state.user
        sudah_tes_vark = bool(user_state.get("has_tested"))

        if not sudah_tes_vark:
            st.info(
                "Anda belum menyelesaikan **Tes Preferensi VARK**. "
                "Selesaikan tes terlebih dahulu agar skor preferensi belajar ikut tersimpan saat mendaftar."
            )
            if st.button("Buka Tes Preferensi", use_container_width=True):
                st.session_state.current_page = "Tes Preferensi"
                st.rerun()

        with st.form("form_daftar_akun"):
            daftar_uid = st.text_input(
                "User ID Baru",
                placeholder="contoh: pelajar_ubj26",
                help="3-32 karakter: huruf, angka, '-', '_', atau '.'.",
                disabled=not sudah_tes_vark,
            )
            daftar_nama = st.text_input(
                "Nama Lengkap",
                placeholder="Nama tampilan di aplikasi",
                disabled=not sudah_tes_vark,
            )
            submit_daftar = st.form_submit_button(
                "Daftar & Buat Token",
                type="primary",
                disabled=not sudah_tes_vark,
                use_container_width=True,
            )

        if submit_daftar:
            _proses_daftar(daftar_uid, daftar_nama, user_state)