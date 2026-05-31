from app.subtitle_builder import (
    SubtitleConfig,
    SubtitleStyle,
    build_ass,
    color_to_ass,
    format_time,
)


SAMPLE_SEGMENTS = [
    {
        "start": 0.0,
        "end": 2.5,
        "text_pt": "Olá, tudo bem?",
        "text_en": "Hello, how are you?",
        "text_zh": "你好，你好吗？",
    },
    {
        "start": 2.5,
        "end": 5.0,
        "text_pt": "Hoje vamos falar sobre tecnologia.",
        "text_en": "Today we will talk about technology.",
        "text_zh": "今天我们来聊聊技术。",
    },
]


class TestFormatTime:
    def test_zero(self):
        assert format_time(0.0) == "0:00:00.00"

    def test_seconds(self):
        assert format_time(5.5) == "0:00:05.50"

    def test_minutes(self):
        assert format_time(65.5) == "0:01:05.50"

    def test_hours(self):
        assert format_time(3661.25) == "1:01:01.25"

    def test_negative(self):
        assert format_time(-1.0) == "0:00:00.00"

    def test_rounding(self):
        result = format_time(1.999)
        assert result == "0:00:02.00" or result == "0:00:01.99"


class TestColorToAss:
    def test_white(self):
        assert color_to_ass("#FFFFFF") == "&H00FFFFFF"

    def test_red(self):
        assert color_to_ass("#FF0000") == "&H000000FF"

    def test_green(self):
        assert color_to_ass("#00FF00") == "&H0000FF00"

    def test_blue(self):
        assert color_to_ass("#0000FF") == "&H00FF0000"

    def test_no_hash(self):
        assert color_to_ass("FF0000") == "&H000000FF"

    def test_invalid_length(self):
        assert color_to_ass("#FFF") == "&H00FFFFFF"


class TestBuildAss:
    def test_single_language(self):
        config = SubtitleConfig(languages=["pt"])
        result = build_ass(SAMPLE_SEGMENTS, config)

        assert "[Script Info]" in result
        assert "[V4+ Styles]" in result
        assert "[Events]" in result
        assert "Style: PT," in result
        assert "Dialogue:" in result
        assert "Olá, tudo bem?" in result
        assert "Hello" not in result

    def test_multi_language(self):
        config = SubtitleConfig(languages=["pt", "en", "zh"])
        result = build_ass(SAMPLE_SEGMENTS, config)

        assert "Style: PT," in result
        assert "Style: EN," in result
        assert "Style: ZH," in result
        assert "Olá, tudo bem?" in result
        assert "Hello, how are you?" in result
        assert "你好，你好吗？" in result

    def test_dialogue_count_multi(self):
        config = SubtitleConfig(languages=["pt", "en", "zh"])
        result = build_ass(SAMPLE_SEGMENTS, config)

        dialogue_lines = [l for l in result.split("\n") if l.startswith("Dialogue:")]
        assert len(dialogue_lines) == 6  # 2 segments * 3 languages

    def test_dialogue_count_single(self):
        config = SubtitleConfig(languages=["en"])
        result = build_ass(SAMPLE_SEGMENTS, config)

        dialogue_lines = [l for l in result.split("\n") if l.startswith("Dialogue:")]
        assert len(dialogue_lines) == 2

    def test_empty_text_skipped(self):
        segments = [{"start": 0, "end": 1, "text_pt": "Oi", "text_en": "", "text_zh": ""}]
        config = SubtitleConfig(languages=["pt", "en", "zh"])
        result = build_ass(segments, config)

        dialogue_lines = [l for l in result.split("\n") if l.startswith("Dialogue:")]
        assert len(dialogue_lines) == 1

    def test_play_res(self):
        config = SubtitleConfig(video_width=1080, video_height=1920)
        result = build_ass(SAMPLE_SEGMENTS, config)

        assert "PlayResX: 1080" in result
        assert "PlayResY: 1920" in result

    def test_write_file(self, tmp_path):
        output = tmp_path / "test.ass"
        config = SubtitleConfig(languages=["pt"])
        build_ass(SAMPLE_SEGMENTS, config, output)

        assert output.exists()
        content = output.read_text(encoding="utf-8-sig")
        assert "Olá, tudo bem?" in content

    def test_zh_uses_noto_font(self):
        config = SubtitleConfig(languages=["zh"], font_name="Arial")
        result = build_ass(SAMPLE_SEGMENTS, config)

        assert "Noto Sans CJK SC" in result

    def test_default_config(self):
        result = build_ass(SAMPLE_SEGMENTS)
        assert "[Script Info]" in result
        assert "Dialogue:" in result
