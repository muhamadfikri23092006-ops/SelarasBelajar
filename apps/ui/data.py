from datetime import datetime, timedelta
import json
from pathlib import Path
import streamlit as st
from apps.ui.helpers import buat_slot_default


def get_knowledge_path() -> Path:
    """Mencari lokasi strategy_cards.json secara dinamis dan aman."""
    candidates = [
        Path(__file__).resolve().parent.parent / "knowledge" / "strategy_cards.json",
        Path("knowledge/strategy_cards.json"),
        Path("SelarasBelajar-main/knowledge/strategy_cards.json"),
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


@st.cache_data
def load_strategy_cards() -> list[dict]:
    """Membaca knowledge/strategy_cards.json secara READ-ONLY."""
    path = get_knowledge_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        st.error(f"Gagal memuat kartu strategi dari {path}: {e}")
        return []


def format_duration(minutes: int) -> str:
    """Format menit menjadi jam dan menit yang ramah dibaca."""
    if minutes <= 0:
        return "0 menit"
    hours = minutes // 60
    remaining_minutes = minutes % 60
    if hours > 0 and remaining_minutes > 0:
        return f"{hours} jam {remaining_minutes} mnt"
    elif hours > 0:
        return f"{hours} jam"
    else:
        return f"{remaining_minutes} mnt"


def get_time_greeting() -> str:
    """Menghasilkan sapaan waktu sesuai jam lokal."""
    hour = datetime.now().hour
    if 4 <= hour < 11:
        return "Selamat Pagi"
    elif 11 <= hour < 15:
        return "Selamat Siang"
    elif 15 <= hour < 18:
        return "Selamat Sore"
    else:
        return "Selamat Malam"


def format_date_id(dt: datetime) -> str:
    """Format tanggal ke bahasa Indonesia ramah dibaca."""
    days = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
    months = [
        "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember"
    ]
    day_name = days[dt.weekday()]
    month_name = months[dt.month - 1]
    return f"{day_name}, {dt.day} {month_name} {dt.year}"


def format_datetime_short(dt: datetime) -> str:
    """Format tanggal dan jam ringkas."""
    months_short = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agt", "Sep", "Okt", "Nov", "Des"]
    return f"{dt.day} {months_short[dt.month - 1]} &bull; {dt.strftime('%H:%M')} WIB"


VARK_QUESTIONS = [
    {
        "id": 1,
        "question": "Ketika dosen memaparkan konsep teori baru yang abstrak di kelas, cara apa yang paling cepat membantumu menangkap alur logikanya?",
        "options": [
            ("Diagram skematis, bagan keterhubungan konsep, atau visual slide di proyektor.", "Visual"),
            ("Mendengarkan elaborasi lisan dosen, analogi verbal, serta sesi tanya-jawab kelas.", "Aural"),
            ("Membaca buku teks referensi, diktat resmi, atau handout catatan terstruktur.", "Read/Write"),
            ("Mencoba latihan soal konkret, studi kasus terapan, atau simulasi mandiri.", "Kinesthetic"),
        ],
    },
    {
        "id": 2,
        "question": "Saat sedang mempersiapkan diri menghadapi Ujian Tengah Semester (UTS), strategi belajar apa yang membuatmu paling siap?",
        "options": [
            ("Membuat ringkasan visual dengan peta pikiran (mind map) atau bagan komparasi berwarna.", "Visual"),
            ("Membahas materi bersama teman kelompok atau mengajar ulang topik kepada orang lain secara lisan.", "Aural"),
            ("Membaca kembali catatan kuliah dan menuliskan ulang poin-poin kunci dalam bentuk daftar.", "Read/Write"),
            ("Mengerjakan bank soal tahun-tahun sebelumnya dan mempraktikkan langkah pemecahan secara riil.", "Kinesthetic"),
        ],
    },
    {
        "id": 3,
        "question": "Ketika kamu mengerjakan tugas praktikum atau proyek pemrograman dan mengalami error/stuck, apa langkah pertamamu?",
        "options": [
            ("Menelusuri diagram arsitektur alur data atau menganalisis grafik visual pemanggilan modul.", "Visual"),
            ("Mengonsultasikan kendala tersebut dengan asisten praktikum atau berdiskusi dengan rekan setim.", "Aural"),
            ("Membaca dokumentasi teknis resmi (API docs), spesifikasi sistem, atau manual referensi.", "Read/Write"),
            ("Melakukan uji coba langsung (trial and error) dengan mengganti parameter secara terukur.", "Kinesthetic"),
        ],
    },
    {
        "id": 4,
        "question": "Jika kamu ditugaskan menyampaikan presentasi tugas akhir kelompok, format pendukung presentasi mana yang paling kamu sukai?",
        "options": [
            ("Slide presentasi dengan infografis terstruktur, tata letak visual bersih, dan minim paragraf.", "Visual"),
            ("Penyampaian lisan yang lugas dengan banyak ruang untuk tanya jawab dan diskusi interaktif.", "Aural"),
            ("Makalah naskah lengkap atau executive summary tertulis yang dibagikan kepada audiens.", "Read/Write"),
            ("Demonstrasi langsung prototipe fungsional atau simulasi perangkat secara live di hadapan audiens.", "Kinesthetic"),
        ],
    },
    {
        "id": 5,
        "question": "Saat kamu diminta menelaah jurnal ilmiah untuk tinjauan pustaka makalah, dari mana kamu mulai mencerna isinya?",
        "options": [
            ("Mencermati diagram model konseptual, gambar grafik hasil eksperimen, dan visualisasi data.", "Visual"),
            ("Mendengarkan rekaman bedah jurnal/webinar atau berdiskusi dengan kolega penelitian.", "Aural"),
            ("Membaca abstrak, pendahuluan, metodologi teks, dan membuat anotasi di margin halaman.", "Read/Write"),
            ("Menguji formula atau metode penelitian tersebut langsung ke dalam spreadsheet atau prototipe kode.", "Kinesthetic"),
        ],
    },
    {
        "id": 6,
        "question": "Dalam pengerjaan tugas proyek tim, kontribusi mana yang terasa paling sesuai dengan ritme kerjamu?",
        "options": [
            ("Merancang skema visual sistem, presentasi pitch desk, atau diagram arsitektur proyek.", "Visual"),
            ("Mengkoordinasikan ide, memoderasi rapat sinkronisasi, dan merumuskan konsensus tim.", "Aural"),
            ("Menyusun laporan akhir tertulis, merapikan kaidah bahasa ilmiah, dan menyusun sitasi.", "Read/Write"),
            ("Membangun prototipe kerja, menangani aspek operasional teknis, dan menguji kelayakan.", "Kinesthetic"),
        ],
    },
    {
        "id": 7,
        "question": "Ketika kamu mengingat kembali materi kuliah dari minggu sebelumnya, memori apa yang paling kuat bertahan?",
        "options": [
            ("Tata letak halaman slide, coretan bagan di papan tulis, atau grafik yang ditampilkan dosen.", "Visual"),
            ("Kalimat penekanan dosen, intonasi suara saat menjelaskan poin krusial, atau diskusi kelas.", "Aural"),
            ("Daftar istilah penting, kutipan definisi tertulis, dan catatan terstruktur yang kamu tulis.", "Read/Write"),
            ("Aktivitas praktik di laboratorium, gerakan saat demo materi, atau eksperimen langsung.", "Kinesthetic"),
        ],
    },
    {
        "id": 8,
        "question": "Bagaimana lingkungan belajar ideal yang paling membantumu fokus saat menyelesaikan tugas berbobot tinggi?",
        "options": [
            ("Ruang rapi dengan papan tulis kecil atau monitor sekunder untuk memetakan alur kerja secara visual.", "Visual"),
            ("Ruang dengan latar suara tenang atau memungkinkan berbisik menjelaskan materi kepada diri sendiri.", "Aural"),
            ("Meja hening dengan buku referensi, binder catatan rapi, dan minim distraksi visual.", "Read/Write"),
            ("Ruang yang memungkinkan bergerak santai di sela waktu belajar atau berdiri sejenak untuk memikirkan solusi.", "Kinesthetic"),
        ],
    },
]


def calculate_vark_scores(
    answers: dict[int, str | list[str] | tuple[str, ...] | set[str]],
) -> tuple[dict[str, int], str]:
    """
    Menghitung skor distribusi VARK berdasarkan jawaban pengguna (tunggal atau banyak opsi per soal).
    Mengembalikan: (dict_skor, modalitas_dominan)
    """
    scores = {"Visual": 0, "Aural": 0, "Read/Write": 0, "Kinesthetic": 0}
    for _, picked in answers.items():
        if isinstance(picked, str):
            modalities = [picked]
        elif isinstance(picked, (list, tuple, set)):
            modalities = list(picked)
        else:
            modalities = []
        for modality in modalities:
            if modality in scores:
                scores[modality] += 1

    dominant = max(scores, key=lambda k: scores[k])
    return scores, dominant

CONTOH_PROFIL_UJI = {
    "name": "Intan Permata Sari",
    "study_program": "Teknik Informatika",
    "semester": "Semester 5",
    "vark_scores": {"Visual": 5, "Aural": 3, "Read/Write": 4, "Kinesthetic": 2},
    "dominant_preference": "Visual",
    "max_block_minutes": 60,
    "has_tested": True,
}


def profil_tamu_default() -> dict:
    """Profil bawaan saat pengguna belum login (mode Tamu)."""
    return {
        "name": "Tamu",
        "study_program": "",
        "semester": "",
        "vark_scores": {"Visual": 0, "Aural": 0, "Read/Write": 0, "Kinesthetic": 0},
        "dominant_preference": "Belum Dites",
        "max_block_minutes": 60,
        "has_tested": False,
    }

def init_session_state():
    """Inisialisasi seluruh st.session_state yang dibutuhkan UI."""
    now = datetime.now()

    # 1. State Profil Mahasiswa (default Tamu sebelum login)
    if "user" not in st.session_state:
        st.session_state.user = profil_tamu_default()

    # 1b. State Autentikasi API
    if "auth" not in st.session_state:
        st.session_state.auth = None

    if "token_tampil" not in st.session_state:
        st.session_state.token_tampil = None

    if "token_disimpan" not in st.session_state:
        st.session_state.token_disimpan = False

    # 2. State Navigasi
    if "current_page" not in st.session_state:
        st.session_state.current_page = "Landing"

    # 3. State Tugas (Data Awal Realistis Akademik)
    # Slot waktu luang persisten
    if "free_slots" not in st.session_state:
        st.session_state.free_slots = muat_slot_tersimpan()

    if "tasks" not in st.session_state:
        st.session_state.tasks = []

def _path_slot_tersimpan() -> Path:
    """Lokasi file lokal untuk menyimpan jendela slot waktu luang agar persisten."""
    kandidat = [
        Path(__file__).resolve().parents[2] / "data" / "free_slots.json",
        Path("data/free_slots.json"),
    ]
    for p in kandidat:
        if p.parent.exists():
            return p
    return kandidat[0]


def muat_slot_tersimpan() -> list[tuple[datetime, datetime]]:
    """Memuat slot waktu luang dari data/free_slots.json jika tersedia."""
    path = _path_slot_tersimpan()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(raw, list):
        return []
    hasil: list[tuple[datetime, datetime]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        mulai_raw = item.get("mulai")
        selesai_raw = item.get("selesai")
        if not mulai_raw or not selesai_raw:
            continue
        try:
            dt_mulai = datetime.fromisoformat(str(mulai_raw))
            dt_selesai = datetime.fromisoformat(str(selesai_raw))
        except ValueError:
            continue
        if dt_selesai > dt_mulai:
            hasil.append((dt_mulai, dt_selesai))
    return hasil


def simpan_slot_tersimpan(slots: list[tuple[datetime, datetime]]) -> None:
    """Menyimpan daftar tuple slot (mulai, selesai) ke data/free_slots.json."""
    path = _path_slot_tersimpan()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [
        {"mulai": mulai.isoformat(), "selesai": selesai.isoformat()}
        for mulai, selesai in slots
        if isinstance(mulai, datetime) and isinstance(selesai, datetime) and selesai > mulai
    ]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
