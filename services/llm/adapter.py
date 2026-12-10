from __future__ import annotations

import os
from typing import Any, Protocol, runtime_checkable


class LLMError(Exception):
    """Galat yang dilempar ketika pemanggilan layanan LLM gagal."""


@runtime_checkable
class LLMClient(Protocol):
    """Antarmuka penyedia LLM dengan satu metode pembangkitan teks."""

    def generate(self, *, sistem: str, pengguna: str) -> str:
        ...


def _validasi_teks(nilai: Any, nama_field: str) -> str:
    """Memastikan masukan berupa string non-kosong (bukan hanya spasi)."""
    if not isinstance(nilai, str) or not nilai.strip():
        raise ValueError(
            f"Parameter '{nama_field}' harus berupa string yang tidak kosong."
        )
    return nilai


class MockLLM:
    """Implementasi LLM tiruan yang deterministik untuk pengujian tanpa internet."""

    def __init__(
        self,
        balasan: str = "Penjelasan strategi belajar dari MockLLM.",
        gagal: bool = False,
    ) -> None:
        if not isinstance(balasan, str):
            raise ValueError("Parameter 'balasan' harus berupa string.")
        self.balasan = balasan
        self.gagal = gagal
        self.panggilan: list[dict[str, str]] = []

    def generate(self, *, sistem: str, pengguna: str) -> str:
        _validasi_teks(sistem, "sistem")
        _validasi_teks(pengguna, "pengguna")

        self.panggilan.append({"sistem": sistem, "pengguna": pengguna})

        if self.gagal:
            raise LLMError("Simulasi kegagalan pemanggilan LLM pada MockLLM.")

        return self.balasan


class TanpaLLM:
    """Klien LLM nonaktif: selalu gagal agar orkestrator memakai penjelasan templat."""

    def generate(self, *, sistem: str, pengguna: str) -> str:
        raise LLMError(
            "LLM dinonaktifkan (SELARAS_LLM=templat); memakai penjelasan templat."
        )


