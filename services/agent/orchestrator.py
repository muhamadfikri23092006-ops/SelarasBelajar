from __future__ import annotations

from datetime import datetime
from typing import Any

from services.agent.guardrails import periksa_penjelasan
from services.agent.planner import plan_task
from services.llm.adapter import LLMClient, LLMError
from services.agent.strategy_ranker import rank_strategies_ml
from services.rag.retrieval import retrieve

_SISTEM_PROMPT = (
    "Kamu adalah asisten perencanaan belajar. Tugasmu hanya menjelaskan rencana "
    "belajar dan strategi belajar yang sudah ditentukan sistem dalam bahasa Indonesia "
    "yang ringkas, jelas, dan memotivasi. Jangan menghitung ulang durasi dan jangan "
    "menyebut atau menebak jam tertentu."
)


def _ambil_kekurangan_menit(rencana: dict[str, Any]) -> int:
    """Mengambil nilai kekurangan menit secara aman dari dictionary kecukupan."""
    kecukupan = rencana.get("kecukupan", {})
    for kunci in ("kekurangan", "kurang_menit", "kekurangan_menit"):
        if kunci in kecukupan:
            return int(kecukupan[kunci])

    estimasi = int(rencana.get("estimasi_menit", 0))
    tersedia = int(rencana.get("menit_tersedia", 0))
    return max(0, estimasi - tersedia)


