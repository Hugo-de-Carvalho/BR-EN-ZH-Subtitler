from unittest.mock import MagicMock, patch

import pytest

from app.transcriber import Segment, transcribe


class MockWord:
    def __init__(self, start, end, word):
        self.start = start
        self.end = end
        self.word = word


class MockSegment:
    def __init__(self, start, end, text):
        self.start = start
        self.end = end
        self.text = text
        # Generate word-level timestamps from text
        words = text.split()
        if words:
            dur = (end - start) / len(words)
            self.words = [
                MockWord(start + i * dur, start + (i + 1) * dur, w)
                for i, w in enumerate(words)
            ]
        else:
            self.words = []


@patch("app.transcriber._get_model")
def test_transcribe_returns_segments(mock_get_model):
    mock_model = MagicMock()
    mock_model.transcribe.return_value = (
        iter([
            MockSegment(0.0, 2.5, "Olá tudo bem"),
            MockSegment(2.5, 5.0, "Hoje vamos falar"),
        ]),
        MagicMock(),
    )
    mock_get_model.return_value = mock_model

    result = transcribe("fake_video.mp4")

    assert len(result) == 2
    assert isinstance(result[0], Segment)
    assert result[0].start == 0.0
    assert result[0].end == 2.5
    assert result[0].text == "Olá tudo bem"


@patch("app.transcriber._get_model")
def test_empty_text_filtered(mock_get_model):
    mock_model = MagicMock()
    mock_model.transcribe.return_value = (
        iter([
            MockSegment(0.0, 1.0, "Texto"),
            MockSegment(1.0, 2.0, "   "),
            MockSegment(2.0, 3.0, ""),
        ]),
        MagicMock(),
    )
    mock_get_model.return_value = mock_model

    result = transcribe("fake.mp4")

    assert len(result) == 1
    assert result[0].text == "Texto"


@patch("app.transcriber._get_model")
def test_transcribe_passes_language(mock_get_model):
    mock_model = MagicMock()
    mock_model.transcribe.return_value = (iter([]), MagicMock())
    mock_get_model.return_value = mock_model

    transcribe("fake.mp4", language="en")

    mock_model.transcribe.assert_called_once()
    call_kwargs = mock_model.transcribe.call_args
    assert call_kwargs[1]["language"] == "en"