class GeminiLLM:
    """Klien LLM berbasis Google Gemini REST API menggunakan urllib."""

    def __init__(self, api_key: str | None = None, model: str | None = None, timeout: int = 20) -> None:
        self.api_key = (api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        self.model = (model or os.getenv("SELARAS_LLM_MODEL") or "gemini-2.5-flash").strip()
        self.timeout = timeout

    def generate(self, *, sistem: str, pengguna: str) -> str:
        _validasi_teks(sistem, "sistem")
        _validasi_teks(pengguna, "pengguna")
        if not self.api_key:
            raise LLMError("GEMINI_API_KEY atau GOOGLE_API_KEY belum diatur.")
        import json
        import urllib.error
        import urllib.request

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        payload = {
            "system_instruction": {"parts": [{"text": sistem}]},
            "contents": [{"role": "user", "parts": [{"text": pengguna}]}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise LLMError(f"Gagal memanggil Gemini API: {exc}") from exc

        try:
            teks = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Respons Gemini API tidak memiliki teks yang valid.") from exc
        if not isinstance(teks, str) or not teks.strip():
            raise LLMError("Respons Gemini API kosong.")
        return teks.strip()


class OpenAICompatLLM:
    """Klien LLM berbasis endpoint Chat Completions yang kompatibel OpenAI."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: int = 20,
    ) -> None:
        self.api_key = (api_key or os.getenv("OPENAI_API_KEY") or "").strip()
        self.model = (model or os.getenv("SELARAS_LLM_MODEL") or "gpt-4o-mini").strip()
        self.base_url = (base_url or os.getenv("SELARAS_LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.timeout = timeout

    def generate(self, *, sistem: str, pengguna: str) -> str:
        _validasi_teks(sistem, "sistem")
        _validasi_teks(pengguna, "pengguna")
        if not self.api_key:
            raise LLMError("OPENAI_API_KEY belum diatur.")
        import json
        import urllib.error
        import urllib.request

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": sistem},
                {"role": "user", "content": pengguna},
            ],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise LLMError(f"Gagal memanggil endpoint LLM: {exc}") from exc

        try:
            teks = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Respons endpoint LLM tidak memiliki konten teks yang valid.") from exc
        if not isinstance(teks, str) or not teks.strip():
            raise LLMError("Respons endpoint LLM kosong.")
        return teks.strip()


class GeminiLLM:
    """Klien LLM berbasis Google Gemini REST API menggunakan urllib."""

    def __init__(self, api_key: str | None = None, model: str | None = None, timeout: int = 20) -> None:
        self.api_key = (api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        self.model = (model or os.getenv("SELARAS_LLM_MODEL") or "gemini-2.5-flash").strip()
        self.timeout = timeout

    def generate(self, *, sistem: str, pengguna: str) -> str:
        _validasi_teks(sistem, "sistem")
        _validasi_teks(pengguna, "pengguna")
        if not self.api_key:
            raise LLMError("GEMINI_API_KEY atau GOOGLE_API_KEY belum diatur.")
        import json
        import urllib.error
        import urllib.request

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        payload = {
            "system_instruction": {"parts": [{"text": sistem}]},
            "contents": [{"role": "user", "parts": [{"text": pengguna}]}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise LLMError(f"Gagal memanggil Gemini API: {exc}") from exc

        try:
            teks = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Respons Gemini API tidak memiliki teks yang valid.") from exc
        if not isinstance(teks, str) or not teks.strip():
            raise LLMError("Respons Gemini API kosong.")
        return teks.strip()


class OpenAICompatLLM:
    """Klien LLM berbasis endpoint Chat Completions yang kompatibel OpenAI."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: int = 20,
    ) -> None:
        self.api_key = (api_key or os.getenv("OPENAI_API_KEY") or "").strip()
        self.model = (model or os.getenv("SELARAS_LLM_MODEL") or "openrouter/free").strip()
        self.base_url = (
            base_url
            or os.getenv("SELARAS_LLM_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or "https://openrouter.ai/api/v1"
        ).rstrip("/")
        self.timeout = timeout

    def generate(self, *, sistem: str, pengguna: str) -> str:
        _validasi_teks(sistem, "sistem")
        _validasi_teks(pengguna, "pengguna")
        if not self.api_key:
            raise LLMError("OPENAI_API_KEY belum diatur.")
        import json
        import urllib.error
        import urllib.request

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": sistem},
                {"role": "user", "content": pengguna},
            ],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise LLMError(f"Gagal memanggil endpoint LLM: {exc}") from exc

        try:
            teks = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Respons endpoint LLM tidak memiliki konten teks yang valid.") from exc
        if not isinstance(teks, str) or not teks.strip():
            raise LLMError("Respons endpoint LLM kosong.")
        return teks.strip()


class GeminiLLM:
    """Klien LLM berbasis Google Gemini REST API menggunakan urllib."""

    def __init__(self, api_key: str | None = None, model: str | None = None, timeout: int = 20) -> None:
        self.api_key = (api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        self.model = (model or os.getenv("SELARAS_LLM_MODEL") or "gemini-2.5-flash").strip()
        self.timeout = timeout

    def generate(self, *, sistem: str, pengguna: str) -> str:
        _validasi_teks(sistem, "sistem")
        _validasi_teks(pengguna, "pengguna")
        if not self.api_key:
            raise LLMError("GEMINI_API_KEY atau GOOGLE_API_KEY belum diatur.")
        import json
        import urllib.error
        import urllib.request

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        payload = {
            "system_instruction": {"parts": [{"text": sistem}]},
            "contents": [{"role": "user", "parts": [{"text": pengguna}]}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise LLMError(f"Gagal memanggil Gemini API: {exc}") from exc

        try:
            teks = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Respons Gemini API tidak memiliki teks yang valid.") from exc
        if not isinstance(teks, str) or not teks.strip():
            raise LLMError("Respons Gemini API kosong.")
        return teks.strip()


class OpenAICompatLLM:
    """Klien LLM berbasis endpoint Chat Completions yang kompatibel OpenAI."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: int = 20,
    ) -> None:
        self.api_key = (api_key or os.getenv("OPENAI_API_KEY") or "").strip()
        self.model = (model or os.getenv("SELARAS_LLM_MODEL") or "openrouter/free").strip()
        self.base_url = (
            base_url
            or os.getenv("SELARAS_LLM_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or "https://openrouter.ai/api/v1"
        ).rstrip("/")
        self.timeout = timeout

    def generate(self, *, sistem: str, pengguna: str) -> str:
        _validasi_teks(sistem, "sistem")
        _validasi_teks(pengguna, "pengguna")
        if not self.api_key:
            raise LLMError("OPENAI_API_KEY belum diatur.")
        import json
        import urllib.error
        import urllib.request

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": sistem},
                {"role": "user", "content": pengguna},
            ],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise LLMError(f"Gagal memanggil endpoint LLM: {exc}") from exc

        try:
            teks = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Respons endpoint LLM tidak memiliki konten teks yang valid.") from exc
        if not isinstance(teks, str) or not teks.strip():
            raise LLMError("Respons endpoint LLM kosong.")
        return teks.strip()


def buat_llm() -> LLMClient:
    """Pabrik penyedia LLM berdasarkan variabel lingkungan SELARAS_LLM."""
    nilai_env = os.getenv("SELARAS_LLM", "mock")
    nama_penyedia = nilai_env.strip().lower()

    if nama_penyedia == "mock":
        return MockLLM()

    if nama_penyedia == "templat":
        return TanpaLLM()

    raise ValueError(f"Penyedia LLM tidak dikenal: {nilai_env!r}")


def buat_llm_chat() -> LLMClient | None:
    """Mengembalikan klien LLM eksternal untuk chat SelarasBelajar bila dikonfigurasi."""
    penyedia = (os.getenv("SELARAS_CHAT_LLM") or "").strip().lower()
    if not penyedia and os.getenv("OPENAI_API_KEY"):
        penyedia = "openrouter"
    elif not penyedia and (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        penyedia = "gemini"

    if penyedia in {"openrouter", "openai", "openai_compat"}:
        return OpenAICompatLLM()
    if penyedia == "gemini":
        return GeminiLLM()
    return None
