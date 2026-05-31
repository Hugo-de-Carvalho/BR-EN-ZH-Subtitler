from __future__ import annotations

import math
import textwrap
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class SubtitleStyle:
    font_name: str = "Arial"
    font_size: int = 96
    primary_color: str = "#FFFFFF"
    outline_color: str = "#000000"
    outline_width: float = 2.5
    shadow: float = 1.5
    alignment: int = 2
    margin_v: int = 280
    bold: bool = True
    border_style: int = 1  # 1=outline+shadow, 3=opaque box
    back_color: str = "#000000"
    back_alpha: int = 0x66  # 00=opaque FF=transparent


@dataclass
class SubtitleConfig:
    video_width: int = 1080
    video_height: int = 1920
    languages: list[str] = field(default_factory=lambda: ["pt"])
    stack_order: list[str] = field(default_factory=lambda: ["en", "pt", "zh"])
    styles: dict[str, SubtitleStyle] = field(default_factory=dict)
    font_name: str = "Arial"
    font_size_pct: float = 5.0  # % of video height
    primary_color: str = "#FFFFFF"
    outline_color: str = "#000000"
    outline_width: float = 2.5
    shadow: float = 1.5
    box_enabled: bool = False
    box_color: str = "#000000"
    box_opacity: float = 0.6
    max_chars_per_line: int = 25
    safe_zone_pct: float = 15.0  # % from bottom (global fallback)
    per_lang_styles: dict[str, dict] = field(default_factory=dict)
    # per_lang_styles example: {"pt": {"font_size_pct": 5, "safe_zone_pct": 15, "primary_color": "#FFF"}}


LANG_STYLE_NAMES = {"pt": "PT", "en": "EN", "zh": "ZH"}

STACK_SPACING = 55  # pixels between stacked languages in 1920h

ZH_FALLBACK_FONT = "Noto Sans CJK SC"


def format_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    whole_s = int(s)
    centiseconds = int(round((s - whole_s) * 100))
    if centiseconds >= 100:
        centiseconds = 99
    return f"{h}:{m:02d}:{whole_s:02d}.{centiseconds:02d}"


def color_to_ass(hex_color: str) -> str:
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        return "&H00FFFFFF"
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    return f"&H00{b:02X}{g:02X}{r:02X}"


def color_to_ass_with_alpha(hex_color: str, alpha: int) -> str:
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        hex_color = "000000"
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    return f"&H{alpha:02X}{b:02X}{g:02X}{r:02X}"


def wrap_text(text: str, max_chars: int = 25, max_lines: int = 2) -> str:
    if len(text) <= max_chars:
        return text
    lines = textwrap.wrap(text, width=max_chars)
    lines = lines[:max_lines]
    return "\\N".join(lines)


def _build_style_line(name: str, style: SubtitleStyle, is_zh: bool = False) -> str:
    font = ZH_FALLBACK_FONT if is_zh else style.font_name
    primary = color_to_ass(style.primary_color)
    outline = color_to_ass(style.outline_color)
    back = color_to_ass_with_alpha(style.back_color, style.back_alpha)
    bold_flag = -1 if style.bold else 0
    return (
        f"Style: {name},{font},{style.font_size},"
        f"{primary},&H000000FF,{outline},{back},"
        f"{bold_flag},0,0,0,100,100,0,0,{style.border_style},"
        f"{style.outline_width:.1f},{style.shadow:.1f},"
        f"{style.alignment},10,10,{style.margin_v},1"
    )


def _compute_font_size(config: SubtitleConfig) -> int:
    return max(1, round(config.video_height * config.font_size_pct / 100))


def _compute_base_margin(config: SubtitleConfig) -> int:
    return max(0, round(config.video_height * config.safe_zone_pct / 100))


def _make_style(
    config: SubtitleConfig,
    margin_v: int,
    font_size: int | None = None,
    primary_color: str | None = None,
) -> SubtitleStyle:
    border_style = 3 if config.box_enabled else 1
    back_alpha = round((1.0 - config.box_opacity) * 255) if config.box_enabled else 0xFF
    return SubtitleStyle(
        font_name=config.font_name,
        font_size=font_size or _compute_font_size(config),
        primary_color=primary_color or config.primary_color,
        outline_color=config.outline_color,
        outline_width=config.outline_width if not config.box_enabled else 0.0,
        shadow=config.shadow if not config.box_enabled else 0.0,
        alignment=2,
        margin_v=margin_v,
        bold=True,
        border_style=border_style,
        back_color=config.box_color,
        back_alpha=back_alpha,
    )


def _compute_stacked_styles(config: SubtitleConfig) -> dict[str, SubtitleStyle]:
    styles: dict[str, SubtitleStyle] = {}
    active = [lang for lang in config.stack_order if lang in config.languages]

    for lang in active:
        pls = config.per_lang_styles.get(lang, {})
        size_pct = pls.get("font_size_pct", config.font_size_pct)
        pos_pct = pls.get("safe_zone_pct", config.safe_zone_pct)
        color = pls.get("primary_color", config.primary_color)

        font_size = max(1, round(config.video_height * size_pct / 100))
        margin_v = max(0, round(config.video_height * pos_pct / 100))

        styles[lang] = _make_style(config, margin_v, font_size, color)
    return styles


def build_ass(
    segments: list[dict],
    config: SubtitleConfig | None = None,
    output_path: str | Path | None = None,
) -> str:
    if config is None:
        config = SubtitleConfig()

    # Per-language styles (works for single and multi)
    lang_styles = _compute_stacked_styles(config)

    lines: list[str] = []

    lines.append("[Script Info]")
    lines.append("ScriptType: v4.00+")
    lines.append(f"PlayResX: {config.video_width}")
    lines.append(f"PlayResY: {config.video_height}")
    lines.append("WrapStyle: 0")
    lines.append("ScaledBorderAndShadow: yes")
    lines.append("")

    lines.append("[V4+ Styles]")
    lines.append(
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding"
    )
    for lang, style in lang_styles.items():
        name = LANG_STYLE_NAMES.get(lang, lang.upper())
        lines.append(_build_style_line(name, style, is_zh=(lang == "zh")))
    lines.append("")

    lines.append("[Events]")
    lines.append("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text")

    text_keys = {"pt": "text_pt", "en": "text_en", "zh": "text_zh"}

    for seg in segments:
        start = format_time(seg["start"])
        end = format_time(seg["end"])
        for lang in config.languages:
            key = text_keys.get(lang, f"text_{lang}")
            text = seg.get(key, "").strip()
            if not text:
                continue
            style_name = LANG_STYLE_NAMES.get(lang, lang.upper())
            text_wrapped = wrap_text(text, config.max_chars_per_line)
            lines.append(
                f"Dialogue: 0,{start},{end},{style_name},,0,0,0,,{text_wrapped}"
            )

    content = "\n".join(lines) + "\n"

    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8-sig")

    return content
