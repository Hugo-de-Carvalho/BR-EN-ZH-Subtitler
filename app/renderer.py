from __future__ import annotations

import json
import platform
import shutil
import subprocess
from pathlib import Path

FONTS_DIR = Path(__file__).parent.parent / "assets" / "fonts"

_COMMON_PATHS = [
    Path(r"C:\ffmpeg\bin"),
    Path(r"C:\Program Files\ffmpeg\bin"),
    Path(r"C:\ProgramData\chocolatey\bin"),
]


def _refresh_path() -> None:
    """Refresh PATH from registry so newly installed tools are found."""
    if platform.system() != "Windows":
        return
    import os
    import winreg
    parts = []
    for root, key in [
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
        (winreg.HKEY_CURRENT_USER, r"Environment"),
    ]:
        try:
            with winreg.OpenKey(root, key) as k:
                val, _ = winreg.QueryValueEx(k, "Path")
                parts.append(val)
        except OSError:
            pass
    if parts:
        os.environ["PATH"] = ";".join(parts)


def _which_with_fallback(name: str) -> str | None:
    result = shutil.which(name)
    if result:
        return result
    if platform.system() == "Windows":
        _refresh_path()
        result = shutil.which(name)
        if result:
            return result
        for d in _COMMON_PATHS:
            candidate = d / f"{name}.exe"
            if candidate.exists():
                return str(candidate)
    return None


def find_ffmpeg() -> str | None:
    return _which_with_fallback("ffmpeg")


def find_ffprobe() -> str | None:
    return _which_with_fallback("ffprobe")


def _escape_filter_path(path: Path) -> str:
    """Escape a Windows path for use inside ffmpeg filter expressions.

    ffmpeg filter syntax treats backslash and colon specially.
    C:\\foo\\bar.ass  ->  C\\:/foo/bar.ass
    """
    s = str(path.resolve())
    s = s.replace("\\", "/")
    s = s.replace(":", "\\:")
    return s


def get_video_info(video_path: str | Path) -> dict:
    ffprobe = find_ffprobe()
    if not ffprobe:
        raise RuntimeError("ffprobe não encontrado no PATH")

    cmd = [
        ffprobe,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]

    creationflags = 0
    if platform.system() == "Windows":
        creationflags = subprocess.CREATE_NO_WINDOW

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=30,
        creationflags=creationflags,
    )

    if result.returncode != 0:
        raise RuntimeError(f"ffprobe falhou: {result.stderr}")

    data = json.loads(result.stdout)
    video_stream = next(
        (s for s in data.get("streams", []) if s["codec_type"] == "video"),
        None,
    )

    info = {
        "duration": float(data.get("format", {}).get("duration", 0)),
        "width": 0,
        "height": 0,
    }
    if video_stream:
        info["width"] = int(video_stream.get("width", 0))
        info["height"] = int(video_stream.get("height", 0))

    return info


def render(
    video_path: str | Path,
    ass_path: str | Path,
    output_path: str | Path,
    fonts_dir: str | Path | None = None,
) -> Path:
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("ffmpeg não encontrado no PATH")

    video_path = Path(video_path)
    ass_path = Path(ass_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if fonts_dir is None:
        fonts_dir = FONTS_DIR

    fonts_dir = Path(fonts_dir)

    ass_escaped = _escape_filter_path(ass_path)
    fonts_escaped = _escape_filter_path(fonts_dir)

    # Scale to 1080x1920 + burn subtitles
    vf = f"scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,ass='{ass_escaped}':fontsdir='{fonts_escaped}'"

    cmd = [
        ffmpeg,
        "-i", str(video_path),
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        "-y",
        str(output_path),
    ]

    creationflags = 0
    if platform.system() == "Windows":
        creationflags = subprocess.CREATE_NO_WINDOW

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=600,
        creationflags=creationflags,
    )

    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg render falhou: {result.stderr[-500:]}")

    return output_path
