from __future__ import annotations

from datetime import datetime
from typing import Any

from services.agent.guardrails import periksa_penjelasan
from services.agent.planner import plan_task
from services.llm.adapter import LLMClient, LLMError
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
    slot_salinan = list(slot_kosong)
    kartu_masukan = list(kartu) if kartu is not None else None

    # 1. Perencanaan jadwal (deterministik)
    rencana = plan_task(
        jenis=tugas["jenis"],
        bobot=tugas["bobot"],
        slot_kosong=slot_salinan,
        tenggat=tugas["tenggat"],
        maks_blok_menit=maks_blok_menit,
    )

    # 2. Pengambilan kartu strategi belajar VARK (deterministik)
    kartu_terpilih = retrieve(
        skor_vark=skor_vark,
        jenis=tugas["jenis"],
        k=k,
        kartu=kartu_masukan,
    )

    jejak: list[dict[str, Any]] = [
        {"langkah": "plan_task", "status": rencana["status"]},
        {"langkah": "retrieve", "kartu_id": [item["id"] for item in kartu_terpilih]},
    ]

    # 3. Penyusunan penjelasan (LLM untuk konteks jadwal/strategi dengan guardrail & fallback)
    if rencana["status"] == "TERJADWAL":
        prompt_pengguna = _bangun_prompt_pengguna(
            jenis=tugas["jenis"],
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