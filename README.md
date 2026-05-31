# BR-EN-ZH-Subtitler - Multilingual Video Subtitler

A local web application that takes short vertical videos (PT-BR audio) and produces versions with burned-in subtitles in **Portuguese**, **English**, and **Mandarin Chinese**.

Built for creators who publish reels/stories across multiple languages.

![Python](https://img.shields.io/badge/Python-3.11+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green)
![License](https://img.shields.io/badge/license-MIT-gray)

## Features

- **ASR Transcription** — Powered by [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with word-level timestamps for dynamic, reels-style subtitles (max 6 words per segment)
- **Automatic Translation** — PT → EN (direct) and PT → ZH (chained via EN) using [Argos Translate](https://github.com/argosopentech/argos-translate)
- **WYSIWYG Preview** — Real-time subtitle overlay on the video with instant style updates
- **Per-Language Controls** — Independent size, position, and color for each language (PT/EN/ZH)
- **Subtitle Styling** — Font selection, outline, shadow, opaque box with transparency, uppercase toggle, animations (fade/pop)
- **Segment Editing** — Split, merge, delete, and edit subtitle text and timing directly in the editor
- **Persistent Config** — Style settings auto-save and restore across sessions
- **Export Options** — Rendered video (MP4 with burned subtitles), `.ass`, and `.srt` subtitle files
- **Instagram Safe Zone** — Visual guide for safe text placement on vertical video (9:16)
- **Dark Theme UI** — Clean interface built with vanilla HTML/CSS/JS

## Architecture

```
tools/legendador/
├── app/
│   ├── api.py              # FastAPI server (port 8080)
│   ├── transcriber.py       # faster-whisper ASR with word-level splits
│   ├── translator.py        # Argos Translate (PT→EN, PT→EN→ZH)
│   ├── subtitle_builder.py  # .ass subtitle generation with per-language styles
│   └── renderer.py          # ffmpeg subtitle burning (1080x1920 output)
├── web/
│   ├── index.html           # Editor UI
│   ├── style.css            # Dark theme styles
│   └── app.js               # Frontend logic with WYSIWYG preview
├── tests/                   # 41 tests (pytest)
├── config.json              # Auto-saved style settings (gitignored)
├── requirements.txt
└── .gitignore
```

## Requirements

- **Python 3.11+**
- **ffmpeg** — must be available in PATH

## Installation

```bash
cd tools/legendador

# Install dependencies
pip install -r requirements.txt

# ffmpeg (if not installed)
# Windows: winget install ffmpeg
# macOS:   brew install ffmpeg
# Linux:   sudo apt install ffmpeg
```

### Whisper Models

On first run, faster-whisper downloads the `medium` model (~1.5 GB). If you have models from [VoiceTyper](https://voicetyper.com/) or other tools at `~/.voicetyper/models/faster-whisper-*/`, they will be reused automatically.

## Usage

```bash
# Start the server
python -m app.api
```

The browser opens automatically at **http://localhost:8080**.

### Workflow

1. **Upload** a short video (MP4, MOV, AVI, MKV, WebM)
2. **Transcription** runs automatically (PT-BR audio → text segments)
3. **Translation** follows (PT → EN + ZH)
4. **Edit** segments in the editor — adjust text, timing, split/merge/delete
5. **Style** subtitles — per-language size/position/color, font, outline, box
6. **Export** — renders the video with burned subtitles

### Style Configuration

All style settings persist automatically via `config.json`. Adjust once, and every new video uses the same look:

| Control | Scope | Options |
|---------|-------|---------|
| Size (%) | Per language | 3–10% of video height |
| Position (%) | Per language | 5–50% from bottom |
| Color | Per language | Any hex color |
| Font | Shared | System fonts + custom TTF/OTF |
| Outline | Shared | Width 0–5 |
| Box | Shared | Enable/disable, color, opacity |
| Animation | Shared | None, Fade, Pop |

## API Endpoints

| Method | Route | Description |
|--------|-------|-------------|
| `GET` | `/` | Serve frontend |
| `POST` | `/api/upload` | Upload video → project_id |
| `POST` | `/api/transcribe/{id}` | Transcribe → PT segments |
| `POST` | `/api/translate/{id}` | Translate → PT + EN + ZH |
| `GET` | `/api/project/{id}` | Get project state |
| `PUT` | `/api/project/{id}` | Save segment edits |
| `POST` | `/api/render/{id}` | Render final video |
| `GET` | `/api/download/{id}` | Download rendered video |
| `GET` | `/api/video/{id}` | Stream original video |
| `GET` | `/api/fonts` | List available fonts |
| `GET` | `/api/config` | Get saved style config |
| `PUT` | `/api/config` | Save style config |
| `GET` | `/api/download-sub/{id}?format=ass\|srt` | Download subtitle file |

## Testing

```bash
cd tools/legendador
python -m pytest tests/ -q
```

41 tests covering subtitle generation, rendering, API endpoints, and translation logic.

## Technical Notes

- **CJK Support**: Chinese subtitles use Noto Sans CJK SC font automatically (falls back to system CJK fonts)
- **Subtitle Format**: ASS (Advanced SubStation Alpha) with per-language styles for independent positioning
- **Video Output**: Fixed 1080x1920 resolution with `scale` + `pad` filters
- **Windows Compatibility**: PATH auto-refresh from registry for ffmpeg discovery, proper path escaping for ffmpeg filters, `CREATE_NO_WINDOW` flag for subprocess
- **Translation Chain**: No direct PT→ZH package exists in Argos Translate, so translation chains through English (PT → EN → ZH)
- **Word-Level Timestamps**: Segments are split at 6-word boundaries using faster-whisper's word timestamps for dynamic, readable subtitles
