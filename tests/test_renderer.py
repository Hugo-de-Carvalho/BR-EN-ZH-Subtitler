from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.renderer import _escape_filter_path, find_ffmpeg


class TestEscapeFilterPath:
    def test_windows_path(self):
        path = Path("C:/Users/test/file.ass")
        result = _escape_filter_path(path)
        assert "\\" not in result or "\\:" in result
        assert ":" not in result.replace("\\:", "")

    def test_forward_slashes(self):
        path = Path("C:/Users/test/file.ass")
        result = _escape_filter_path(path)
        parts = result.replace("\\:", "COLON")
        assert "\\" not in parts

    def test_colon_escaped(self):
        path = Path("C:/test.ass")
        result = _escape_filter_path(path)
        assert "\\:" in result


class TestFindFfmpeg:
    @patch("app.renderer.shutil.which")
    def test_found(self, mock_which):
        mock_which.return_value = "/usr/bin/ffmpeg"
        assert find_ffmpeg() == "/usr/bin/ffmpeg"

    @patch("app.renderer.shutil.which")
    def test_not_found(self, mock_which):
        mock_which.return_value = None
        assert find_ffmpeg() is None


class TestRender:
    @patch("app.renderer.subprocess.run")
    @patch("app.renderer.find_ffmpeg")
    def test_render_success(self, mock_ffmpeg, mock_run, tmp_path):
        from app.renderer import render

        mock_ffmpeg.return_value = "ffmpeg"
        mock_run.return_value = MagicMock(returncode=0, stderr="")

        video = tmp_path / "input.mp4"
        video.write_bytes(b"fake")
        ass = tmp_path / "subs.ass"
        ass.write_text("fake ass", encoding="utf-8")
        output = tmp_path / "output.mp4"

        render(video, ass, output, fonts_dir=tmp_path)

        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        assert cmd[0] == "ffmpeg"
        assert "-vf" in cmd

    @patch("app.renderer.find_ffmpeg")
    def test_render_no_ffmpeg(self, mock_ffmpeg, tmp_path):
        from app.renderer import render

        mock_ffmpeg.return_value = None

        with pytest.raises(RuntimeError, match="ffmpeg não encontrado"):
            render(tmp_path / "in.mp4", tmp_path / "s.ass", tmp_path / "out.mp4")
