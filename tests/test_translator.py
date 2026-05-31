from unittest.mock import MagicMock, patch

import pytest

from app.translator import TranslatedSegment, translate_segments, translate_text


@patch("app.translator._ensure_packages")
@patch("app.translator.argostranslate.translate.translate")
def test_translate_text(mock_translate, mock_ensure):
    mock_translate.return_value = "Hello world"

    result = translate_text("Olá mundo", "pt", "en")

    assert result == "Hello world"
    mock_ensure.assert_called_once()
    mock_translate.assert_called_once_with("Olá mundo", "pt", "en")


@patch("app.translator._ensure_packages")
@patch("app.translator.argostranslate.translate.translate")
def test_translate_segments(mock_translate, mock_ensure):
    mock_translate.side_effect = lambda text, fr, to: (
        f"EN:{text}" if to == "en" else f"ZH:{text}"
    )

    segments = [
        {"start": 0.0, "end": 2.0, "text_pt": "Olá", "text": "Olá"},
        {"start": 2.0, "end": 4.0, "text_pt": "Mundo", "text": "Mundo"},
    ]

    result = translate_segments(segments, languages=["en", "zh"])

    assert len(result) == 2
    assert isinstance(result[0], TranslatedSegment)
    assert result[0].text_pt == "Olá"
    assert result[0].text_en == "EN:Olá"
    # ZH is chained: PT→EN→ZH, so the mock produces ZH:EN:Olá
    assert result[0].text_zh == "ZH:EN:Olá"
    assert result[1].text_pt == "Mundo"


@patch("app.translator._ensure_packages")
@patch("app.translator.argostranslate.translate.translate")
def test_translate_segments_en_only(mock_translate, mock_ensure):
    mock_translate.return_value = "Hello"

    segments = [{"start": 0.0, "end": 1.0, "text_pt": "Olá"}]

    result = translate_segments(segments, languages=["en"])

    assert result[0].text_en == "Hello"
    assert result[0].text_zh == ""


@patch("app.translator._ensure_packages")
@patch("app.translator.argostranslate.translate.translate")
def test_translate_error_graceful(mock_translate, mock_ensure):
    mock_translate.side_effect = Exception("Model error")

    segments = [{"start": 0.0, "end": 1.0, "text_pt": "Olá"}]

    result = translate_segments(segments, languages=["en", "zh"])

    assert result[0].text_en == ""
    assert result[0].text_zh == ""
    assert result[0].text_pt == "Olá"
