from services.agent.strategy_ranker import rank_strategies_ml
from apps.ui.api_client import SelarasAPIError
from apps.ui.helpers import pesan_error_ramah, status_ui_ke_server
from apps.ui.sumber_data import muat_tugas
from datetime import datetime, timedelta, time
from apps.ui.helpers import aman_html
import streamlit as st
from apps.ui.helpers import buat_slot_default

from services.tools.effort import estimate_effort, MENIT_DASAR
from apps.ui.api_client import SelarasAPIError
from apps.ui.helpers import (
    pesan_error_ramah,
    slot_ke_dict,
    rencana_api_ke_ui,
    rencana_masih_berlaku,
    bisa_dikonfirmasi,
)
from apps.ui.sumber_data import muat_tugas

from apps.ui.data import (
    simpan_slot_tersimpan,
    load_strategy_cards,
    format_duration,
    get_time_greeting,
    format_date_id,
    format_datetime_short,
    VARK_QUESTIONS,
    calculate_vark_scores,
)


def inject_custom_css():
    """
    Menyuntikkan design system editorial academic:
    - Palet: Warm ivory, soft beige, deep navy, charcoal, dan muted teal aksen.
    - Typography yang tajam, konsisten, dan berkarakter akademik.
    - Whitespace lega, kartu rounded dengan border tipis dan bayangan halus.
    - Menghilangkan bullet radio bawaan Streamlit.
    """
    st.markdown(
        """
        <style>
        /* ==========================================
           1. RESET & WARNA DASAR (EDITORIAL PALETTE)
           ========================================== */
        :root {
            --bg-canvas: #FAF9F5;
            --bg-surface: #FFFFFF;
            --bg-sidebar: #F2EFE9;
            --bg-subtle: #F6F4EE;
            --border-soft: #E6E3DB;
            --border-medium: #D6D2C4;
            --text-primary: #181D20;
            --text-secondary: #58626E;
            --text-muted: #8B95A0;
            --accent-teal: #18524B;
            --accent-teal-hover: #123F39;
            --accent-teal-subtle: #EDF5F4;
            --accent-navy: #1B2D45;
        }

        html, body, [class*="css"] {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            color: #181D20;
            background-color: #FAF9F5;
        }

        [data-testid="stAppViewContainer"] {
            background-color: #FAF9F5 !important;
        }

        /* Layout Container Tengah */
        .main .block-container {
            max-width: 1140px;
            padding-top: 2rem;
            padding-bottom: 4rem;
            padding-left: 2.5rem;
            padding-right: 2.5rem;
        }

        /* ==========================================
           2. SIDEBAR BESPOKE & NAVIGASI
           ========================================== */
        [data-testid="stSidebar"] {
            background-color: #F2EFE9 !important;
            border-right: 1px solid #E6E3DB !important;
        }

        /* Tombol Navigasi di Sidebar (Kustom Full-Width) */
        [data-testid="stSidebar"] .stButton > button {
            display: flex !important;
            justify-content: flex-start !important;
            text-align: left !important;
            padding: 0.55rem 0.85rem !important;
            border-radius: 8px !important;
            font-size: 0.875rem !important;
            gap: 10px !important;
            margin-bottom: 3px !important;
            width: 100% !important;
            border: 1px solid transparent !important;
            background-color: transparent !important;
            color: #4A5568 !important;
            transition: all 0.15s ease-in-out !important;
        }

        [data-testid="stSidebar"] .stButton > button p {
            font-size: 0.875rem !important;
            margin: 0 !important;
            text-align: left !important;
        }

        [data-testid="stSidebar"] .stButton > button:hover {
            background-color: #E8E4DA !important;
            color: #181D20 !important;
            border: 1px solid #DDD8CD !important;
        }

        /* State Navigasi Aktif */
        [data-testid="stSidebar"] .stButton > button[kind="primary"] {
            background-color: #FFFFFF !important;
            color: #18524B !important;
            border: 1px solid #D6D2C4 !important;
            border-left: 4px solid #18524B !important;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04) !important;
            font-weight: 600 !important;
        }

        [data-testid="stSidebar"] .stButton > button[kind="primary"] p {
            color: #18524B !important;
            font-weight: 600 !important;
        }

        /* Section Header di Sidebar */
        .sidebar-section-title {
            font-size: 0.685rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #8C95A0;
            margin: 0.9rem 0 0.35rem 0.4rem;
        }

        /* ==========================================
           3. KARTU & VISUAL CONTAINER
           ========================================== */
        .editorial-card {
            background-color: #FFFFFF;
            border: 1px solid #E6E3DB;
            border-radius: 12px;
            padding: 1.35rem 1.6rem;
            margin-bottom: 1.15rem;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.02), 0 4px 14px rgba(0, 0, 0, 0.015);
            transition: border-color 0.15s ease;
        }

        .editorial-card-highlight {
            border-left: 4px solid #18524B;
        }

        .editorial-card-warning {
            border-left: 4px solid #D9822B;
        }

        .editorial-card:hover {
            border-color: #D6D2C4;
        }

        /* Header Subtitle Akademik */
        .editorial-header-title {
            font-size: 1.85rem;
            font-weight: 700;
            color: #181D20;
            letter-spacing: -0.02em;
            margin-bottom: 0.25rem;
        }

        .editorial-header-sub {
            font-size: 0.95rem;
            color: #58626E;
            margin-bottom: 1.65rem;
            line-height: 1.5;
        }

        /* ==========================================
           4. BADGE STATUS & PILLS
           ========================================== */
        .academic-pill {
            display: inline-block;
            padding: 0.22rem 0.6rem;
            font-size: 0.725rem;
            font-weight: 600;
            border-radius: 5px;
            letter-spacing: 0.03em;
            text-transform: uppercase;
        }

        .pill-selesai {
            background-color: #EDF7EE;
            color: #1B6122;
            border: 1px solid #C5E5C7;
        }

        .pill-progress {
            background-color: #FFF9E6;
            color: #9C6300;
            border: 1px solid #FFE494;
        }

        .pill-pending {
            background-color: #F3F2EE;
            color: #58626E;
            border: 1px solid #DDD9D0;
        }

        .pill-late {
            background-color: #FDF1F0;
            color: #A83228;
            border: 1px solid #F8C6C1;
        }

        .pill-tag {
            background-color: #EDF5F4;
            color: #18524B;
            border: 1px solid #D0E5E3;
            font-size: 0.725rem;
            font-weight: 600;
            border-radius: 4px;
            padding: 0.15rem 0.5rem;
        }

        /* Kotak Catatan / Disclaimer Akademik */
        .academic-notice {
            background-color: #F6F4EE;
            border-left: 3px solid #18524B;
            padding: 0.85rem 1.15rem;
            border-radius: 0 8px 8px 0;
            font-size: 0.875rem;
            color: #38424D;
            margin-bottom: 1.35rem;
            line-height: 1.55;
            border-top: 1px solid #EBE8E0;
            border-right: 1px solid #EBE8E0;
            border-bottom: 1px solid #EBE8E0;
        }

        /* ==========================================
           5. METRICS BESPOKE
           ========================================== */
        .metric-card {
            background-color: #FFFFFF;
            border: 1px solid #E6E3DB;
            border-radius: 10px;
            padding: 1.15rem 1.25rem;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.02);
            height: 100%;
        }

        .metric-label {
            font-size: 0.75rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #7A8490;
            margin-bottom: 0.35rem;
        }

        .metric-val {
            font-size: 1.65rem;
            font-weight: 700;
            color: #181D20;
            letter-spacing: -0.02em;
            line-height: 1.2;
            margin-bottom: 0.3rem;
            white-space: nowrap;
            overflow: visible;
        }

        .metric-delta {
            font-size: 0.8rem;
            color: #58626E;
            font-weight: 500;
        }

        /* ==========================================
           6. TIME-BLOCK TIMELINE ITEM
           ========================================== */
        .time-block-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.75rem 1rem;
            background: #FFFFFF;
            border: 1px solid #E8E5DD;
            border-left: 3.5px solid #18524B;
            border-radius: 0 8px 8px 0;
            margin-bottom: 0.55rem;
            transition: all 0.15s ease;
        }

        .time-block-row:hover {
            border-color: #D6D2C4;
            background: #FCFBF9;
        }

        /* Streamlit Button Tweaks (Canvas) */
        .stButton > button {
            border-radius: 8px !important;
            font-weight: 500 !important;
            font-size: 0.875rem !important;
            border: 1px solid #D6D2C4 !important;
            background-color: #FFFFFF !important;
            color: #2D3748 !important;
        }

        .stButton > button:hover {
            background-color: #F6F4EE !important;
            border-color: #BAB4A5 !important;
            color: #181D20 !important;
        }

        .stButton > button[kind="primary"] {
            background-color: #18524B !important;
            color: #FFFFFF !important;
            border: 1px solid #14443E !important;
            box-shadow: 0 1px 3px rgba(24, 82, 75, 0.2) !important;
            font-weight: 600 !important;
        }

        .stButton > button[kind="primary"]:hover {
            background-color: #123F39 !important;
            border-color: #0E322D !important;
        }

        /* Streamlit Tabs Custom Styling */
        .stTabs [data-baseweb="tab-list"] {
            gap: 10px !important;
            border-bottom: 1px solid #E6E3DB !important;
            background-color: transparent !important;
            padding-bottom: 2px !important;
        }

        .stTabs [data-baseweb="tab"] {
            border-radius: 6px 6px 0 0 !important;
            padding: 8px 16px !important;
            font-size: 0.88rem !important;
            font-weight: 500 !important;
            color: #718096 !important;
            background: transparent !important;
            border: none !important;
        }

        .stTabs [aria-selected="true"] {
            color: #18524B !important;
            font-weight: 600 !important;
            border-bottom: 2.5px solid #18524B !important;
        }

        /* Form Inputs */
        .stTextInput > div > div > input,
        .stSelectbox > div > div,
        .stTextArea > div > div > textarea {
            border-radius: 8px !important;
            border: 1px solid #D6D2C4 !important;
            background-color: #FFFFFF !important;
            color: #181D20 !important;
            font-size: 0.9rem !important;
        }

        .stTextInput > div > div > input:focus,
        .stSelectbox > div > div:focus,
        .stTextArea > div > div > textarea:focus {
            border-color: #18524B !important;
            box-shadow: 0 0 0 1px #18524B !important;
        }

        /* Perbaikan posisi atas & kerapatan menu sidebar (~12-15% lebih rapat) */
        [data-testid="stSidebarHeader"] {
            height: 2.1rem !important;
            min-height: 2.1rem !important;
            padding: 0.25rem 0.75rem !important;
        }

        [data-testid="stSidebarContent"],
        [data-testid="stSidebarUserContent"] {
            padding-top: 0.35rem !important;
            padding-bottom: 0.85rem !important;
        }

        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
            gap: 0.55rem !important;
        }

        [data-testid="stSidebar"] .stButton > button {
            padding-top: 0.42rem !important;
            padding-bottom: 0.42rem !important;
            min-height: 2.3rem !important;
        }

        /* Sembunyikan ikon rantai (anchor link) bawaan Streamlit pada judul kartu */
        [data-testid="stHeaderActionElements"] {
            display: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==========================================
# 1. LANDING PAGE
# ==========================================
def render_landing():
    st.markdown("<div class='editorial-header-title'>Pusat Belajar & Panduan Sistem</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Panduan penggunaan SelarasBelajar.Lab serta transparansi cara sistem menghitung waktu belajar optimal.</div>",
        unsafe_allow_html=True,
    )

    hero_html = (
        "<div class='editorial-card' style='padding: 1.85rem 2.1rem; border-top: 4px solid #18524B; margin-bottom: 1rem;'>"
        "<div style='font-size: 0.78rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; color: #18524B; margin-bottom: 0.45rem;'>"
        "SELARASBELAJAR.LAB &bull; PANDUAN AKADEMIK</div>"
        "<h2 style='margin-top: 0; color: #181D20; font-size: 1.55rem; font-weight: 700; letter-spacing: -0.02em;'>"
        "Atur tugasmu. Temukan ritmemu. Selesaikan satu per satu.</h2>"
        "<p style='color: #58626E; font-size: 0.95rem; line-height: 1.65; margin-bottom: 0;'>"
        "Platform ini membantu memetakan beban tugas kuliah, memperkirakan durasi pengerjaan secara objektif, "
        "dan membagi sesi belajar ke slot waktu luang sebelum tenggat pengumpulan.</p>"
        "</div>"
    )
    st.markdown(hero_html, unsafe_allow_html=True)

    cta_col1, cta_col2, _ = st.columns([1.35, 1.15, 1.9])
    with cta_col1:
        if st.button("Mulai Kenali Gaya Belajarmu", type="primary", use_container_width=True):
            st.session_state.current_page = "Tes Preferensi"
            st.rerun()
    with cta_col2:
        if st.button("Buka Dashboard", use_container_width=True):
            st.session_state.current_page = "Dashboard"
            st.rerun()

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    tab_howto, tab_rumus, tab_overload = st.tabs([
        "1. Panduan Langkah (How-To)",
        "2. Cara Hitung Waktu Optimal",
        "3. Solusi Jika Waktu Padat",
    ])

    with tab_howto:
        langkah_items = [
            ("01", "Kenali Gaya Belajar (Tes Preferensi)", "Isi kuesioner singkat VARK (Visual, Aural, Read/Write, Kinesthetic) agar sistem menyaring metode belajar yang paling cocok saat kamu menyusun ringkasan, laporan, atau proyek."),
            ("02", "Catat Tugas, Tenggat & Bobot", "Masukkan daftar tugas di menu Tugas Kuliah lengkap dengan jenis tugas, tenggat pengumpulan, dan bobot kesulitan. Sistem otomatis menghitung estimasi durasi yang dibutuhkan."),
            ("03", "Rancang & Verifikasi Jadwal", "Buka menu Rancang Jadwal, pilih tugas prioritas, lalu masukkan slot waktu luang harianmu. Sistem akan memecah durasi tugas ke blok fokus dan memverifikasi kecukupan waktunya."),
            ("04", "Kerjakan & Evaluasi Mingguan", "Pantau tugas mendesak dari Dashboard, tandai selesai setelah dikerjakan, dan gunakan Refleksi Mingguan untuk mengevaluasi ritme belajarmu."),
        ]
        for nomor, judul, deskripsi in langkah_items:
            step_html = (
                "<div class='editorial-card' style='padding: 1.15rem 1.4rem; margin-bottom: 0.65rem; display: flex; gap: 1rem; align-items: flex-start;'>"
                "<div style='min-width: 36px; height: 36px; border-radius: 8px; background: #E8F1EF; color: #18524B; font-weight: 700; font-size: 0.9rem; display: flex; align-items: center; justify-content: center;'>"
                f"{nomor}</div>"
                "<div>"
                f"<div style='font-weight: 700; font-size: 1rem; color: #181D20; margin-bottom: 0.25rem;'>{judul}</div>"
                f"<div style='font-size: 0.87rem; color: #58626E; line-height: 1.55;'>{deskripsi}</div>"
                "</div></div>"
            )
            st.markdown(step_html, unsafe_allow_html=True)

    with tab_rumus:
        rumus_html = (
            "<div class='editorial-card' style='padding: 1.35rem 1.6rem; margin-bottom: 0.75rem;'>"
            "<div style='font-size: 1.05rem; font-weight: 700; color: #181D20; margin-bottom: 0.6rem;'>Bagaimana Sistem Menentukan Waktu & Prioritas?</div>"
            "<p style='font-size: 0.88rem; color: #58626E; line-height: 1.6; margin-bottom: 0.85rem;'>"
            "Rekomendasi jadwal tidak dibuat acak, melainkan dihitung dari 3 variabel utama yang kamu masukkan:</p>"
            "<div style='background: #FAF9F6; border: 1px solid #ECE8DF; border-radius: 8px; padding: 0.85rem 1rem; margin-bottom: 0.6rem;'>"
            "<div style='font-weight: 700; font-size: 0.9rem; color: #181D20;'>A. Estimasi Durasi Pengerjaan</div>"
            "<div style='font-size: 0.84rem; color: #38424D; margin-top: 0.2rem; line-height: 1.5;'>"
            "Setiap jenis tugas (misalnya <em>Laporan Praktikum</em>, <em>Makalah</em>, atau <em>Rangkuman</em>) memiliki durasi dasar lalu dikalikan dengan <strong>Bobot Kesulitan</strong> (contoh: bobot 1.0 untuk standar, 1.2+ untuk tugas kompleks).</div>"
            "</div>"
            "<div style='background: #FAF9F6; border: 1px solid #ECE8DF; border-radius: 8px; padding: 0.85rem 1rem; margin-bottom: 0.6rem;'>"
            "<div style='font-weight: 700; font-size: 0.9rem; color: #181D20;'>B. Penentuan Urutan Prioritas</div>"
            "<div style='font-size: 0.84rem; color: #38424D; margin-top: 0.2rem; line-height: 1.5;'>"
            "Sistem mengurutkan tugas aktif berdasarkan <strong>kedekatan tenggat</strong>, lalu menandai tugas dengan durasi panjang atau status <em>Sedang Dikerjakan</em> agar tidak menumpuk di hari terakhir.</div>"
            "</div>"
            "<div style='background: #FAF9F6; border: 1px solid #ECE8DF; border-radius: 8px; padding: 0.85rem 1rem;'>"
            "<div style='font-weight: 700; font-size: 0.9rem; color: #181D20;'>C. Pemecahan Blok Fokus (Time-Blocking)</div>"
            "<div style='font-size: 0.84rem; color: #38424D; margin-top: 0.2rem; line-height: 1.5;'>"
            "Total kebutuhan menit dibagi ke slot waktu luang sebelum tenggat dengan batas sesi fokus yang realistis (60-90 menit per blok) serta disisipi jeda istirahat agar konsentrasi tetap terjaga.</div>"
            "</div>"
            "</div>"
            "<div class='editorial-card' style='padding: 1.25rem 1.6rem; border-left: 4px solid #18524B;'>"
            "<div style='font-size: 0.82rem; font-weight: 700; text-transform: uppercase; color: #18524B; margin-bottom: 0.35rem;'>Contoh Simulasi Hitungan</div>"
            "<div style='font-size: 0.87rem; color: #38424D; line-height: 1.6;'>"
            "Tugas <strong>Laporan Praktikum Mobile</strong> memiliki estimasi <strong>6 jam (360 menit)</strong> dan tenggat <strong>2 hari lagi</strong>. "
            "Jika kamu menyediakan waktu luang 3 jam per hari, sistem membaginya menjadi <strong>2 sesi x 90 menit per hari</strong> "
            "(total 4 blok fokus) sehingga seluruh tugas selesai sebelum batas pengumpulan tanpa sistem kebut semalam.</div>"
            "</div>"
        )
        st.markdown(rumus_html, unsafe_allow_html=True)

    with tab_overload:
        overload_html = (
            "<div class='editorial-card' style='padding: 1.35rem 1.6rem;'>"
            "<div style='font-size: 1.05rem; font-weight: 700; color: #181D20; margin-bottom: 0.5rem;'>Apa yang Harus Dilakukan Jika Total Jam Tugas Melebihi Waktu Luang?</div>"
            "<p style='font-size: 0.87rem; color: #58626E; line-height: 1.6; margin-bottom: 0.85rem;'>"
            "Saat verifikasi jadwal menunjukkan status waktu tidak mencukupi sebelum deadline, terapkan tiga langkah berikut:</p>"
            "<ul style='font-size: 0.86rem; color: #38424D; line-height: 1.65; padding-left: 1.25rem; margin-bottom: 0;'>"
            "<li style='margin-bottom: 0.45rem;'><strong>Kunci satu tugas prioritas utama:</strong> Selesaikan tugas dengan tenggat paling dekat terlebih dahulu daripada mengerjakan banyak tugas setengah jalan.</li>"
            "<li style='margin-bottom: 0.45rem;'><strong>Gunakan blok mikro 45-60 menit:</strong> Manfaatkan jeda antarjam kuliah di kampus untuk mencicil kerangka tulisan atau merapikan referensi.</li>"
            "<li><strong>Sesuaikan target atau slot harian:</strong> Tambahkan slot waktu luang malam hari sementara waktu di menu <em>Rancang Jadwal</em> hingga status verifikasi kembali hijau.</li>"
            "</ul>"
            "</div>"
        )
        st.markdown(overload_html, unsafe_allow_html=True)


# ==========================================
# 2. TES PREFERENSI BELAJAR
# ==========================================
def render_test_vark():
    st.markdown("<div class='editorial-header-title'>Tes Preferensi Belajar (VARK)</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Kuesioner refleksi untuk memetakan kecenderungan cara menyerap dan mengolah materi kuliahmu saat ini.</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class='academic-notice'>
            <strong>Pernyataan Instrumen Akademik:</strong> Kuesioner ini merupakan instrumen alternatif untuk memetakan preferensi belajar 
            dan belum tervalidasi secara ilmiah. Hasilnya menggambarkan kecenderungan saat ini dan dapat berkembang 
            seiring perubahan mata kuliah, materi ajar, dan pengalaman belajarmu.
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("form_vark_redesign"):
        answers = {}
        for idx, item in enumerate(VARK_QUESTIONS):
            st.markdown(
                f"""
                <div style='font-size: 0.95rem; font-weight: 600; color: #181D20; margin-bottom: 0.5rem;'>
                    {idx + 1}. {item['question']}
                </div>
                """,
                unsafe_allow_html=True,
            )
            picked_modalities: list[str] = []
            for opt_idx, (label, modality) in enumerate(item["options"]):
                checked = st.checkbox(
                    label=label,
                    value=False,
                    key=f"q_{item['id']}_opt_{opt_idx}",
                )
                if checked:
                    picked_modalities.append(modality)
            answers[item["id"]] = picked_modalities
            st.markdown("<div style='height: 1px; background: #EAE7DF; margin: 1.15rem 0 1.35rem 0;'></div>", unsafe_allow_html=True)

        submitted = st.form_submit_button("Hitung & Simpan Preferensi Belajar", type="primary")
        if submitted:
            if not any(answers.values()):
                st.warning("Pilih minimal satu opsi pada kuesioner sebelum menyimpan preferensi.")
                st.stop()
            from apps.ui.helpers import petakan_skor_vark
            scores, dominant = calculate_vark_scores(answers)
            st.session_state.user["vark_scores"] = scores
            st.session_state.user["dominant_preference"] = dominant
            st.session_state.user["has_tested"] = True
            client = _ambil_client_aktif()
            auth = st.session_state.get("auth")
            if client is not None and isinstance(auth, dict) and auth.get("user_id"):
                try:
                    skor_server = petakan_skor_vark(scores)
                    profil_sekarang = st.session_state.user
                    nama_simpan = str(profil_sekarang.get("name") or auth.get("nama") or "Pengguna").strip()
                    prodi_simpan = str(profil_sekarang.get("study_program") or "Informatika").strip()
                    try:
                        sem_simpan = int(str(profil_sekarang.get("semester") or 1).strip().split()[-1])
                    except (ValueError, IndexError):
                        sem_simpan = 1
                    blok_simpan = int(profil_sekarang.get("max_block_minutes") or 60)
                    client.ubah_profil(
                        auth["user_id"],
                        nama_simpan,
                        skor_server,
                        program_studi=prodi_simpan,
                        semester=sem_simpan,
                        durasi_blok_maks=blok_simpan,
                    )
                except (SelarasAPIError, ValueError) as e:
                    st.warning(f"Preferensi tersimpan di sesi, namun sinkronisasi server gagal: {e}")
            st.session_state.current_page = "Hasil Preferensi"
            st.rerun()


# ==========================================
# 3. HASIL PREFERENSI
# ==========================================
def render_result_vark():
    st.markdown("<div class='editorial-header-title'>Profil Preferensi Belajar Anda</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Distribusi modalitas belajar berdasarkan instrumen refleksi terkini.</div>",
        unsafe_allow_html=True,
    )

    user = st.session_state.user
    scores = user.get("vark_scores", {"Visual": 0, "Aural": 0, "Read/Write": 0, "Kinesthetic": 0})
    dominant_raw = str(user.get("dominant_preference") or "Visual").strip()
    _bagian_dom = [b.strip() for b in dominant_raw.split("&") if b.strip()]
    _is_mm = (
        "multi modal" in dominant_raw.lower()
        or len(_bagian_dom) >= 3
        or (len(scores) == 4 and len(set(scores.values())) == 1 and max(scores.values()) > 0)
    )
    dominant = "Multi Modal" if _is_mm else dominant_raw
    _headline_dom = (
        "Kamu memiliki profil belajar Multi Modal (seimbang di berbagai modalitas)."
        if _is_mm
        else f"Preferensi {dominant} kamu saat ini lebih dominan."
    )
    _narasi_dom = (
        "Kamu nyaman mengombinasikan berbagai pendekatan (visual, auditori, baca/tulis, dan praktik langsung) sesuai karakteristik materi. "
        if _is_mm
        else f"Kamu cenderung lebih nyaman dan efisien menyerap konsep abstrak melalui representasi dan sarana <strong>{dominant.lower()}</strong>. "
    )
    total_answers = max(sum(scores.values()), 1)

    st.markdown(
        f"""
        <div class='editorial-card editorial-card-highlight' style='padding: 1.75rem 2rem;'>
            <div style='font-size: 0.75rem; color: #18524B; text-transform: uppercase; font-weight: 700; letter-spacing: 0.08em; margin-bottom: 0.35rem;'>
                Hasil Kecenderungan Dominan
            </div>
            <div style='font-size: 1.65rem; font-weight: 700; color: #181D20; margin-bottom: 0.5rem;'>
                {_headline_dom}
            </div>
            <p style='color: #58626E; font-size: 0.95rem; line-height: 1.6; margin: 0;'>
                {_narasi_dom}
                Gunakan kecenderungan ini untuk memilih strategi studi yang selaras dengan mata kuliah aktifmu.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class='academic-notice'>
            <strong>Pernyataan Etis:</strong> Hasil ini menggambarkan preferensi belajar saat ini dan digunakan sebagai 
            salah satu pertimbangan dalam memberikan rekomendasi strategi belajar. Hasil ini bukan label kemampuan 
            atau batasan cara belajar.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<div style='font-size: 1.15rem; font-weight: 700; color: #181D20; margin-bottom: 0.85rem;'>Breakdown Distribusi Modalitas</div>", unsafe_allow_html=True)
    cols = st.columns(4)
    aspects = [
        ("Visual", scores.get("Visual", 0), "Bagan, mind map, diagram alir"),
        ("Aural / Auditori", scores.get("Aural", 0), "Diskusi lisan, analogi verbal"),
        ("Read / Write", scores.get("Read/Write", 0), "Catatan teks, sintesis literatur"),
        ("Kinestetik", scores.get("Kinesthetic", 0), "Simulasi nyata, studi kasus terapan"),
    ]

    for col, (name, val, desc) in zip(cols, aspects):
        with col:
                pct = int((val / total_answers) * 100)
                st.markdown(
                    f"""
                    <div class='metric-card'>
                        <div class='metric-label'>{name}</div>
                        <div class='metric-val'>{val} <span style='font-size: 1rem; font-weight: 500; color: #58626E;'>poin</span></div>
                        <div class='metric-delta'>{pct}% dari total refleksi</div>
                        <div style='font-size: 0.775rem; color: #8B95A0; margin-top: 0.4rem;'>{desc}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.progress(val / total_answers)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("<div style='font-size: 1.15rem; font-weight: 700; color: #181D20; margin-bottom: 0.85rem;'>Rekomendasi Strategi Awal untuk Dieksplorasi</div>", unsafe_allow_html=True)
    cards = load_strategy_cards()
    _bagian_dom = [b.strip().lower() for b in str(dominant or "").split("&") if b.strip()]
    _is_multimodal = (
        "multi modal" in str(dominant or "").lower()
        or len(_bagian_dom) >= 3
        or (len(scores) == 4 and len(set(scores.values())) == 1 and max(scores.values()) > 0)
    )
    if _is_multimodal:
        recommended_cards = []
        _dipakai = set()
        for _mod in ["Visual", "Aural", "Read/Write", "Kinesthetic"]:
            _cocok = next(
                (
                    c for c in cards
                    if _mod.lower() in str(c.get("modality", "")).lower()
                    and str(c.get("id", "")) not in _dipakai
                ),
                None,
            )
            if _cocok is not None:
                recommended_cards.append(_cocok)
                _dipakai.add(str(_cocok.get("id", "")))
        for c in cards:
            if len(recommended_cards) >= 4:
                break
            if str(c.get("id", "")) not in _dipakai:
                recommended_cards.append(c)
                _dipakai.add(str(_c.get("id", "")))
        recommended_cards = recommended_cards[:4]
    else:
        recommended_cards = [
            c for c in cards
            if any(m in str(c.get("modality", "")).lower() for m in (_bagian_dom or [str(dominant or "").lower()]))
        ][:2]

    _cols_per_row = 2 if len(recommended_cards) == 4 else max(1, len(recommended_cards))
    for _i in range(0, max(1, len(recommended_cards)), _cols_per_row):
            _baris_kartu = recommended_cards[_i:_i + _cols_per_row]
            card_cols = st.columns(len(_baris_kartu) if _baris_kartu else 1)
            for col, c in zip(card_cols, _baris_kartu):
                with col:
                    st.markdown(
                        f"""
                        <div class='editorial-card'>
                            <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem;'>
                                <span class='academic-pill pill-tag'>{c.get('id', '')} &bull; {c.get('modality', '')}</span>
                                <span class='academic-pill pill-selesai'>Disarankan</span>
                            </div>
                            <h4 style='margin: 0.25rem 0 0.5rem 0; color: #181D20;'>{c.get('strategy_name', '')}</h4>
                            <p style='font-size: 0.875rem; color: #58626E; line-height: 1.5; margin-bottom: 0.75rem;'>{c.get('description', '')}</p>
                            <div style='background: #F6F4EE; padding: 0.6rem 0.85rem; border-radius: 6px; font-size: 0.825rem; color: #38424D;'>
                                <strong>Contoh kuliah:</strong> {c.get('example_for_college_task', '-')}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    st.markdown("<br>", unsafe_allow_html=True)
    b1, b2, b3 = st.columns([1.2, 1.2, 1.2])
    with b1:
        if st.button("Katalog Strategi Lengkap", type="primary", use_container_width=True):
            st.session_state.current_page = "Strategi"
            st.rerun()
    with b2:
        if st.button("Lihat Tugas & Rencana", use_container_width=True):
            st.session_state.current_page = "Tugas"
            st.rerun()
    with b3:
        if st.button("Ulangi Kuesioner", use_container_width=True):
            st.session_state.current_page = "Tes Preferensi"
            st.rerun()


# ==========================================
# 4. DASHBOARD (EDITORIAL PRODUCTIVITY)
# ==========================================


def _ambil_client_aktif():
    auth = st.session_state.get("auth")
    if isinstance(auth, dict):
        return auth.get("client")
    return None


def _sinkron_tugas_dari_api(client) -> None:
    tugas_baru = muat_tugas(client)
    st.session_state.tasks = tugas_baru
    tugas_aktif = [t for t in tugas_baru if t["status"] != "Selesai"]
    if tugas_aktif:
        ids_aktif = {t["id"] for t in tugas_aktif}
        if st.session_state.get("selected_task_id") not in ids_aktif:
            st.session_state.selected_task_id = tugas_aktif[0]["id"]
    elif tugas_baru:
        if st.session_state.get("selected_task_id") not in {t["id"] for t in tugas_baru}:
            st.session_state.selected_task_id = tugas_baru[0]["id"]
    else:
        st.session_state.selected_task_id = None


def render_dashboard():
    user = st.session_state.user
    tasks = st.session_state.tasks

    greeting = get_time_greeting()
    from datetime import date as _date

    sekarang = datetime.now()
    today_str = format_date_id(sekarang)
    default_mulai = _date(sekarang.year, 9, 14) if sekarang.month >= 8 else _date(sekarang.year, 2, 16)
    mulai_str = user.get("semester_start")
    try:
        mulai_semester = _date.fromisoformat(mulai_str) if isinstance(mulai_str, str) else default_mulai
    except ValueError:
        mulai_semester = default_mulai
    pekan_akademik = max(1, min(16, ((sekarang.date() - mulai_semester).days // 7) + 1))

    st.markdown(f"<div class='editorial-header-title' style='text-align: center; font-size: 2.85rem !important; font-weight: 800; letter-spacing: -0.02em; margin-bottom: 0.35rem;'>{greeting}, {aman_html(user.get('name', 'Mahasiswa'))}</div>", unsafe_allow_html=True)
    prodi_dash = str(user.get("study_program") or "").strip()
    nama_dash = str(user.get("name") or "Mahasiswa").strip()
    bagian_header = [aman_html(nama_dash), f"Pekan Akademik ke-{pekan_akademik}", today_str]
    if prodi_dash:
        bagian_header.append(aman_html(prodi_dash))
    st.markdown(
        f"<div class='editorial-header-sub' style='text-align: center; margin-bottom: 1.35rem;'>{' &bull; '.join(bagian_header)}</div>",
        unsafe_allow_html=True,
    )

    active_tasks = [t for t in tasks if t.get("status") != "Selesai"]
    completed_tasks = [t for t in tasks if t.get("status") == "Selesai"]
    total_active_minutes = sum(t.get("estimasi_menit", 0) for t in active_tasks)

    sorted_active = sorted(active_tasks, key=lambda x: x["tenggat"])
    nearest_task = sorted_active[0] if sorted_active else None

    total_t = len(tasks)
    done_t = len(completed_tasks)
    pct_done = int((done_t / total_t) * 100) if total_t > 0 else 0

    # ==========================================
    # 1. GRID METRIK 2x2 (TERPUSAT & SEIMBANG)
    # ==========================================
    r1_c1, r1_c2 = st.columns(2, gap="medium")
    with r1_c1:
        st.markdown(
            f"""
            <div class='metric-card' style='text-align: center; padding: 1.25rem 1.35rem;'>
                <div style='font-size: 1.2rem; margin-bottom: 0.25rem;'>&#128203;</div>
                <div class='metric-label'>Tugas Aktif</div>
                <div class='metric-val'>{len(active_tasks)} <span style='font-size: 1rem; font-weight: 500; color: #58626E;'>tugas</span></div>
                <div class='metric-delta'>Belum diselesaikan saat ini</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with r1_c2:
        if nearest_task:
            days_left = (nearest_task["tenggat"] - datetime.now()).days
            status_text = f"{days_left} hari lagi" if days_left >= 0 else "Lewat tenggat"
            st.markdown(
                f"""
                <div class='metric-card' style='text-align: center; padding: 1.25rem 1.35rem;'>
                    <div style='font-size: 1.2rem; margin-bottom: 0.25rem;'>&#128197;</div>
                    <div class='metric-label'>Deadline Terdekat</div>
                    <div class='metric-val' style='font-size: 1.2rem; font-weight: 700; white-space: normal; line-height: 1.3;'>{aman_html(nearest_task['matkul'])}</div>
                    <div class='metric-delta'><span class='academic-pill pill-progress'>{status_text}</span> &bull; {nearest_task['tenggat'].strftime('%d %b')}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class='metric-card' style='text-align: center; padding: 1.25rem 1.35rem;'>
                    <div style='font-size: 1.2rem; margin-bottom: 0.25rem;'>&#128197;</div>
                    <div class='metric-label'>Deadline Terdekat</div>
                    <div class='metric-val' style='font-size: 1.2rem;'>Tuntas</div>
                    <div class='metric-delta'>Semua tugas terselesaikan</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)
    r2_c1, r2_c2 = st.columns(2, gap="medium")
    with r2_c1:
        st.markdown(
            f"""
            <div class='metric-card' style='text-align: center; padding: 1.25rem 1.35rem;'>
                <div style='font-size: 1.2rem; margin-bottom: 0.25rem;'>&#9201;</div>
                <div class='metric-label'>Estimasi Waktu</div>
                <div class='metric-val'>{format_duration(total_active_minutes)}</div>
                <div class='metric-delta'>Total durasi seluruh tugas aktif</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with r2_c2:
        st.markdown(
            f"""
            <div class='metric-card' style='text-align: center; padding: 1.25rem 1.35rem;'>
                <div style='font-size: 1.2rem; margin-bottom: 0.25rem;'>&#128200;</div>
                <div class='metric-label'>Progres Tugas</div>
                <div class='metric-val' style='color: #18524B;'>{pct_done}%</div>
                <div class='metric-delta'>{done_t} dari {total_t} tugas selesai</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 0.65rem;'></div>", unsafe_allow_html=True)

    # ==========================================
    # 2. PRIORITAS TUGAS HARI INI (FULL WIDTH)
    # ==========================================
    if nearest_task:
        task_type_clean = nearest_task["jenis"].replace("_", " ").title()
        sisa_hari = (nearest_task["tenggat"] - datetime.now()).days
        durasi_jam = round(nearest_task.get("estimasi_menit", 0) / 60, 1)
        bobot_val = float(nearest_task.get("bobot", 1.0))

        alasan_list = []
        if sisa_hari < 0:
            alasan_list.append("Tenggat sudah terlewat")
        elif sisa_hari <= 1:
            alasan_list.append("Deadline tinggal 1 hari lagi")
        elif sisa_hari <= 3:
            alasan_list.append(f"Deadline dalam {sisa_hari} hari")

        if durasi_jam >= 4:
            alasan_list.append(f"Estimasi pengerjaan cukup panjang ({format_duration(nearest_task['estimasi_menit'])})")
        if bobot_val >= 1.2:
            alasan_list.append(f"Bobot kesulitan tinggi ({bobot_val})")
        if nearest_task.get("status") == "Sedang Dikerjakan":
            alasan_list.append("Sedang dalam progres pengerjaan")
        if not alasan_list:
            alasan_list.append("Tenggat paling dekat dibanding tugas aktif lainnya")

        alasan_ringkas = " &bull; ".join(alasan_list)

        st.markdown(
            f"""
            <div class='editorial-card editorial-card-warning' style='padding: 1.4rem 1.65rem; margin-bottom: 0.65rem;'>
                <div style='display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 0.45rem;'>
                    <span style='font-size: 0.8rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #9A5B13;'>
                        Prioritas Tugas Hari Ini
                    </span>
                    <div style='display: flex; gap: 6px; align-items: center;'>
                        <span class='academic-pill pill-tag'>{aman_html(nearest_task['matkul'])}</span>
                        <span class='academic-pill pill-progress'>{aman_html(nearest_task['status'])}</span>
                    </div>
                </div>
                <h3 style='margin: 0.2rem 0 0.45rem 0; color: #181D20; font-size: 1.25rem; font-weight: 700;'>
                    {aman_html(nearest_task['nama'])}
                </h3>
                <div style='font-size: 0.86rem; color: #38424D; margin-bottom: 0.65rem;'>
                    <strong>{aman_html(task_type_clean)}</strong> &bull;
                    Deadline: <strong>{nearest_task['tenggat'].strftime('%d %b %Y, %H:%M WIB')}</strong> &bull;
                    Estimasi: <strong>{format_duration(nearest_task['estimasi_menit'])}</strong> &bull;
                    Bobot: <strong>{bobot_val}</strong>
                </div>
                <div style='background: #FDF8EE; border: 1px solid #F0DFC0; border-radius: 6px; padding: 0.55rem 0.8rem; font-size: 0.82rem; color: #6E4310;'>
                    <strong>Alasan prioritas:</strong> {alasan_ringkas}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        act_col1, act_col2 = st.columns(2)
        with act_col1:
            if st.button("Buat Jadwal", type="primary", use_container_width=True):
                st.session_state.selected_task_id = nearest_task["id"]
                st.session_state.current_page = "Rencana"
                st.rerun()
        with act_col2:
            if nearest_task["status"] != "Selesai":
                if st.button("Tandai Selesai", use_container_width=True):
                    client = _ambil_client_aktif()
                    if client is None:
                        st.error("Silakan masuk terlebih dahulu untuk mengubah status tugas.")
                    else:
                        try:
                            client.ubah_status(nearest_task["id"], status_ui_ke_server("Selesai"))
                            _sinkron_tugas_dari_api(client)
                            st.rerun()
                        except SelarasAPIError as e:
                            st.error(pesan_error_ramah(e))
    else:
        st.markdown(
            """
            <div class='editorial-card' style='padding: 1.35rem 1.6rem;'>
                <div style='font-size: 0.8rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #18524B; margin-bottom: 0.35rem;'>
                    Prioritas Tugas Hari Ini
                </div>
                <h4 style='color: #181D20; margin: 0 0 0.35rem 0;'>Tidak ada tugas mendesak</h4>
                <p style='color: #58626E; font-size: 0.88rem; margin: 0;'>Seluruh tugas terdaftar telah diselesaikan. Kamu bisa menambah tugas baru atau meninjau refleksi mingguan.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 0.85rem;'></div>", unsafe_allow_html=True)

    # ==========================================
    # 3. STRATEGI BELAJAR YANG DISARANKAN
    # ==========================================
    dom = str(user.get("dominant_preference") or "Visual").strip()
    jenis_tugas_aktif = (
        nearest_task["jenis"].replace("_", " ").title() if nearest_task else ""
    )
    sub_strategi = (
        f"Strategi yang relevan dengan preferensi <strong>{aman_html(dom)}</strong> dan tugas <strong>{aman_html(jenis_tugas_aktif)}</strong>."
        if jenis_tugas_aktif
        else f"Strategi yang relevan dengan preferensi belajar <strong>{aman_html(dom)}</strong>."
    )

    st.markdown(
        f"""
        <div class='editorial-card' style='padding: 1.25rem 1.5rem; margin-bottom: 0.65rem;'>
            <div style='display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;'>
                <div>
                    <div style='font-size: 1.05rem; font-weight: 700; color: #181D20;'>Strategi Belajar yang Disarankan</div>
                    <div style='font-size: 0.84rem; color: #58626E; margin-top: 0.2rem;'>{sub_strategi}</div>
                </div>
                <span class='academic-pill pill-tag'>Preferensi: {aman_html(dom)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cards = load_strategy_cards()
    konteks_strategi = {
        "V01": {
            "jenis": ["ujian", "kuis", "rangkuman", "makalah", "presentasi"],
            "kapan": "Cocok saat memulai dari nol untuk memecah bab materi besar menjadi cabang subtopik yang terstruktur.",
        },
        "V02": {
            "jenis": ["laporan praktikum", "makalah", "analisis", "studi kasus", "proyek"],
            "kapan": "Cocok saat menghubungkan sebab-akibat, alur sistem, atau keterkaitan antarvariabel pada laporan/analisis.",
        },
        "V03": {
            "jenis": ["laporan praktikum", "proyek", "pemrograman", "algoritma"],
            "kapan": "Cocok untuk memetakan langkah eksekusi, percabangan logika, atau tahapan percobaan praktikum.",
        },
        "V04": {
            "jenis": ["ujian", "kuis", "presentasi", "rangkuman"],
            "kapan": "Cocok saat perlu membandingkan dua metode, teori, atau hasil percobaan secara berdampingan.",
        },
        "V05": {
            "jenis": ["laporan praktikum", "proyek", "desain", "presentasi"],
            "kapan": "Cocok untuk menyusun kerangka tampilan antarmuka, sketsa arsitektur, atau alur slide presentasi.",
        },
    }

    modalitas_aktif = [m.strip().lower() for m in dom.split("&") if m.strip()]
    def cocok_modalitas(card_mod: str) -> bool:
        cm = card_mod.lower()
        return any(m in cm or cm in m for m in modalitas_aktif)
    def skor_kartu(card: dict):
        cid = str(card.get("id", "")).upper()
        mod_cocok = cocok_modalitas(str(card.get("modality", "")))
        jenis_json = [str(j).lower() for j in (card.get("jenis_tugas") or [])]
        jenis_map = konteks_strategi.get(cid, {}).get("jenis", [])
        semua_jenis = jenis_json + jenis_map
        tugas_cocok = bool(
            jenis_tugas_aktif
            and any(
                j in jenis_tugas_aktif.lower() or jenis_tugas_aktif.lower() in j
                for j in semua_jenis
            )
        )
        return (int(mod_cocok and tugas_cocok), int(mod_cocok), int(tugas_cocok))

    _reflections_dash = st.session_state.get('reflections') or []
    ranked_cards = rank_strategies_ml(
        cards=cards,
        dominant_preference=dom,
        task_type=jenis_tugas_aktif or '',
        vark_scores=user.get('vark_scores') or {},
        reflections=_reflections_dash,
    )
    _scores_vark = user.get('vark_scores') or {}
    _all_four_equal = (
        len(_scores_vark) == 4
        and len(set(_scores_vark.values())) == 1
        and max(_scores_vark.values()) > 0
    )
    _is_multi_modal_dash = ('multi modal' in dom.lower()) or (len(modalitas_aktif) >= 3) or _all_four_equal
    _target_count = 4 if _is_multi_modal_dash else 2
    card_recs = []
    terpakai_ids = set()
    _mod_targets = ['visual', 'aural', 'read/write', 'kinesthetic'] if _is_multi_modal_dash else modalitas_aktif[:2]
    for mod_key in _mod_targets:
        kandidat = next(
            (
                c for c in ranked_cards
                if str(c.get('id', '')) not in terpakai_ids
                and (mod_key in str(c.get('modality', '')).lower() or str(c.get('modality', '')).lower() in mod_key)
            ),
            None,
        )
        if kandidat is not None:
            card_recs.append(kandidat)
            terpakai_ids.add(str(kandidat.get('id', '')))
    for c in ranked_cards:
        if len(card_recs) >= _target_count:
            break
        if str(c.get('id', '')) not in terpakai_ids:
            card_recs.append(c)
            terpakai_ids.add(str(c.get('id', '')))
    card_recs = card_recs[:_target_count]
    _cols_per_row = 2 if len(card_recs) == 4 else max(1, len(card_recs))
    for _row_start in range(0, max(1, len(card_recs)), _cols_per_row):
        _row_cards = card_recs[_row_start:_row_start + _cols_per_row]
        strat_cols = st.columns(len(_row_cards) if _row_cards else 1)
        for col_s, c in zip(strat_cols, _row_cards):
            with col_s:
                cid = str(c.get("id", "")).upper()
                mod_cocok = cocok_modalitas(str(c.get("modality", "")))
                jenis_json = [str(j).lower() for j in (c.get("jenis_tugas") or [])]
                jenis_map = konteks_strategi.get(cid, {}).get("jenis", [])
                tugas_cocok = bool(
                    jenis_tugas_aktif
                    and any(
                        j in jenis_tugas_aktif.lower() or jenis_tugas_aktif.lower() in j
                        for j in (jenis_json + jenis_map)
                    )
                )

                if mod_cocok and tugas_cocok:
                    badge_kanan = f"Skor ML {int(round(float(c.get('ml_fit_score', 0.5)) * 100))}% &bull; {aman_html(jenis_tugas_aktif)}"
                    alasan_teks = (
                        f"Selaras dengan preferensi <strong>{aman_html(dom)}</strong> dan efektif untuk "
                        f"tugas bertipe <strong>{aman_html(jenis_tugas_aktif)}</strong>."
                    )
                elif mod_cocok:
                    badge_kanan = f"Sesuai Preferensi {aman_html(dom)}"
                    alasan_teks = f"Mendukung cara belajarmu yang dominan <strong>{aman_html(dom)}</strong>."
                else:
                    badge_kanan = f"Relevan: {aman_html(jenis_tugas_aktif or 'Tugas Aktif')}"
                    alasan_teks = f"Alur kerjanya sesuai untuk karakter tugas <strong>{aman_html(jenis_tugas_aktif or 'kuliah')}</strong>."

                kapan_teks = (
                    konteks_strategi.get(cid, {}).get("kapan")
                    or str(c.get("suitable_for") or "").strip()
                    or "Cocok digunakan saat memetakan struktur inti tugas sebelum mulai mengerjakan."
                )

                st.markdown(
                    f"""
                    <div class='editorial-card' style='padding: 1.15rem 1.35rem; height: 100%;'>
                        <div style='display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 0.35rem;'>
                            <span class='academic-pill pill-tag'>{aman_html(cid)} &bull; {aman_html(c.get('modality', ''))}</span>
                            <span style='font-size: 0.74rem; color: #18524B; font-weight: 600; text-align: right;'>{badge_kanan}</span>
                        </div>
                        <h4 style='margin: 0.25rem 0 0.4rem 0; color: #181D20; font-size: 1.05rem;'>{aman_html(c.get('strategy_name', ''))}</h4>
                        <p style='font-size: 0.84rem; color: #58626E; line-height: 1.5; margin-bottom: 0.55rem;'>
                            {aman_html(c.get('description', ''))}
                        </p>
                        <div style='border-top: 1px solid #ECE9E1; padding-top: 0.5rem; margin-bottom: 0.55rem; font-size: 0.79rem; color: #38424D; line-height: 1.45;'>
                            <div style='margin-bottom: 0.25rem;'><strong>Alasan:</strong> {alasan_teks}</div>
                            <div><strong>Kapan digunakan:</strong> {aman_html(kapan_teks)}</div>
                        </div>
                        <div style='background: #F6F4EE; padding: 0.45rem 0.7rem; border-radius: 6px; font-size: 0.79rem; color: #38424D;'>
                            <strong>Contoh:</strong> {aman_html(c.get('example_for_college_task', '-'))}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    if st.button("Eksplorasi Katalog Strategi", use_container_width=True):
        st.session_state.current_page = "Strategi"
        st.rerun()

    st.markdown("<div style='height: 0.85rem;'></div>", unsafe_allow_html=True)

    # ==========================================
    # 4. TUGAS MINGGU INI (FULL WIDTH UNIFIED)
    # ==========================================
    tugas_lainnya = sorted_active[1:4]
    if tugas_lainnya:
        baris_tugas_html = []
        for idx_item, t in enumerate(tugas_lainnya, start=1):
            t_type = t["jenis"].replace("_", " ").title()
            item_html = (
                "<div style='background: #FAF9F6; border: 1px solid #ECE8DF; border-radius: 8px; "
                "padding: 0.8rem 1.05rem; margin-bottom: 0.55rem; display: flex; justify-content: space-between; "
                "align-items: center; gap: 12px;'>"
                "<div style='display: flex; align-items: center; gap: 0.75rem;'>"
                "<span style='width: 24px; height: 24px; border-radius: 6px; background: #EAE6DC; color: #38424D; "
                "font-size: 0.75rem; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;'>"
                f"{idx_item}</span>"
                "<div>"
                f"<div style='font-weight: 600; font-size: 0.92rem; color: #181D20;'>{aman_html(t['nama'])}</div>"
                f"<div style='font-size: 0.79rem; color: #58626E; margin-top: 0.15rem;'>{aman_html(t['matkul'])} &bull; {aman_html(t_type)} &bull; {format_duration(t['estimasi_menit'])}</div>"
                "</div></div>"
                f"<div style='text-align: right; flex-shrink: 0;'><span class='academic-pill pill-pending'>{t['tenggat'].strftime('%d %b %H:%M')}</span></div>"
                "</div>"
            )
            baris_tugas_html.append(item_html)
        isi_tugas_html = "".join(baris_tugas_html)
    else:
        isi_tugas_html = (
            "<div style='background: #FAF9F6; border: 1px dashed #DCD7CC; border-radius: 8px; "
            "padding: 0.85rem 1.05rem; font-size: 0.84rem; color: #58626E;'>"
            "Tidak ada antrean tugas aktif lain di luar prioritas utama saat ini.</div>"
        )

    kartu_minggu_html = (
        "<div class='editorial-card' style='padding: 1.35rem 1.55rem; margin-bottom: 0.65rem;'>"
        "<div style='display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; "
        "gap: 8px; padding-bottom: 0.8rem; margin-bottom: 0.85rem; border-bottom: 1px solid #ECE9E1;'>"
        "<div>"
        "<div style='font-size: 1.05rem; font-weight: 700; color: #181D20;'>Tugas Minggu Ini</div>"
        "<div style='font-size: 0.83rem; color: #58626E; margin-top: 0.15rem;'>Antrean tugas aktif berikutnya di luar prioritas utama hari ini.</div>"
        "</div>"
        f"<span class='academic-pill pill-tag'>{len(tugas_lainnya)} antrean</span>"
        "</div>"
        f"{isi_tugas_html}"
        "</div>"
    )
    st.markdown(kartu_minggu_html, unsafe_allow_html=True)

    if st.button("Lihat Seluruh Daftar Tugas", use_container_width=True):
        st.session_state.current_page = "Tugas"
        st.rerun()


# ==========================================
# 5. TUGAS (TASK MANAGEMENT)
# ==========================================
def render_tasks():
    st.markdown("<div class='editorial-header-title'>Manajemen Tugas Kuliah</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Pantau tenggat akademik, atur bobot pengerjaan, dan hitung estimasi beban waktu secara objektif.</div>",
        unsafe_allow_html=True,
    )

    client = _ambil_client_aktif()
    if client is not None and not st.session_state.get("_tugas_sudah_dimuat"):
        try:
            _sinkron_tugas_dari_api(client)
            st.session_state._tugas_sudah_dimuat = True
        except SelarasAPIError as e:
            st.error(pesan_error_ramah(e))

    notif_sukses = st.session_state.pop("notif_tugas_sukses", None)
    if notif_sukses:
        st.toast(notif_sukses)
        st.success(notif_sukses)

    if st.session_state.pop("pindah_ke_daftar_tugas", False):
        st.session_state["tab_manajemen_tugas"] = "Daftar Tugas"
    if "tab_manajemen_tugas" not in st.session_state:
        st.session_state["tab_manajemen_tugas"] = "Daftar Tugas"

    # Gaya tab menyerupai tab asli untuk radio Daftar Tugas / Tambah Tugas Baru
    st.markdown(
        """
        <style>
        div[data-testid="stRadio"] > div[role="radiogroup"] {
            gap: 0.35rem;
            border-bottom: 1px solid #E6E3DB;
            padding-bottom: 0.45rem;
            margin-bottom: 1rem;
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] > label {
            background: #FAF9F6;
            border: 1px solid #E6E3DB;
            border-radius: 8px 8px 0 0;
            padding: 0.45rem 1rem !important;
            margin-right: 0 !important;
            cursor: pointer;
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] > label > div:first-child {
            display: none !important;
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] > label:has(input:checked) {
            background: #FFFFFF !important;
            border-color: #18524B !important;
            border-bottom-color: #FFFFFF !important;
        }
        div[data-testid="stRadio"] > div[role="radiogroup"] > label:has(input:checked) p {
            color: #18524B !important;
            font-weight: 700 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    tampilan_aktif = st.radio(
        "Tampilan Tugas",
        options=["Daftar Tugas", "Tambah Tugas Baru"],
        key="tab_manajemen_tugas",
        horizontal=True,
        label_visibility="collapsed",
    )

    if tampilan_aktif == "Daftar Tugas":
        tasks = st.session_state.tasks
        if not tasks:
            st.info("Belum ada tugas kuliah tersimpan. Pilih 'Tambah Tugas Baru' di atas untuk mencatat tugas.")
        else:
            filter_mode = st.pills("Filter Tampilan", ["Semua", "Sedang Dikerjakan", "Belum Dimulai", "Selesai"], default="Semua")
            filtered_tasks = tasks
            if filter_mode != "Semua":
                filtered_tasks = [t for t in tasks if t.get("status") == filter_mode]

            for t in filtered_tasks:
                status_pill = {
                    "Selesai": "pill-selesai",
                    "Sedang Dikerjakan": "pill-progress",
                    "Belum Dimulai": "pill-pending",
                    "Terlambat": "pill-late",
                }.get(t["status"], "pill-pending")

                t_type = t["jenis"].replace("_", " ").title()

                st.markdown(
                    f"""
                    <div class='editorial-card'>
                        <div style='display: flex; justify-content: space-between; align-items: flex-start;'>
                            <div>
                                <span class='academic-pill pill-tag'>{aman_html(t['matkul'])}</span>
                                <h3 style='margin: 0.35rem 0 0.45rem 0; color: #181D20; font-size: 1.15rem; font-weight: 700;'>
                                    {aman_html(t['nama'])}
                                </h3>
                            </div>
                            <span class='academic-pill {status_pill}'>{aman_html(t['status'])}</span>
                        </div>
                        <div style='display: flex; gap: 8px; flex-wrap: wrap; margin: 0.5rem 0 0.75rem 0;'>
                            <span class='academic-pill pill-pending'>Jenis: {aman_html(t_type)}</span>
                            <span class='academic-pill pill-pending'>Tingkat Kesulitan: {t['bobot']}</span>
                            <span class='academic-pill pill-pending'>Estimasi Waktu Pengerjaan: {format_duration(t['estimasi_menit'])} ({t['estimasi_menit']} mnt)</span>
                            <span class='academic-pill pill-pending'>Tenggat: {t['tenggat'].strftime('%d %b %Y, %H:%M')}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                b_c1, b_c2, b_c3, _ = st.columns([1.2, 1.2, 1.35, 2.15])
                with b_c1:
                    if t["status"] != "Selesai":
                        if st.button("Rancang Jadwal", key=f"plan_{t['id']}", use_container_width=True):
                            st.session_state.selected_task_id = t["id"]
                            st.session_state.current_page = "Rencana"
                            st.rerun()
                with b_c2:
                    if t["status"] != "Selesai":
                        if st.button("Tandai Selesai", key=f"done_{t['id']}", use_container_width=True):
                            if client is None:
                                st.error("Silakan masuk terlebih dahulu untuk mengubah status tugas.")
                            else:
                                try:
                                    client.ubah_status(t["id"], status_ui_ke_server("Selesai"))
                                    _sinkron_tugas_dari_api(client)
                                    st.session_state.notif_tugas_sukses = f"Tugas '{t['nama']}' ditandai selesai."
                                    st.rerun()
                                except SelarasAPIError as e:
                                    st.error(pesan_error_ramah(e))
                    else:
                        if st.button("Buka Kembali", key=f"reopen_{t['id']}", use_container_width=True):
                            if client is None:
                                st.error("Silakan masuk terlebih dahulu untuk mengubah status tugas.")
                            else:
                                try:
                                    client.ubah_status(t["id"], status_ui_ke_server("Sedang Dikerjakan"))
                                    _sinkron_tugas_dari_api(client)
                                    st.rerun()
                                except SelarasAPIError as e:
                                    st.error(pesan_error_ramah(e))
                with b_c3:
                    kunci_konfirmasi = f"konfirmasi_hapus_{t['id']}"
                    if not st.session_state.get(kunci_konfirmasi, False):
                        if st.button("Hapus", key=f"del_{t['id']}", use_container_width=True):
                            st.session_state[kunci_konfirmasi] = True
                            st.rerun()
                    else:
                        c_ya, c_batal = st.columns(2)
                        with c_ya:
                            if st.button("Yakin", key=f"confirm_del_{t['id']}", type="primary", use_container_width=True):
                                if client is None:
                                    st.error("Silakan masuk terlebih dahulu untuk menghapus tugas.")
                                else:
                                    try:
                                        client.hapus_tugas(t["id"])
                                        st.session_state.pop(kunci_konfirmasi, None)
                                        _sinkron_tugas_dari_api(client)
                                        st.session_state.notif_tugas_sukses = f"Tugas '{t['nama']}' berhasil dihapus."
                                        st.rerun()
                                    except SelarasAPIError as e:
                                        st.error(pesan_error_ramah(e))
                        with c_batal:
                            if st.button("Batal", key=f"cancel_del_{t['id']}", use_container_width=True):
                                st.session_state.pop(kunci_konfirmasi, None)
                                st.rerun()

    else:
        jenis_options = list(MENIT_DASAR.keys())

        f_nama = st.text_input(
            "Nama / Judul Tugas Kuliah",
            key="input_f_nama_tugas",
            placeholder="Contoh: Laporan Akhir Analisis Jaringan Komputer",
        )
        f_matkul = st.text_input(
            "Mata Kuliah",
            key="input_f_matkul_tugas",
            placeholder="Contoh: Komunikasi Data dan Jaringan",
        )

        col_jenis, col_bobot = st.columns(2)
        with col_jenis:
            f_jenis = st.selectbox(
                "Jenis Tugas",
                options=jenis_options,
                key="input_f_jenis_tugas",
                format_func=lambda x: f"{x.replace('_', ' ').title()} (Menit Dasar: {MENIT_DASAR[x]}m)",
            )
        with col_bobot:
            f_bobot = st.slider(
                "Tingkat Kesulitan Tugas (0.0 = Ringan, 1.0 = Sangat Kompleks)",
                min_value=0.0,
                max_value=1.0,
                value=0.25,
                step=0.05,
                key="input_f_bobot_tugas",
            )
            with st.popover("Panduan Tingkat Kesulitan"):
                st.markdown(
                    "| Rentang | Kategori | Tambahan Waktu | Kondisi Tugas |\n"
                    "| :--- | :--- | :--- | :--- |\n"
                    "| **0.00 - 0.15** | Ringan | `+0%` s.d. `+15%` | Materi dikuasai, instruksi jelas |\n"
                    "| **0.20 - 0.35** | Normal | `+20%` s.d. `+35%` | Tugas rutin, referensi ringan |\n"
                    "| **0.40 - 0.65** | Menengah - Sulit | `+40%` s.d. `+65%` | Analisis, data baru, atau debugging |\n"
                    "| **0.70 - 1.00** | Sangat Kompleks | `+70%` s.d. `+100%` | Topik baru, riset panjang, atau proyek besar"
                )
        persen_kesulitan = int(round(f_bobot * 100))
        estimasi_kalkulasi = estimate_effort(jenis=f_jenis, bobot=f_bobot)
        estimasi_ramah_html = (
            "<div style='background: #EDF5F4; border: 1px solid #D0E5E3; border-radius: 10px; "
            "padding: 1.05rem 1.25rem; margin: 0.65rem 0 1.05rem 0;'>"
            "<div style='font-size: 0.775rem; text-transform: uppercase; font-weight: 700; "
            "color: #18524B; letter-spacing: 0.06em; margin-bottom: 0.35rem;'>"
            "Estimasi Waktu Pengerjaan</div>"
            f"<div style='font-size: 1.55rem; font-weight: 800; color: #18524B; line-height: 1.2;'>"
            f"{format_duration(estimasi_kalkulasi)}</div>"
            "<div style='font-size: 0.84rem; color: #38424D; margin-top: 0.25rem; margin-bottom: 0.85rem;'>"
            "Estimasi setelah penyesuaian tingkat kesulitan tugas.</div>"
            "<div style='display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.65rem;'>"
            "<div style='background: #FFFFFF; border: 1px solid #D6E7E5; border-radius: 8px; padding: 0.65rem 0.85rem;'>"
            "<div style='font-size: 0.75rem; color: #58626E; margin-bottom: 0.15rem;'>Waktu dasar</div>"
            f"<div style='font-size: 0.98rem; font-weight: 700; color: #181D20;'>{MENIT_DASAR[f_jenis]} menit</div>"
            "</div>"
            "<div style='background: #FFFFFF; border: 1px solid #D6E7E5; border-radius: 8px; padding: 0.65rem 0.85rem;'>"
            "<div style='font-size: 0.75rem; color: #58626E; margin-bottom: 0.15rem;'>Penyesuaian kesulitan</div>"
            f"<div style='font-size: 0.98rem; font-weight: 700; color: #18524B;'>+{persen_kesulitan}%</div>"
            "</div>"
            "</div>"
            "</div>"
        )
        st.markdown(estimasi_ramah_html, unsafe_allow_html=True)

        col_tgl, col_jam = st.columns(2)
        with col_tgl:
            f_tgl = st.date_input(
                "Tanggal Tenggat (Deadline)",
                value=datetime.now().date() + timedelta(days=3),
                key="input_f_tgl_tugas",
            )
        with col_jam:
            f_jam = st.time_input(
                "Jam Tenggat",
                value=time(23, 59),
                key="input_f_jam_tugas",
            )

        f_status = st.selectbox(
            "Status Pengerjaan",
            options=["Belum Dimulai", "Sedang Dikerjakan", "Selesai", "Terlambat"],
            index=0,
            key="input_f_status_tugas",
        )

        submit_tugas = st.button("Simpan Tugas", type="primary", key="btn_simpan_tugas_baru")

        if submit_tugas:
            if not f_nama.strip() or not f_matkul.strip():
                st.error("Nama tugas dan mata kuliah wajib diisi.")
            elif client is None:
                st.error("Silakan masuk terlebih dahulu sebelum menambahkan tugas.")
            else:
                tenggat_dt = datetime.combine(f_tgl, f_jam)
                try:
                    hasil_buat = client.buat_tugas(
                        judul=f_nama.strip(),
                        matkul=f_matkul.strip(),
                        jenis=f_jenis,
                        bobot=float(f_bobot),
                        tenggat=tenggat_dt,
                    )
                    if f_status != "Belum Dimulai" and isinstance(hasil_buat, dict) and hasil_buat.get("id"):
                        client.ubah_status(hasil_buat["id"], status_ui_ke_server(f_status))
                    _sinkron_tugas_dari_api(client)
                    st.session_state._tugas_sudah_dimuat = True
                    st.session_state.notif_tugas_sukses = f"Tugas '{f_nama.strip()}' berhasil ditambahkan!"
                    st.session_state.pindah_ke_daftar_tugas = True
                    st.rerun()
                except SelarasAPIError as e:
                    st.error(pesan_error_ramah(e))



# ==========================================
# 6. RENCANA (PLANNER & SCHEDULER)
# ==========================================
def render_planner():
    st.markdown("<div class='editorial-header-title'>Rancang Jadwal Belajar (Planner)</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Alokasikan sesi pengerjaan tugas ke dalam slot waktu luang secara terstruktur dan realistis.</div>",
        unsafe_allow_html=True,
        help="Panduan bobot (tambahan waktu dari durasi dasar): 0.00-0.15 Sangat Ringan (+0% s.d. +15%, materi sudah dikuasai); 0.20-0.35 Normal (+20% s.d. +35%, tugas rutin/referensi ringan); 0.40-0.65 Menengah-Sulit (+40% s.d. +65%, analisis/data/debugging); 0.70-1.00 Sangat Kompleks (+70% s.d. +100%, topik baru/riset panjang).",
    )

    tasks = st.session_state.tasks
    if not tasks:
        st.info("Belum ada tugas kuliah yang terdaftar. Buat tugas terlebih dahulu di halaman Tugas.")
        return

    task_map = {f"{t['nama']} ({t['matkul']})": t["id"] for t in tasks}
    selected_id = st.session_state.selected_task_id
    default_index = 0
    for idx, (label, tid) in enumerate(task_map.items()):
        if tid == selected_id:
            default_index = idx
            break

    selected_label = st.selectbox("Pilih Tugas yang Ingin Dijadwalkan", options=list(task_map.keys()), index=default_index)
    current_task = next(t for t in tasks if t["id"] == task_map[selected_label])
    st.session_state.selected_task_id = current_task["id"]

    t_type = current_task["jenis"].replace("_", " ").title()

    # Detail Tugas Card
    st.markdown(
        f"""
        <div class='editorial-card' style='border-top: 3px solid #18524B;'>
            <div style='display: flex; justify-content: space-between; align-items: flex-start;'>
                <div>
                    <span class='academic-pill pill-tag'>{aman_html(current_task['matkul'])}</span>
                    <h3 style='margin: 0.35rem 0 0.35rem 0; color: #181D20;'>{aman_html(current_task['nama'])}</h3>
                    <div style='font-size: 0.85rem; color: #58626E;'>
                        Jenis: {aman_html(t_type)} &bull; Bobot: {current_task['bobot']} &bull; Tenggat: <strong>{current_task['tenggat'].strftime('%d %B %Y, %H:%M WIB')}</strong>
                    </div>
                </div>
                <div style='text-align: right;'>
                    <div style='font-size: 0.75rem; text-transform: uppercase; color: #8B95A0; font-weight: 700;'>Kebutuhan Durasi</div>
                    <div style='font-size: 1.35rem; font-weight: 700; color: #18524B;'>{format_duration(current_task['estimasi_menit'])}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Jendela Slot Waktu Luang Mahasiswa (kapasitas dihitung server saat preview/konfirmasi)
    if "free_slots" not in st.session_state:
        st.session_state.free_slots = []
    free_slots = st.session_state.free_slots

    col_slot_left, col_slot_right = st.columns([1.3, 1.0])

    with col_slot_left:
        st.markdown("<div style='font-size: 1.05rem; font-weight: 700; color: #181D20; margin-bottom: 0.5rem;'>Jendela Slot Waktu Luang Mahasiswa</div>", unsafe_allow_html=True)
        st.caption("Daftar waktu luang yang dialokasikan sebelum tenggat tugas.")

        if not free_slots:
            st.warning("Isi waktu belajarmu dulu pada panel Tambah Slot Waktu Luang sebelum menyusun jadwal.")
        else:
            for i, (start, end) in enumerate(free_slots):
                c_slot_card, c_slot_del = st.columns([5.5, 1.0], vertical_alignment="center")
                with c_slot_card:
                    durasi = int((end - start).total_seconds() / 60)
                    is_before_deadline = end <= current_task["tenggat"]
                    tag_deadline = "<span class='academic-pill pill-selesai'>Sebelum Tenggat</span>" if is_before_deadline else "<span class='academic-pill pill-late'>Melewati Tenggat</span>"

                    st.markdown(
                        f"""
                        <div class='time-block-row'>
                            <div>
                                <strong>Slot {i + 1}:</strong> {start.strftime('%a, %d %b %Y')} &bull; {start.strftime('%H:%M')} &mdash; {end.strftime('%H:%M')} WIB
                            </div>
                            <div style='display: flex; gap: 8px; align-items: center;'>
                                <span style='font-size: 0.825rem; font-weight: 600; color: #58626E;'>{durasi} mnt</span>
                                {tag_deadline}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                with c_slot_del:
                    if st.button("Hapus", key=f"hapus_slot_{i}_{int(start.timestamp())}", use_container_width=True):
                        st.session_state.free_slots.pop(i)
                        simpan_slot_tersimpan(st.session_state.free_slots)
                        st.rerun()
    with col_slot_right:
        st.markdown("<div style='font-size: 1.05rem; font-weight: 700; color: #181D20; margin-bottom: 0.5rem;'>Tambah Slot Waktu Luang</div>", unsafe_allow_html=True)
        with st.form("form_slot_baru"):
            s_tgl = st.date_input("Tanggal Sesi", value=datetime.now().date() + timedelta(days=1))
            s_mulai = st.time_input("Mulai Pukul", value=time(9, 0))
            s_selesai = st.time_input("Selesai Pukul", value=time(12, 0))

            submit_slot = st.form_submit_button("Tambahkan Jendela Waktu", use_container_width=True)
            if submit_slot:
                dt_mulai = datetime.combine(s_tgl, s_mulai)
                dt_selesai = datetime.combine(s_tgl, s_selesai)
                if dt_mulai >= dt_selesai:
                    st.error("Waktu mulai harus lebih awal dari waktu selesai.")
                else:
                    if "free_slots" not in st.session_state:
                        st.session_state.free_slots = []
                    bentrok_slot = next(
                        ((s, e) for s, e in st.session_state.free_slots if dt_mulai < e and dt_selesai > s),
                        None,
                    )
                    if bentrok_slot is not None:
                        s_ada, e_ada = bentrok_slot
                        st.error(
                            f"Waktu bentrok dengan slot yang sudah ada ({s_ada.strftime('%d %b %Y %H:%M')} - {e_ada.strftime('%H:%M')} WIB). Pilih rentang waktu lain."
                        )
                    else:
                        st.session_state.free_slots.append((dt_mulai, dt_selesai))
                        simpan_slot_tersimpan(st.session_state.free_slots)
                        st.success("Slot waktu luang berhasil ditambahkan!")
                        st.rerun()

        # Reset ke Slot Bawaan dinonaktifkan: slot wajib diinput manual oleh user
            # st.rerun()

    st.markdown("<br><hr style='border: none; border-top: 1px solid #E6E3DB;'><br>", unsafe_allow_html=True)

    # Eksekusi Auto-Planner
    # Ringkasan Kecukupan Waktu (real-time dari slot sebelum tenggat)
    kebutuhan_menit = int(current_task.get("estimasi_menit", 0))
    tersedia_menit = sum(
        max(0, int((end - start).total_seconds() // 60))
        for start, end in free_slots
        if end <= current_task["tenggat"]
    )
    persen_terpenuhi = min(100.0, (tersedia_menit / kebutuhan_menit * 100.0)) if kebutuhan_menit > 0 else 100.0
    kurang_menit = max(0, kebutuhan_menit - tersedia_menit)
    is_cukup = kurang_menit == 0 and kebutuhan_menit > 0

    badge_bg = "#E6F4EA" if is_cukup else "#FEF3C7"
    badge_fg = "#137333" if is_cukup else "#92400E"
    badge_txt = "Cukup" if is_cukup else "Belum cukup"
    bar_color = "#18524B" if is_cukup else "#D97706"
    persen_str = f"{persen_terpenuhi:.1f}".replace(".", ",")
    ket_kurang = (
        "Semua kebutuhan waktu tugas sudah tercukupi."
        if is_cukup
        else f"Kurang {format_duration(kurang_menit)}"
    )

    st.markdown(
        f"""
        <div style='background: #FFFFFF; border: 1px solid #E6E3DB; border-radius: 14px; padding: 1.15rem 1.3rem; margin-bottom: 1rem;'>
            <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.85rem;'>
                <div style='font-size: 1rem; font-weight: 700; color: #181D20;'>Kecukupan Waktu</div>
                <span style='background: {badge_bg}; color: {badge_fg}; font-size: 0.78rem; font-weight: 700; padding: 0.25rem 0.7rem; border-radius: 999px;'>{badge_txt}</span>
            </div>
            <div style='display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; margin-bottom: 0.9rem;'>
                <div style='background: #F8F7F4; border: 1px solid #ECE9E1; border-radius: 10px; padding: 0.75rem 0.9rem;'>
                    <div style='font-size: 0.76rem; color: #64748B; font-weight: 600; margin-bottom: 0.2rem;'>Durasi yang dibutuhkan</div>
                    <div style='font-size: 1.05rem; font-weight: 700; color: #181D20;'>{format_duration(kebutuhan_menit)}</div>
                </div>
                <div style='background: #F8F7F4; border: 1px solid #ECE9E1; border-radius: 10px; padding: 0.75rem 0.9rem;'>
                    <div style='font-size: 0.76rem; color: #64748B; font-weight: 600; margin-bottom: 0.2rem;'>Total waktu tersedia</div>
                    <div style='font-size: 1.05rem; font-weight: 700; color: #181D20;'>{format_duration(tersedia_menit)}</div>
                </div>
            </div>
            <div style='background: #ECE9E1; height: 8px; border-radius: 999px; overflow: hidden; margin-bottom: 0.45rem;'>
                <div style='background: {bar_color}; width: {persen_terpenuhi:.1f}%; height: 100%; border-radius: 999px;'></div>
            </div>
            <div style='display: flex; justify-content: space-between; align-items: center; font-size: 0.84rem;'>
                <span style='font-weight: 700; color: #181D20;'>{persen_str}% terpenuhi</span>
                <span style='font-weight: 600; color: {badge_fg};'>{ket_kurang}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<div style='font-size: 1.15rem; font-weight: 700; color: #181D20; margin-bottom: 0.5rem;'>Eksekusi Penjadwalan Terverifikasi (Auto-Planner)</div>", unsafe_allow_html=True)
    c_p1, c_p2 = st.columns([1.3, 1.0])
    with c_p1:
        maks_blok = st.slider(
            "Batas Maksimal Durasi per Blok Belajar (Menit)",
            min_value=15,
            max_value=120,
            value=st.session_state.user.get("max_block_minutes", 60),
            step=15,
            help="Menjaga fokus belajar tetap optimal dengan membatasi sesi pengerjaan maksimal 45-60 menit.",
        )
    with c_p2:
        st.write("")
        st.write("")
        jalankan = st.button("Rancang Jadwal dengan Auto-Planner", type="primary", use_container_width=True)

    if jalankan:
        if not st.session_state.get("free_slots"):
            st.warning("Slot waktu luang masih kosong. Isi slot waktu kosong dulu pada panel Tambah Slot Waktu Luang sebelum menjalankan Auto-Planner.")
            jalankan = False
        auth_state = st.session_state.get("auth")
        client = auth_state.get("client") if isinstance(auth_state, dict) else None
        if client is None:
            st.error("Silakan masuk terlebih dahulu untuk merancang jadwal.")
        else:
            with st.spinner("Menjalankan pratinjau penjadwalan dari server..."):
                try:
                    slot_dict = slot_ke_dict(st.session_state.free_slots)
                    resp = client.preview_jadwal(
                        st.session_state.selected_task_id, slot_dict, maks_blok
                    )
                except ValueError as err:
                    st.error(str(err))
                except SelarasAPIError as exc:
                    st.error(pesan_error_ramah(exc))
                else:
                    st.session_state.current_plan = rencana_api_ke_ui(resp)
                    st.session_state.current_plan_snapshot = {
                        "tugas_id": st.session_state.selected_task_id,
                        "slot": slot_dict,
                        "maks_blok_menit": maks_blok,
                    }

    # Buang rencana basi sebelum menampilkan hasil pratinjau
    try:
        slot_sekarang = slot_ke_dict(st.session_state.free_slots)
    except ValueError:
        slot_sekarang = None

    if not rencana_masih_berlaku(
        st.session_state.get("current_plan_snapshot"),
        st.session_state.selected_task_id,
        slot_sekarang,
        maks_blok,
    ):
        st.session_state.current_plan = None
        st.session_state.current_plan_snapshot = None

    # Tampilkan Hasil Penjadwalan
    if st.session_state.current_plan:
        plan = st.session_state.current_plan
        status = plan["status"]

        st.markdown("<br>", unsafe_allow_html=True)

        if status == "TERJADWAL":
            st.markdown(
                """
                <div class='editorial-card editorial-card-highlight' style='background: #F4F9F6;'>
                    <h4 style='color: #1B6122; margin-top: 0; margin-bottom: 0.35rem;'>Status: TERJADWAL &mdash; Jadwal Berhasil Dirancang</h4>
                    <p style='color: #38424D; font-size: 0.9rem; margin: 0;'>
                        Seluruh kebutuhan waktu tugas berhasil dialokasikan ke dalam jendela waktu luang dan memenuhi semua aturan constraint verifier.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif status == "WAKTU_TIDAK_CUKUP":
            selisih = plan["kecukupan"]["selisih"]
            st.markdown(
                f"""
                <div class='editorial-card editorial-card-warning' style='background: #FFFBF2;'>
                    <h4 style='color: #9C6300; margin-top: 0; margin-bottom: 0.35rem;'>Status: WAKTU TIDAK CUKUP</h4>
                    <p style='color: #38424D; font-size: 0.9rem; margin: 0;'>
                        Total waktu luang sebelum tenggat ({plan['menit_tersedia']} menit) kurang {abs(selisih)} menit dari kebutuhan tugas ({plan['estimasi_menit']} menit). 
                        Sesi belajar di bawah ini dialokasikan semaksimal mungkin sesuai slot yang tersedia.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif status == "GAGAL_VERIFIKASI":
            pelanggaran_list = plan["verifikasi"].get("pelanggaran", [])
            st.markdown(
                f"""
                <div class='editorial-card' style='border-left: 4px solid #A83228; background: #FDF6F5;'>
                    <h4 style='color: #A83228; margin-top: 0; margin-bottom: 0.35rem;'>Status: GAGAL VERIFIKASI</h4>
                    <p style='color: #38424D; font-size: 0.9rem; margin: 0;'>
                        Rencana jadwal melanggar aturan constraint: {aman_html(', '.join(pelanggaran_list))}.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        blok_list = plan.get("blok", [])
        if not blok_list:
            st.info("Tidak ada sesi yang dapat dijadwalkan pada slot waktu yang ada.")
        else:
            st.markdown(f"**Alokasi Blok Waktu Terjadwal ({len(blok_list)} Sesi Belajar):**")
            total_terjadwal = 0
            for i, (b_start, b_end) in enumerate(blok_list):
                b_dur = int((b_end - b_start).total_seconds() / 60)
                total_terjadwal += b_dur
                st.markdown(
                    f"""
                    <div class='editorial-card' style='padding: 0.95rem 1.25rem; margin-bottom: 0.5rem;'>
                        <div style='display: flex; justify-content: space-between; align-items: center;'>
                            <div>
                                <span class='academic-pill pill-tag'>Sesi {i + 1}</span>
                                <strong style='font-size: 0.95rem; color: #181D20; margin-left: 0.5rem;'>{b_start.strftime('%A, %d %B %Y')}</strong>
                            </div>
                            <span class='academic-pill pill-pending'>{b_dur} Menit</span>
                        </div>
                        <div style='font-size: 0.85rem; color: #58626E; margin-top: 0.35rem;'>
                            Waktu: <strong>{b_start.strftime('%H:%M')} &mdash; {b_end.strftime('%H:%M')} WIB</strong>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            st.caption(f"Total durasi sesi terjadwal: **{format_duration(total_terjadwal)}** ({total_terjadwal} menit).")

        verif = plan.get("verifikasi", {})
        with st.expander("Laporan Verifikasi Aturan (Schedule Verifier)"):
            st.write(f"- Status Valid: `{verif.get('valid')}`")
            pelanggaran = verif.get("pelanggaran", [])
            if not pelanggaran:
                st.write("- Seluruh constraint terpenuhi: durasi per blok tidak melebihi batas, tidak ada tumpang tindih, dan tidak melewati tenggat waktu.")
            else:
                st.write("- Pelanggaran yang terdeteksi:")
                for p in pelanggaran:
                    st.write(f"  * `{p}`")

        auth_state = st.session_state.get("auth")
        client = auth_state.get("client") if isinstance(auth_state, dict) else None
        if st.button(
            "Konfirmasi dan simpan jadwal",
            type="primary",
            disabled=not bisa_dikonfirmasi(plan),
        ):
            if client is None:
                st.error("Silakan masuk terlebih dahulu untuk menyimpan jadwal.")
            else:
                snap = st.session_state.current_plan_snapshot
                try:
                    client.konfirmasi_jadwal(
                        snap["tugas_id"], snap["slot"], snap["maks_blok_menit"]
                    )
                except SelarasAPIError as exc:
                    st.error(pesan_error_ramah(exc))
                else:
                    st.session_state.current_plan = None
                    st.session_state.current_plan_snapshot = None
                    try:
                        _sinkron_tugas_dari_api(client)
                    except SelarasAPIError as exc:
                        st.warning(
                            "Jadwal tersimpan, tetapi daftar tugas gagal dimuat ulang. "
                            + pesan_error_ramah(exc)
                        )
                    else:
                        st.success("Jadwal tersimpan.")
        st.caption("Jadwal dihitung ulang oleh server saat konfirmasi (RB-04).")


# ==========================================
# 7. STRATEGI BELAJAR (KNOWLEDGE BASE)
# ==========================================
def render_strategies():
    st.markdown("<div class='editorial-header-title'>Katalog Strategi Belajar (VARK)</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Basis pengetahuan 20 kartu panduan belajar mandiri untuk memperkaya cara menyerap materi perkuliahan.</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class='academic-notice'>
            <strong>Pedoman Penggunaan:</strong> Strategi yang disarankan berdasarkan preferensi dan konteks tugas. 
            Setiap mahasiswa bebas mengeksplorasi dan mengombinasikan strategi sesuai kenyamanan pribadi.
        </div>
        """,
        unsafe_allow_html=True,
    )

    if "favorite_strategies" not in st.session_state or not isinstance(st.session_state.favorite_strategies, list):
        st.session_state.favorite_strategies = []

    fav_set = set(st.session_state.favorite_strategies)
    cards = load_strategy_cards()
    user_dom = st.session_state.user.get("dominant_preference", "Visual")

    tab_labels = ["Semua", "Favorit", "Visual", "Aural/Auditory", "Read/Write", "Kinesthetic"]
    tabs = st.tabs(tab_labels)

    for tab_idx, (tab, label) in enumerate(zip(tabs, tab_labels)):
        with tab:
            if label == "Semua":
                filtered = cards
            elif label == "Favorit":
                filtered = [c for c in cards if c.get("id") in fav_set]
            else:
                filtered = [c for c in cards if label.lower() in c.get("modality", "").lower()]

            search_query = st.text_input(
                f"Cari strategi ({label})",
                placeholder="Ketik kata kunci nama strategi, mata kuliah, atau kata kunci...",
                key=f"search_input_{tab_idx}_{label}",
            )
            if search_query.strip():
                q = search_query.lower()
                filtered = [
                    c for c in filtered
                    if q in c.get("strategy_name", "").lower()
                    or q in c.get("description", "").lower()
                    or q in c.get("example_for_college_task", "").lower()
                ]

            if not filtered:
                if label == "Favorit" and not search_query.strip():
                    st.info("Belum ada strategi yang ditandai favorit. Klik tombol Favorit pada kartu strategi yang ingin disimpan.")
                else:
                    st.info("Tidak ada strategi yang sesuai dengan kata kunci pencarian.")
            else:
                for c in filtered:
                    cid = str(c.get("id", ""))
                    is_fav = cid in fav_set
                    is_dom = user_dom.lower() in c.get("modality", "").lower()
                    badge_pref = "<span class='academic-pill pill-selesai'>Sesuai Preferensi Aktif</span>" if is_dom else ""
                    btn_key = f"bookmark_{tab_idx}_{cid}"

                    fav_css = ""
                    if is_fav:
                        fav_css = f"""
                        <style>
                        .st-key-{btn_key} button,
                        div[data-testid="stButton"]:has(button[kind="secondary"]) .st-key-{btn_key} button,
                        div:has(> div > .st-key-{btn_key}) button {{
                            background-color: #16A34A !important;
                            background: #16A34A !important;
                            border-color: #15803D !important;
                            color: #FFFFFF !important;
                        }}
                        .st-key-{btn_key} button *,
                        div:has(> div > .st-key-{btn_key}) button * {{
                            color: #FFFFFF !important;
                        }}
                        .st-key-{btn_key} button:hover,
                        div:has(> div > .st-key-{btn_key}) button:hover {{
                            background-color: #15803D !important;
                            background: #15803D !important;
                            border-color: #166534 !important;
                            color: #FFFFFF !important;
                        }}
                        </style>
                        """

                    with st.container(border=True):
                        if fav_css:
                            st.markdown(fav_css, unsafe_allow_html=True)

                        col_head, col_btn = st.columns([0.82, 0.18], vertical_alignment="center")
                        with col_head:
                            st.markdown(
                                f"<div style='display: flex; align-items: center; flex-wrap: wrap; gap: 0.45rem;'>"
                                f"<span class='academic-pill pill-tag'>{aman_html(cid)} &bull; {aman_html(c.get('modality', ''))}</span>"
                                f"<span style='font-size: 1.15rem; font-weight: 700; color: #181D20;'>"
                                f"{aman_html(c.get('strategy_name', ''))}"
                                f"</span>"
                                f"{badge_pref}"
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                        with col_btn:
                            btn_label = "\u2605 Favorit" if is_fav else "\u2606 Favorit"
                            if st.button(
                                btn_label,
                                key=btn_key,
                                use_container_width=True,
                                help="Simpan atau hapus dari daftar strategi favorit",
                            ):
                                if is_fav:
                                    st.session_state.favorite_strategies = [
                                        x for x in st.session_state.favorite_strategies if x != cid
                                    ]
                                else:
                                    st.session_state.favorite_strategies.append(cid)
                                st.rerun()

                        st.markdown(
                            f"<p style='color: #58626E; font-size: 0.925rem; line-height: 1.6; margin: 0.45rem 0 0.75rem 0;'>"
                            f"{aman_html(c.get('description', ''))}"
                            f"</p>"
                            f"<div style='background: #F6F4EE; padding: 0.75rem 1rem; border-radius: 8px; font-size: 0.85rem; color: #38424D;'>"
                            f"<div><strong>Cocok untuk:</strong> {aman_html(c.get('suitable_for', '-'))}</div>"
                            f"<div style='margin-top: 0.25rem;'><strong>Contoh tugas:</strong> {aman_html(c.get('example_for_college_task', '-'))}</div>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )

                        with st.expander(f"Langkah Penerapan Praktis: {c.get('strategy_name', '')}"):
                            for idx, step in enumerate(c.get("how_to_apply", []), start=1):
                                st.write(f"{idx}. {step}")


# ==========================================
# 8. AI SELARAS (STUDY COMPANION)
# ==========================================
def render_ai_assistant():
    st.markdown("<div class='editorial-header-title'>AI Selaras</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Pendamping dialogis untuk memecah beban tugas kuliah, konsultasi kapasitas waktu, dan rekomendasi strategi belajar.</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class='academic-notice'>
            <strong>Antarmuka Studi Akademik:</strong> Asisten ini berfokus pada manajemen tugas dan perencanaan belajar. 
            Gunakan tombol pertanyaan cepat di bawah atau tulis pertanyaan spesifik seputar tugas perkuliahanmu.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Prompt Chips
    st.markdown("**Konsultasi Cepat:**")
    q1, q2 = st.columns(2)
    with q1:
        btn_q1 = st.button("Strategi pengerjaan tugas Makalah untuk Visual", use_container_width=True)
        btn_q2 = st.button("Solusi jika waktu sebelum deadline tidak cukup", use_container_width=True)
    with q2:
        btn_q3 = st.button("Cara memecah tugas besar ke dalam blok 60 menit", use_container_width=True)
        btn_q4 = st.button("Ringkasan beban tugas aktif minggu ini", use_container_width=True)

    prompt_selected = None
    if btn_q1:
        prompt_selected = "Strategi pengerjaan tugas Makalah untuk preferensi Visual"
    elif btn_q2:
        prompt_selected = "Solusi jika waktu sebelum deadline tidak cukup"
    elif btn_q3:
        prompt_selected = "Cara memecah tugas besar ke dalam blok 60 menit"
    elif btn_q4:
        prompt_selected = "Ringkasan beban tugas aktif minggu ini"

    # Riwayat Percakapan
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_query = st.chat_input("Tanyakan rencana tugas atau strategi belajarmu di sini...")
    effective_query = user_query or prompt_selected

    if effective_query:
        st.session_state.chat_history.append({"role": "user", "content": effective_query})
        with st.chat_message("user"):
            st.markdown(effective_query)

        user = st.session_state.user
        dom_raw = str(user.get("dominant_preference") or "Visual").strip()
        bagian_dom = [b.strip() for b in dom_raw.split("&") if b.strip()]
        dom = "Multi Modal" if len(bagian_dom) >= 3 else dom_raw
        active_tasks = [t for t in st.session_state.tasks if t.get("status") != "Selesai"]
        query_low = effective_query.lower()

        if "makalah" in query_low:
            resp = (
                f"Untuk tugas berjenis **Makalah**, menit dasar komputasinya adalah **{MENIT_DASAR.get('makalah', 240)} menit** dasar. "
                f"Berdasarkan preferensi **{dom}** Anda:\n\n"
                f"- **V01 (Mind Mapping):** Susun kerangka bab dan subbab dalam bentuk peta bercabang terlebih dahulu.\n"
                f"- **V05 (Color Coding):** Gunakan penanda warna berbeda untuk membedakan kutipan teori, analisis data, dan kesimpulan.\n\n"
                f"Sangat disarankan membagi pengerjaan makalah menjadi beberapa sesi berdurasi maksimal **{user.get('max_block_minutes', 60)} menit** "
                f"melalui menu **Rencana** agar penulisan tetap fokus dan tidak jenuh."
            )
        elif "kurang" in query_low or "deadline" in query_low or "waktu" in query_low and "solusi" in query_low:
            resp = (
                "Ketika kapasitas waktu sebelum tenggat tidak mencukupi (`WAKTU_TIDAK_CUKUP`), berikut langkah penyesuaian yang dapat dilakukan:\n\n"
                "1. **Buka Jendela Waktu Tambahan:** Tambahkan slot luang baru pada menu **Rencana** pada hari menjelang tenggat.\n"
                "2. **Pengerjaan Parsial Prioritas:** Kerjakan blok-blok sesi yang telah berhasil dialokasikan semampunya untuk menuntaskan bagian substansi pokok.\n"
                "3. **Tinjau Bobot Tugas:** Periksa apakah lingkup bahasan tugas dapat disederhanakan tanpa mengurangi esensi tugas."
            )
        elif "memecah" in query_low or "blok" in query_low:
            resp = (
                f"Memecah tugas ke dalam blok berdurasi **{user.get('max_block_minutes', 60)} menit** merupakan prinsip kerja modul `schedule_blocks` di backend kami:\n\n"
                "- **Sesi 1 (Menit 0-60):** Penentuan topik, pengumpulan literatur, dan penyusunan kerangka.\n"
                "- **Sesi 2 (Menit 60-120):** Penulisan konten utama atau pengolahan data praktikum.\n"
                "- **Sesi 3 (Menit 120-dst):** Penulisan kesimpulan, formatting, dan verifikasi akhir.\n\n"
                "Di antara setiap blok, sisipkan jeda istirahat 5-10 menit untuk menjaga ketajaman konsentrasi."
            )
        elif "beban" in query_low or "ringkasan" in query_low:
            tot_mnt = sum(t.get("estimasi_menit", 0) for t in active_tasks)
            t_lines = "\n".join([f"- **{aman_html(t['nama'])}** ({aman_html(t['matkul'])}): {format_duration(t['estimasi_menit'])}" for t in active_tasks])
            resp = (
                f"Saat ini kamu memiliki **{len(active_tasks)} tugas aktif** dengan total estimasi durasi **{format_duration(tot_mnt)}**:\n\n"
                f"{t_lines}\n\n"
                f"Tugas terdekat dapat langsung kamu jadwalkan secara otomatis melalui halaman **Rencana**."
            )
        else:
            resp = (
                f"Saya siap mendampingi pengelolaan tugas kuliahmu. "
                f"Berdasarkan preferensi **{dom}** dan {len(active_tasks)} tugas aktifmu saat ini, "
                f"kamu dapat berkonsultasi mengenai strategi tugas tertentu, memeriksa estimasi menit, atau menyusun jadwal sesi belajar di halaman **Rencana**."
            )

        st.session_state.chat_history.append({"role": "assistant", "content": resp})
        with st.chat_message("assistant"):
            st.markdown(resp)


# ==========================================
# 9. PROFIL MAHASISWA & PENGATURAN
# ==========================================
def render_profile():
    st.markdown("<div class='editorial-header-title'>Profil & Konfigurasi Akademik</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Informasi identitas mahasiswa, riwayat preferensi belajar, dan konfigurasi penjadwalan.</div>",
        unsafe_allow_html=True,
    )

    user = st.session_state.user
    tasks = st.session_state.tasks

    if st.session_state.pop("_profil_tersimpan", False):
        st.success("Profil dan pengaturan berhasil diperbarui.")
        st.toast("Perubahan profil tersimpan!", icon="\u2705")

    col_p1, col_p2 = st.columns([1.2, 1.0])

    with col_p1:
        st.markdown(
            """
            <div class='editorial-card' style='margin-bottom: 0.75rem;'>
                <h4 style='color: #181D20; margin: 0;'>Data Identitas Mahasiswa</h4>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.form("form_edit_profil"):
            p_nama = st.text_input("Nama Lengkap", value=user.get("name", "Mahasiswa"))
            p_prodi = st.text_input("Program Studi", value=str(user.get("study_program") or ""), placeholder="Contoh: Teknik Informatika")
            try:
                sem_awal = max(1, min(14, int(user.get("semester", 5))))
            except (TypeError, ValueError):
                sem_awal = 5
            p_sem = st.number_input("Semester Aktif", min_value=1, max_value=14, value=sem_awal)

            st.markdown("<hr style='border: none; border-top: 1px solid #EAE7DF; margin: 1rem 0;'>", unsafe_allow_html=True)
            st.markdown("**Konfigurasi Default Penjadwalan**")
            from datetime import date as _date

            sekarang_p = datetime.now()
            default_mulai_p = _date(sekarang_p.year, 9, 14) if sekarang_p.month >= 8 else _date(sekarang_p.year, 2, 16)
            mulai_tersimpan = user.get("semester_start")
            try:
                nilai_mulai = _date.fromisoformat(mulai_tersimpan) if isinstance(mulai_tersimpan, str) else default_mulai_p
            except ValueError:
                nilai_mulai = default_mulai_p
            p_mulai_sem = st.date_input("Tanggal Mulai Perkuliahan Semester Ini", value=nilai_mulai)

            p_blok = st.slider(
                "Default Durasi Maksimal per Blok Belajar (Menit)",
                min_value=15,
                max_value=120,
                value=user.get("max_block_minutes", 60),
                step=15,
            )

            submit_p = st.form_submit_button("Simpan Perubahan Profil", type="primary")
            if submit_p:
                nama_bersih = (p_nama or "").strip()
                if not nama_bersih:
                    st.error("Nama lengkap tidak boleh kosong.")
                else:
                    from apps.ui.helpers import petakan_skor_vark

                    client = _ambil_client_aktif()
                    auth = st.session_state.get("auth")
                    berhasil = True
                    if client is not None and isinstance(auth, dict) and auth.get("user_id"):
                        try:
                            skor_ui = user.get(
                                "vark_scores",
                                {"Visual": 0, "Aural": 0, "Read/Write": 0, "Kinesthetic": 0},
                            )
                            skor_server = petakan_skor_vark(skor_ui)
                            client.ubah_profil(
                                auth["user_id"],
                                nama_bersih,
                                skor_server,
                                program_studi=(p_prodi or "Informatika").strip(),
                                semester=int(p_sem),
                                tanggal_mulai_semester=p_mulai_sem.isoformat(),
                                durasi_blok_maks=int(p_blok),
                            )
                            auth["nama"] = nama_bersih
                        except (SelarasAPIError, ValueError) as e:
                            berhasil = False
                            st.error(pesan_error_ramah(e) if isinstance(e, SelarasAPIError) else str(e))
                    if berhasil:
                        user["name"] = nama_bersih
                        user["study_program"] = p_prodi
                        user["semester"] = int(p_sem)
                        user["semester_start"] = p_mulai_sem.isoformat()
                        user["max_block_minutes"] = int(p_blok)
                        st.session_state["_profil_tersimpan"] = True
                        st.rerun()

    with col_p2:
        dom_raw = str(user.get("dominant_preference") or "Visual").strip()
        bagian_dom = [b.strip() for b in dom_raw.split("&") if b.strip()]
        scores = user.get("vark_scores", {"Visual": 0, "Aural": 0, "Read/Write": 0, "Kinesthetic": 0})
        _vals_p2 = []
        if isinstance(scores, dict) and scores:
            for _v in scores.values():
                try:
                    _vals_p2.append(float(_v or 0.0))
                except (TypeError, ValueError):
                    _vals_p2.append(0.0)
        _is_mm_p2 = False
        if _vals_p2 and max(_vals_p2) > 0:
            _urut_p2 = sorted(_vals_p2, reverse=True)
            if len(set(_vals_p2)) == 1 or (_urut_p2[0] - (_urut_p2[1] if len(_urut_p2) > 1 else 0.0)) < 2.0:
                _is_mm_p2 = True
        dom = "Multi Modal" if (len(bagian_dom) >= 3 or "multi" in dom_raw.lower() or _is_mm_p2) else dom_raw
        st.markdown(
            f"""
            <div class='editorial-card editorial-card-highlight'>
                <div style='font-size: 0.75rem; text-transform: uppercase; font-weight: 700; color: #18524B; letter-spacing: 0.06em;'>
                    Status Preferensi Belajar (VARK)
                </div>
                <div style='font-size: 1.45rem; font-weight: 700; color: #181D20; margin: 0.25rem 0;'>
                    {dom}
                </div>
                <div style='font-size: 0.85rem; color: #58626E; margin-bottom: 0.85rem;'>
                    Visual: {scores.get('Visual', 0)} &bull; 
                    Aural: {scores.get('Aural', 0)} &bull; 
                    Read/Write: {scores.get('Read/Write', 0)} &bull; 
                    Kinestetik: {scores.get('Kinesthetic', 0)}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("Ulangi Tes Preferensi Belajar", use_container_width=True):
            st.session_state.current_page = "Tes Preferensi"
            st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class='editorial-card'>
                <h4 style='color: #181D20; margin-top: 0; margin-bottom: 0.5rem;'>Statistik Akademik</h4>
                <div style='font-size: 0.875rem; color: #58626E; line-height: 1.6;'>
                    &bull; Total tugas tercatat: <strong>{len(tasks)} tugas</strong><br>
                    &bull; Tugas selesai: <strong>{len([t for t in tasks if t.get('status') == 'Selesai'])} tugas</strong><br>
                    &bull; Tugas aktif: <strong>{len([t for t in tasks if t.get('status') != 'Selesai'])} tugas</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ==========================================
# 10. REFLEKSI MINGGUAN
# ==========================================

# ==========================================
# 10. REFLEKSI MINGGUAN
# ==========================================

def render_reflection():
    from apps.ui.reflection_store import add_reflection, delete_reflection_at, load_reflections

    if "reflections" not in st.session_state or not isinstance(st.session_state.reflections, list):
        st.session_state.reflections = load_reflections()

    st.markdown("<div class='editorial-header-title'>Refleksi Belajar Mingguan</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='editorial-header-sub'>Evaluasi ritme belajar mandiri, efektivitas strategi studi, dan rencana penyesuaian pekan berikutnya.</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div class='academic-notice'><strong>Proses Metakognitif:</strong> Refleksi berkala membantu mahasiswa membangun kesadaran ritme belajar mandiri dan memvalidasi apakah estimasi waktu serta strategi yang dicoba benar-benar membantu tugas perkuliahan.</div>",
        unsafe_allow_html=True,
    )

    col_form, col_hist = st.columns([1.2, 1.0])

    with col_form:
        st.markdown("<div style='font-size: 1.1rem; font-weight: 700; color: #181D20; margin-bottom: 0.5rem;'>Catat Jurnal Refleksi Baru</div>", unsafe_allow_html=True)
        cards = load_strategy_cards()
        strategy_options = [f"{c['id']} - {c['strategy_name']}" for c in cards]
        _user_ref = st.session_state.get("user") or {}
        _dom_ref = str(_user_ref.get("dominant_preference") or "").strip()
        _vark_ref = _user_ref.get("vark_scores") or {}
        _low_dom = _dom_ref.lower()
        _peta_mod = {
            "visual": "visual",
            "aural": "aural",
            "read/write": "read/write",
            "read_write": "read/write",
            "kinesthetic": "kinesthetic",
            "kinestetik": "kinesthetic",
        }
        _target_mod = None
        if not any(t in _low_dom for t in ["multi", "fleksibel", "flexible", "&", "/"]):
            if isinstance(_vark_ref, dict) and _vark_ref:
                _bersih = {}
                for _k, _v in _vark_ref.items():
                    _mk = _peta_mod.get(str(_k).strip().lower())
                    if _mk:
                        try:
                            _bersih[_mk] = float(_v or 0.0)
                        except (TypeError, ValueError):
                            _bersih[_mk] = 0.0
                if _bersih:
                    _urut = sorted(_bersih.items(), key=lambda x: x[1], reverse=True)
                    _top_m, _top_v = _urut[0]
                    _sec_v = _urut[1][1] if len(_urut) > 1 else 0.0
                    if _top_v > 0 and (_top_v - _sec_v) >= 2.0:
                        _target_mod = _top_m
            if _target_mod is None:
                _target_mod = _peta_mod.get(_low_dom)
        if _target_mod is not None:
            _opsi_terfilter = [
                f"{c['id']} - {c['strategy_name']}"
                for c in cards
                if _peta_mod.get(str(c.get("modality", "")).strip().lower()) == _target_mod
            ]
            if _opsi_terfilter:
                strategy_options = _opsi_terfilter

        with st.form("form_refleksi_editorial"):
            r_strat = st.selectbox("1. Strategi apa yang paling membantu minggu ini?", options=strategy_options)
            r_kendala = st.text_area(
                "2. Apa yang paling sulit atau menjadi hambatan belajar?",
                placeholder="Contoh: Kesulitan mengatur konsentrasi di sesi sore hari, atau literatur yang sulit dipahami...",
            )
            r_perbaikan = st.text_area(
                "3. Apa yang ingin diperbaiki atau disesuaikan minggu depan?",
                placeholder="Contoh: Membagi tugas makalah menjadi blok 45 menit dan mulai mencicil 3 hari lebih awal...",
            )
            r_skor = st.slider("Tingkat Kepuasan Ritme Belajar Pekan Ini (1 = Sangat Burnout, 5 = Sangat Seimbang)", 1, 5, 4)

            submit_r = st.form_submit_button("Simpan Refleksi Mingguan", type="primary")
            if submit_r:
                new_ref = {
                    "strategi_terbantu": r_strat,
                    "kendala": r_kendala.strip(),
                    "perbaikan": r_perbaikan.strip(),
                    "skor_kepuasan": int(r_skor),
                }
                st.session_state.reflections = add_reflection(new_ref, st.session_state.get("reflections"))
                st.success("Refleksi mingguan berhasil disimpan.")
                st.rerun()

    with col_hist:
        st.markdown("<div style='font-size: 1.1rem; font-weight: 700; color: #181D20; margin-bottom: 0.5rem;'>Riwayat Jurnal Refleksi</div>", unsafe_allow_html=True)
        reflections = st.session_state.get("reflections") or load_reflections()
        if not reflections:
            st.info("Belum ada catatan refleksi tersimpan.")
        else:
            for _r_idx, r in enumerate(list(reflections)):
                _tgl = aman_html(str(r.get('tanggal', 'Catatan')))
                _skor = aman_html(str(r.get('skor_kepuasan', 4)))
                _strat = aman_html(str(r.get('strategi_terbantu', '-')))
                _kend = aman_html(str(r.get('hambatan', '-')))
                _renc = aman_html(str(r.get('perbaikan', '-')))
                _card_html = (
                    "<div class='editorial-card' style='margin-bottom: 0.55rem;'>"
                    "<div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.4rem;'>"
                    f"<strong style='color: #181D20; font-size: 0.95rem;'>{_tgl}</strong>"
                    f"<span class='academic-pill pill-selesai'>Skor: {_skor}/5</span>"
                    "</div>"
                    f"<div style='font-size: 0.85rem; color: #18524B; font-weight: 600; margin-bottom: 0.35rem;'>Strategi: {_strat}</div>"
                    "<div style='font-size: 0.825rem; color: #58626E; line-height: 1.5;'>"
                    f"<strong>Kendala:</strong> {_kend}<br>"
                    f"<strong>Rencana:</strong> {_renc}"
                    "</div>"
                    "</div>"
                )
                st.markdown(_card_html, unsafe_allow_html=True)
                if st.button("Hapus Catatan", key=f"hapus_refleksi_{_r_idx}"):
                    st.session_state.reflections = delete_reflection_at(_r_idx, st.session_state.get("reflections"))
                    st.rerun()
