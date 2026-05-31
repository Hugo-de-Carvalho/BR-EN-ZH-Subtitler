from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from app.api import app


client = TestClient(app)


def test_index_returns_html():
    res = client.get("/")
    assert res.status_code == 200
    assert "Legendador" in res.text


def test_fonts_endpoint():
    res = client.get("/api/fonts")
    assert res.status_code == 200
    fonts = res.json()
    assert isinstance(fonts, list)
    assert any(f["name"] == "Arial" for f in fonts)


def test_upload_no_file():
    res = client.post("/api/upload")
    assert res.status_code == 422


def test_get_project_not_found():
    res = client.get("/api/project/nonexistent")
    assert res.status_code == 404


@patch("app.api.renderer.get_video_info")
def test_upload_success(mock_info):
    mock_info.return_value = {"width": 1080, "height": 1920, "duration": 10.0}

    with open(__file__, "rb") as f:
        res = client.post(
            "/api/upload",
            files={"file": ("test.mp4", f, "video/mp4")},
        )

    assert res.status_code == 200
    data = res.json()
    assert "project_id" in data

    project_res = client.get(f"/api/project/{data['project_id']}")
    assert project_res.status_code == 200
    assert project_res.json()["status"] == "uploaded"


def test_upload_invalid_format():
    from io import BytesIO
    res = client.post(
        "/api/upload",
        files={"file": ("test.txt", BytesIO(b"text"), "text/plain")},
    )
    assert res.status_code == 400
