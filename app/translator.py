from __future__ import annotations

from dataclasses import dataclass

import argostranslate.package
import argostranslate.translate

_packages_installed = False

# Pairs that actually exist in Argos
REQUIRED_PAIRS = [("pt", "en"), ("en", "zh")]


@dataclass
class TranslatedSegment:
    start: float
    end: float
    text_pt: str
    text_en: str
    text_zh: str


def _ensure_packages() -> None:
    global _packages_installed
    if _packages_installed:
        return

    argostranslate.package.update_package_index()
    available = argostranslate.package.get_available_packages()
    installed_langs = {
        (p.from_code, p.to_code)
        for p in argostranslate.package.get_installed_packages()
    }

    for from_code, to_code in REQUIRED_PAIRS:
        if (from_code, to_code) in installed_langs:
            continue
        pkg = next(
            (
                p
                for p in available
                if p.from_code == from_code and p.to_code == to_code
            ),
            None,
        )
        if pkg:
            argostranslate.package.install_from_path(pkg.download())

    _packages_installed = True


def translate_text(text: str, from_code: str, to_code: str) -> str:
    _ensure_packages()
    return argostranslate.translate.translate(text, from_code, to_code)


def translate_segments(
    segments: list[dict],
    languages: list[str] | None = None,
) -> list[TranslatedSegment]:
    if languages is None:
        languages = ["en", "zh"]

    _ensure_packages()

    results: list[TranslatedSegment] = []
    for seg in segments:
        text_pt = seg.get("text_pt", seg.get("text", ""))
        text_en = ""
        text_zh = ""

        if "en" in languages or "zh" in languages:
            try:
                text_en = translate_text(text_pt, "pt", "en")
            except Exception:
                text_en = ""

        # PT→ZH não existe no Argos; encadear PT→EN→ZH
        if "zh" in languages and text_en:
            try:
                text_zh = translate_text(text_en, "en", "zh")
            except Exception:
                text_zh = ""

        if "en" not in languages:
            text_en = ""

        results.append(
            TranslatedSegment(
                start=seg["start"],
                end=seg["end"],
                text_pt=text_pt,
                text_en=text_en,
                text_zh=text_zh,
            )
        )

    return results