def buat_penjelasan_templat(
    rencana: dict[str, Any],
    kartu: list[dict[str, Any]],
) -> str:
    """Menyusun penjelasan deterministik untuk ketiga status rencana (juga dipakai sebagai fallback)."""
    status = rencana["status"]
    estimasi = rencana["estimasi_menit"]
    blok = rencana.get("blok", [])
    daftar_judul = ", ".join(item["judul"] for item in kartu) if kartu else "-"

    if status == "TERJADWAL":
        total_menit_blok = sum(
            int((selesai - mulai).total_seconds() // 60) for mulai, selesai in blok
        )
        return (
            f"Tugas berhasil dijadwalkan (status: {status}) dengan estimasi waktu "
            f"{estimasi} menit yang terbagi ke dalam {len(blok)} blok belajar "
            f"(total {total_menit_blok} menit). Strategi belajar yang disarankan: "
            f"{daftar_judul}."
        )

    if status == "WAKTU_TIDAK_CUKUP":
        kekurangan = _ambil_kekurangan_menit(rencana)
        tersedia = rencana.get("menit_tersedia", 0)
        return (
            f"Waktu kosong yang tersedia belum mencukupi untuk menyelesaikan tugas "
            f"(status: {status}). Dibutuhkan {estimasi} menit, tersedia {tersedia} menit, "
            f"sehingga masih kekurangan {kekurangan} menit sebelum tenggat. "
            f"Tambahkan slot kosong minimal {kekurangan} menit."
        )

    if status == "GAGAL_VERIFIKASI":
        pelanggaran = rencana.get("verifikasi", {}).get("pelanggaran", [])
        detail_pelanggaran = (
            "; ".join(pelanggaran)
            if pelanggaran
            else "jadwal hasil penyusunan tidak memenuhi aturan verifikasi."
        )
        return (
            f"Jadwal tidak dapat disahkan karena gagal melewati tahap verifikasi "
            f"(status: {status}). Rincian: {detail_pelanggaran}"
        )

    return f"Status perencanaan tugas: {status} (estimasi {estimasi} menit)."


def _bangun_prompt_pengguna(
    *,
    jenis: str,
    rencana: dict[str, Any],
    kartu: list[dict[str, Any]],
) -> str:
    """Menyusun prompt pengguna yang hanya memuat fakta aman (tanpa identitas maupun jam)."""
    blok = rencana.get("blok", [])
    jumlah_blok = len(blok)
    total_menit_blok = sum(
        int((selesai - mulai).total_seconds() // 60) for mulai, selesai in blok
    )

    baris_kartu: list[str] = []
    for idx, item in enumerate(kartu, start=1):
        langkah_teks = "; ".join(item.get("langkah", []))
        baris_kartu.append(f"{idx}. {item['judul']} — Langkah: {langkah_teks}")

    bagian_kartu = (
        "\n".join(baris_kartu) if baris_kartu else "- Tidak ada kartu strategi."
    )

    return (
        f"Jenis tugas: {jenis}\n"
        f"Status rencana: {rencana['status']}\n"
        f"Estimasi durasi: {rencana['estimasi_menit']} menit\n"
        f"Ringkasan jadwal: {jumlah_blok} blok belajar, total {total_menit_blok} menit\n"
        f"Strategi belajar terpilih:\n{bagian_kartu}\n\n"
        "Jelaskan rencana belajar ini dan cara menerapkan strategi di atas secara singkat."
    )


def _muat_refleksi_aman() -> list[dict[str, Any]]:
    import json
    from pathlib import Path as _Path

    jalur = _Path("data/reflections_history.json")
    if not jalur.exists():
        return []
    try:
        data = json.loads(jalur.read_text(encoding="utf-8"))
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []
    except Exception:
        return []





def _muat_refleksi_aman() -> list[dict[str, Any]]:
    import json
    from pathlib import Path as _Path

    jalur = _Path("data/reflections_history.json")
    if not jalur.exists():
        return []
    try:
        data = json.loads(jalur.read_text(encoding="utf-8"))
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []
    except Exception:
        return []


def _infer_dominant_preference(skor_vark: dict[str, int | float] | None) -> str:
    if not isinstance(skor_vark, dict) or not skor_vark:
        return "Visual"
    mapping = {
        "visual": "Visual",
        "aural": "Aural",
        "read_write": "Read/Write",
        "kinestetik": "Kinesthetic",
    }
    maks_val = max(float(v) for v in skor_vark.values())
    top = [mapping.get(str(k).lower(), str(k)) for k, v in skor_vark.items() if float(v) == maks_val]
    return " & ".join(top) if top else "Visual"







def _terapkan_prioritas_refleksi(
    kartu_awal: list[dict[str, Any]],
    *,
    skor_vark: dict[str, int | float] | None,
    jenis: str | None,
    k: int,
    kartu_masukan: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    import json
    from pathlib import Path as _Path

    if not kartu_awal:
        return []

    petakan_vark = {
        "visual": "visual",
        "aural": "aural",
        "read_write": "read_write",
        "read/write": "read_write",
        "kinestetik": "kinestetik",
        "kinesthetic": "kinestetik",
    }

    skor_bersih: dict[str, float] = {}
    if isinstance(skor_vark, dict) and skor_vark:
        for kunci, nilai in skor_vark.items():
            mod_key = petakan_vark.get(str(kunci).strip().lower())
            if mod_key:
                try:
                    skor_bersih[mod_key] = float(nilai or 0.0)
                except (TypeError, ValueError):
                    skor_bersih[mod_key] = 0.0

    dominan_vark: str | None = None
    is_multimodal = False
    if skor_bersih:
        terurut_vark = sorted(skor_bersih.items(), key=lambda pair: pair[1], reverse=True)
        top_mod, top_val = terurut_vark[0]
        second_val = terurut_vark[1][1] if len(terurut_vark) > 1 else 0.0
        if top_val > 0 and (top_val - second_val) >= 2.0:
            dominan_vark = top_mod
        elif top_val > 0:
            is_multimodal = True

    repo_root = _Path(__file__).resolve().parents[2]
    jalur = next(
        (jp for jp in [_Path("data/reflections_history.json"), repo_root / "data/reflections_history.json"] if jp.exists()),
        None,
    )

    akumulasi: dict[str, list[float]] = {}
    label_skor: list[tuple[str, float]] = []
    if jalur is not None:
        try:
            catatan = json.loads(jalur.read_text(encoding="utf-8"))
        except Exception:
            catatan = []
        if isinstance(catatan, list):
            for entry in catatan:
                if not isinstance(entry, dict):
                    continue
                raw_skor = (
                    entry.get("skor_kepuasan")
                    if entry.get("skor_kepuasan") is not None
                    else entry.get("skor")
                )
                try:
                    skor_num = float(raw_skor) if raw_skor is not None else 0.0
                except (TypeError, ValueError):
                    skor_num = 0.0
                if skor_num <= 0.0:
                    continue
                strat_label = str(
                    entry.get("strategi_terbantu")
                    or entry.get("strategi")
                    or entry.get("kartu_id")
                    or ""
                ).strip()
                if not strat_label:
                    continue
                kode = strat_label.split()[0].strip().rstrip(":-").upper()
                if kode:
                    akumulasi.setdefault(kode, []).append(skor_num)
                label_skor.append((strat_label.lower(), skor_num))

    kandidat_pool = list(kartu_awal)
    if kartu_masukan is None:
        try:
            tambahan = retrieve(
                skor_vark=skor_vark,
                jenis=None if is_multimodal else jenis,
                k=max(k * 5, 25),
                kartu=None,
            )
            seen_ids = {str(x.get("id") or "") for x in kandidat_pool}
            for item in tambahan:
                iid = str(item.get("id") or "")
                if iid not in seen_ids:
                    kandidat_pool.append(item)
                    seen_ids.add(iid)
        except Exception:
            pass

    perlu_fokus_tunggal = (dominan_vark is not None) and (kartu_masukan is None)

    def _nilai_prioritas(idx_awal: int, item: dict[str, Any]) -> tuple[float, float, int]:
        cid = str(item.get("id") or "").strip().upper()
        judul = str(item.get("judul") or item.get("strategy_name") or "").strip().lower()
        mod_raw = str(item.get("modalitas") or item.get("modality") or "").strip().lower()
        mod = petakan_vark.get(mod_raw, mod_raw)

        rata_skor = 0.0
        if cid in akumulasi:
            rata_skor = sum(akumulasi[cid]) / len(akumulasi[cid])
        else:
            cocok = [s for lbl, s in label_skor if (cid and cid.lower() in lbl) or (judul and judul in lbl)]
            if cocok:
                rata_skor = sum(cocok) / len(cocok)

        if perlu_fokus_tunggal:
            cocok_dom = 1.0 if (dominan_vark and mod == dominan_vark) else 0.0
            # Fokus pada modalitas dominan terlebih dahulu, lalu urutkan berdasarkan skor refleksi mingguan
            skor_total = cocok_dom * 2.0 + (rata_skor / 5.0)
            return (-skor_total, -rata_skor, idx_awal)

        # Mode multimodal / fleksibel: semua modalitas dilibatkan dan diurutkan berdasarkan skor refleksi mingguan
        bobot_refleksi = rata_skor / 5.0
        bobot_vark = (skor_bersih.get(mod, 0.0) / 10.0) * 0.25 if is_multimodal else 0.0
        return (-(bobot_refleksi + bobot_vark), -rata_skor, idx_awal)

    terurut = sorted(
        enumerate(kandidat_pool),
        key=lambda pair: _nilai_prioritas(pair[0], pair[1]),
    )
    return [item for _, item in terurut][:k]

def _normalisasi_jenis_tugas(jenis: Any) -> str:
    teks = str(jenis or "").strip().lower()
    return "_".join(teks.split()) if teks else "tugas_lainnya"

def susun_saran(
    *,
    tugas: dict[str, Any],
    slot_kosong: list[tuple[datetime, datetime]],
    skor_vark: dict[str, int | float] | None,
    llm: LLMClient,
    kartu: list[dict[str, Any]] | None = None,
    k: int = 2,
    maks_blok_menit: int = 60,
) -> dict[str, Any]:
    """Menjalankan alur deterministik plan_task -> retrieve -> penjelasan dengan guardrail & fallback."""
    print(f"[DEBUG ORCH] tugas_id={tugas.get('id')} maks_blok_menit={maks_blok_menit} slot={slot_kosong}")
    slot_salinan = list(slot_kosong)
    kartu_masukan = list(kartu) if kartu is not None else None

    # 1. Perencanaan jadwal (deterministik)
    rencana = plan_task(
        jenis=_normalisasi_jenis_tugas(tugas["jenis"]),
        bobot=tugas.get("bobot", 1),
        slot_kosong=slot_salinan,
        tenggat=tugas.get("tenggat"),
        maks_blok_menit=maks_blok_menit,
    )

    # 2. Pengambilan kartu strategi belajar VARK (deterministik)
    kartu_terpilih = retrieve(
        skor_vark=skor_vark,
        jenis=_normalisasi_jenis_tugas(tugas["jenis"]),
        k=k,
        kartu=kartu_masukan,
    )
    kartu_terpilih = _terapkan_prioritas_refleksi(
        kartu_terpilih,
        skor_vark=skor_vark,
        jenis=_normalisasi_jenis_tugas(tugas["jenis"]),
        k=k,
        kartu_masukan=kartu_masukan,
    )

    jejak: list[dict[str, Any]] = [
        {"langkah": "plan_task", "status": rencana["status"]},
        {"langkah": "retrieve", "kartu_id": [item["id"] for item in kartu_terpilih]},
    ]

    # 3. Penyusunan penjelasan (LLM untuk konteks jadwal/strategi dengan guardrail & fallback)
    if rencana["status"] == "TERJADWAL":
        prompt_pengguna = _bangun_prompt_pengguna(
            jenis=_normalisasi_jenis_tugas(tugas["jenis"]),
            rencana=rencana,
            kartu=kartu_terpilih,
        )
        prompt_gabungan = f"{_SISTEM_PROMPT}\n{prompt_pengguna}"

        try:
            kandidat = llm.generate(sistem=_SISTEM_PROMPT, pengguna=prompt_pengguna)
        except LLMError:
            jejak.append({"langkah": "llm_gagal"})
            penjelasan = buat_penjelasan_templat(rencana, kartu_terpilih)
            sumber_penjelasan = "templat"
            jejak.append({"langkah": "templat"})
        else:
            lolos, alasan = periksa_penjelasan(kandidat, prompt=prompt_gabungan)
            if lolos:
                penjelasan = kandidat
                sumber_penjelasan = "llm"
                jejak.append({"langkah": "llm"})
            else:
                jejak.append({"langkah": "llm_ditolak", "alasan": alasan})
                penjelasan = buat_penjelasan_templat(rencana, kartu_terpilih)
                sumber_penjelasan = "templat"
                jejak.append({"langkah": "templat"})
    else:
        penjelasan = buat_penjelasan_templat(rencana, kartu_terpilih)
        sumber_penjelasan = "templat"
        jejak.append({"langkah": "templat"})

    return {
        "rencana": rencana,
        "kartu": kartu_terpilih,
        "penjelasan": penjelasan,
        "sumber_penjelasan": sumber_penjelasan,
        "jejak": jejak,
    }
