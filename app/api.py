from __future__ import annotations

import asyncio
import json
import threading
import webbrowser
from pathlib import Path
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import renderer, subtitle_builder

BASE_DIR = Path(__file__).parent.parent
UPLOADS_DIR = BASE_DIR / "uploads"
PROJECTS_DIR = BASE_DIR / "projects"
OUTPUT_DIR = BASE_DIR / "output"
WEB_DIR = BASE_DIR / "web"
FONTS_DIR = BASE_DIR / "assets" / "fonts"
CONFIG_PATH = BASE_DIR / "config.json"

for d in [UPLOADS_DIR, PROJECTS_DIR, OUTPUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Legendador de Vídeo Multilíngue")
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


# --------------- helpers ---------------

def _new_id() -> str:
    return uuid4().hex[:8]


def _project_path(project_id: str) -> Path:
    return PROJECTS_DIR / f"{project_id}.json"


def _load_project(project_id: str) -> dict:
    path = _project_path(project_id)
    if not path.exists():
        raise HTTPException(404, "Projeto não encontrado")
    return json.loads(path.read_text(encoding="utf-8"))


def _save_project(project_id: str, data: dict) -> None:
    path = _project_path(project_id)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _available_fonts() -> list[dict]:
    fonts = [
        {"name": "Arial", "file": None},
        {"name": "Verdana", "file": None},
        {"name": "Georgia", "file": None},
        {"name": "Courier New", "file": None},
    ]
    if FONTS_DIR.exists():
        for f in FONTS_DIR.glob("*.ttf"):
            fonts.append({"name": f.stem, "file": f.name})
        for f in FONTS_DIR.glob("*.otf"):
            fonts.append({"name": f.stem, "file": f.name})
    return fonts


# --------------- models ---------------

class SegmentEdit(BaseModel):
    start: float
    end: float
    text_pt: str
    text_en: str = ""
    text_zh: str = ""


class ProjectUpdate(BaseModel):
    segments: list[SegmentEdit]


class LangStyle(BaseModel):
    sizePct: float = 5.0
    pos: float = 15.0
    color: str = "#FFFFFF"


class RenderRequest(BaseModel):
    languages: list[str] = ["pt", "en", "zh"]
    font_name: str = "Arial"
    outline_color: str = "#000000"
    outline_width: float = 2.5
    shadow: float = 1.5
    box_enabled: bool = False
    box_color: str = "#000000"
    box_opacity: float = 0.6
    stack_order: list[str] = ["en", "pt", "zh"]
    lang_styles: dict[str, LangStyle] = {
        "pt": LangStyle(sizePct=5.0, pos=15.0),
        "en": LangStyle(sizePct=4.0, pos=20.0),
        "zh": LangStyle(sizePct=5.0, pos=26.0),
    }


# --------------- routes ---------------

@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = WEB_DIR / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.post("/api/upload")
async def upload_video(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(400, "Nenhum arquivo enviado")

    ext = Path(file.filename).suffix.lower()
    if ext not in {".mp4", ".mov", ".avi", ".mkv", ".webm"}:
        raise HTTPException(400, f"Formato não suportado: {ext}")

    project_id = _new_id()
    video_filename = f"{project_id}{ext}"
    video_path = UPLOADS_DIR / video_filename

    content = await file.read()
    video_path.write_bytes(content)

    try:
        info = await asyncio.to_thread(renderer.get_video_info, video_path)
    except Exception:
        info = {"width": 1080, "height": 1920, "duration": 0}

    project = {
        "id": project_id,
        "original_filename": file.filename,
        "video_path": str(video_path),
        "video_width": info.get("width", 1080),
        "video_height": info.get("height", 1920),
        "duration": info.get("duration", 0),
        "status": "uploaded",
        "segments": [],
    }
    _save_project(project_id, project)

    return {"project_id": project_id, "duration": project["duration"]}


@app.post("/api/transcribe/{project_id}")
async def transcribe_video(project_id: str):
    project = _load_project(project_id)
    video_path = project["video_path"]

    if not Path(video_path).exists():
        raise HTTPException(404, "Arquivo de vídeo não encontrado")

    project["status"] = "transcribing"
    _save_project(project_id, project)

    try:
        from . import transcriber
        segments = await asyncio.to_thread(
            transcriber.transcribe, video_path
        )
    except Exception as e:
        project["status"] = "uploaded"
        _save_project(project_id, project)
        raise HTTPException(500, f"Erro na transcrição: {e}")

    project["segments"] = [
        {
            "start": s.start,
            "end": s.end,
            "text_pt": s.text,
            "text_en": "",
            "text_zh": "",
        }
        for s in segments
    ]
    project["status"] = "transcribed"
    _save_project(project_id, project)

    return {"segments": project["segments"]}


@app.post("/api/translate/{project_id}")
async def translate_segments(project_id: str):
    project = _load_project(project_id)

    if not project.get("segments"):
        raise HTTPException(400, "Nenhum segmento para traduzir")

    project["status"] = "translating"
    _save_project(project_id, project)

    try:
        from . import translator
        translated = await asyncio.to_thread(
            translator.translate_segments, project["segments"]
        )
    except Exception as e:
        project["status"] = "transcribed"
        _save_project(project_id, project)
        raise HTTPException(500, f"Erro na tradução: {e}")

    project["segments"] = [
        {
            "start": t.start,
            "end": t.end,
            "text_pt": t.text_pt,
            "text_en": t.text_en,
            "text_zh": t.text_zh,
        }
        for t in translated
    ]
    project["status"] = "translated"
    _save_project(project_id, project)

    return {"segments": project["segments"]}


@app.get("/api/project/{project_id}")
async def get_project(project_id: str):
    return _load_project(project_id)


@app.put("/api/project/{project_id}")
async def update_project(project_id: str, body: ProjectUpdate):
    project = _load_project(project_id)
    project["segments"] = [s.model_dump() for s in body.segments]
    _save_project(project_id, project)
    return {"ok": True}


@app.post("/api/render/{project_id}")
async def render_video(project_id: str, body: RenderRequest):
    project = _load_project(project_id)

    if not project.get("segments"):
        raise HTTPException(400, "Nenhum segmento para renderizar")

    # Build per-language style overrides for subtitle_builder
    per_lang: dict[str, dict] = {}
    for lang, ls in body.lang_styles.items():
        per_lang[lang] = {
            "font_size_pct": ls.sizePct,
            "safe_zone_pct": ls.pos,
            "primary_color": ls.color,
        }

    config = subtitle_builder.SubtitleConfig(
        video_width=project.get("video_width", 1080),
        video_height=project.get("video_height", 1920),
        languages=body.languages,
        stack_order=body.stack_order,
        font_name=body.font_name,
        outline_color=body.outline_color,
        outline_width=body.outline_width,
        shadow=body.shadow,
        box_enabled=body.box_enabled,
        box_color=body.box_color,
        box_opacity=body.box_opacity,
        per_lang_styles=per_lang,
    )

    ass_path = OUTPUT_DIR / f"{project_id}.ass"
    subtitle_builder.build_ass(project["segments"], config, ass_path)

    video_path = Path(project["video_path"])
    if not video_path.exists():
        raise HTTPException(404, "Arquivo de vídeo original não encontrado")

    output_path = OUTPUT_DIR / f"{project_id}_legendado.mp4"

    project["status"] = "rendering"
    _save_project(project_id, project)

    try:
        await asyncio.to_thread(
            renderer.render, video_path, ass_path, output_path
        )
    except Exception as e:
        project["status"] = "translated"
        _save_project(project_id, project)
        raise HTTPException(500, f"Erro na renderização: {e}")

    project["status"] = "done"
    project["output_path"] = str(output_path)
    _save_project(project_id, project)

    return {"ok": True, "download_url": f"/api/download/{project_id}"}


@app.get("/api/download/{project_id}")
async def download_video(project_id: str):
    project = _load_project(project_id)
    output_path = project.get("output_path")

    if not output_path or not Path(output_path).exists():
        raise HTTPException(404, "Vídeo renderizado não encontrado")

    original_name = Path(project.get("original_filename", "video.mp4"))
    download_name = f"{original_name.stem}_legendado.mp4"

    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=download_name,
    )


@app.get("/api/video/{project_id}")
async def stream_video(project_id: str):
    project = _load_project(project_id)
    video_path = project.get("video_path")

    if not video_path or not Path(video_path).exists():
        raise HTTPException(404, "Vídeo não encontrado")

    return FileResponse(video_path, media_type="video/mp4")


@app.get("/api/fonts")
async def list_fonts():
    return _available_fonts()


@app.get("/api/config")
async def get_config():
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {}


@app.put("/api/config")
async def save_config(body: dict):
    CONFIG_PATH.write_text(
        json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {"ok": True}


@app.get("/api/download-sub/{project_id}")
async def download_subtitle(project_id: str, format: str = "ass"):
    project = _load_project(project_id)

    if not project.get("segments"):
        raise HTTPException(400, "Nenhum segmento")

    original_name = Path(project.get("original_filename", "video.mp4")).stem

    if format == "srt":
        lines: list[str] = []
        for i, seg in enumerate(project["segments"], 1):
            start = _srt_time(seg["start"])
            end = _srt_time(seg["end"])
            texts = []
            for key in ["text_pt", "text_en", "text_zh"]:
                t = seg.get(key, "").strip()
                if t:
                    texts.append(t)
            lines.append(f"{i}\n{start} --> {end}\n" + "\n".join(texts) + "\n")
        content = "\n".join(lines)
        filename = f"{original_name}.srt"
        media = "text/srt"
    else:
        ass_path = OUTPUT_DIR / f"{project_id}.ass"
        if not ass_path.exists():
            config = subtitle_builder.SubtitleConfig(
                video_width=project.get("video_width", 1080),
                video_height=project.get("video_height", 1920),
                languages=["pt", "en", "zh"],
            )
            subtitle_builder.build_ass(project["segments"], config, ass_path)
        return FileResponse(str(ass_path), media_type="text/x-ssa", filename=f"{original_name}.ass")

    from fastapi.responses import Response
    return Response(content=content, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def _srt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    whole = int(s)
    ms = int(round((s - whole) * 1000))
    return f"{h:02d}:{m:02d}:{whole:02d},{ms:03d}"


# --------------- main ---------------

def main():
    print("=" * 50)
    print("  Legendador de Vídeo Multilíngue")
    print("  http://localhost:8080")
    print("=" * 50)
    threading.Timer(1.5, lambda: webbrowser.open("http://localhost:8080")).start()
    uvicorn.run(app, host="127.0.0.1", port=8080)


if __name__ == "__main__":
    main()
