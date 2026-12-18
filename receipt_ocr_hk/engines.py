"""OCR engine abstraction.

The rest of the program only talks to the ``OCREngine`` interface, so a
different backend (e.g. PaddleOCR, planned on the roadmap) can be swapped
in without touching the extraction or CLI code.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from abc import ABC, abstractmethod


class OCREngine(ABC):
    """Minimal interface every OCR backend must provide."""

    name = "base"

    @abstractmethod
    def available_languages(self) -> list[str]:
        """Return language codes this backend can OCR (may be empty)."""

    @abstractmethod
    def image_to_text(self, image_path: str, lang: str) -> str:
        """OCR one image file and return the recognised text."""


class TesseractEngine(OCREngine):
    """Backend using the Tesseract binary via pytesseract."""

    name = "tesseract"

    def __init__(self) -> None:
        if shutil.which("tesseract") is None:
            raise RuntimeError(
                "找不到 tesseract 程式。請先安裝 Tesseract OCR：\n"
                "  macOS:  brew install tesseract tesseract-lang\n"
                "  Ubuntu: sudo apt install tesseract-ocr tesseract-ocr-chi-tra\n"
                "  Windows: https://github.com/UB-Mannheim/tesseract/wiki\n"
                "tesseract binary not found — see README install steps."
            )
        import pytesseract  # imported lazily so --help works without it

        self._pt = pytesseract

    def available_languages(self) -> list[str]:
        try:
            return list(self._pt.get_languages(config=""))
        except Exception:
            out = subprocess.run(
                ["tesseract", "--list-langs"],
                capture_output=True, text=True, check=False,
            )
            return [
                line.strip()
                for line in out.stdout.splitlines()[1:]
                if line.strip()
            ]

    def image_to_text(self, image_path: str, lang: str) -> str:
        from PIL import Image

        return self._pt.image_to_string(Image.open(image_path), lang=lang)


def pick_language(engine: OCREngine, preferred: str = "chi_tra") -> str:
    """Pick the best OCR language the engine actually has.

    Prefers Traditional Chinese + English; falls back to English only and
    warns clearly when the Chinese language pack is missing.
    """
    langs = engine.available_languages()
    if preferred in langs and "eng" in langs:
        return f"{preferred}+eng"
    if preferred in langs:
        return preferred
    print(
        f"警告：未安裝繁體中文語言包（{preferred}），改用英文 OCR，"
        "中文單據準確率會大幅下降。安裝方法見 README。\n"
        f"Warning: '{preferred}' language pack not installed; "
        "falling back to English OCR.",
        file=sys.stderr,
    )
    return "eng" if "eng" in langs else (langs[0] if langs else "eng")


def get_engine(name: str = "tesseract") -> OCREngine:
    """Factory — the single place that knows concrete backends."""
    if name == "tesseract":
        return TesseractEngine()
    raise ValueError(f"Unknown OCR engine: {name!r} (MVP ships 'tesseract')")
