import io
import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

from services.server import (
    MAX_FILES_PER_UPLOAD,
    MAX_UPLOAD_FILE_BYTES,
    _resolve_user_upload_path,
    app,
    get_current_user,
    quota_service,
    runner,
)


@pytest.fixture(autouse=True)
def bypass_auth_and_quota():
    app.dependency_overrides[get_current_user] = lambda: "test-user"
    with patch.object(quota_service, "reserve_quota"):
        yield
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_chat_endpoint_success():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post(
            "/api/chat",
            json={"message": "Reply with the exact word PONG and nothing else.", "session_id": "test-session"},
        )

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data.get("response"), str)
    assert len(data["response"]) > 0


@pytest.mark.asyncio
async def test_upload_endpoint_validation():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        files = [("files", ("test.txt", b"not an image", "text/plain"))]
        response = await ac.post("/api/upload", files=files)

    assert response.status_code == 400
    assert "must be an image" in response.json()["detail"]


@pytest.mark.asyncio
async def test_upload_endpoint_success():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        gif_data = (
            b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff"
            b"!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01"
            b"\x00\x00\x02\x02D\x01\x00;"
        )
        files = [("files", ("test.gif", gif_data, "image/gif"))]
        response = await ac.post("/api/upload", files=files)

    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) == 1
    assert "artifact_id" in data["results"][0]
    assert "file://" not in data["message"]


@pytest.mark.asyncio
async def test_upload_rejects_oversized_file():
    oversized = b"x" * (MAX_UPLOAD_FILE_BYTES + 1)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post(
            "/api/upload",
            files=[("files", ("huge.jpg", oversized, "image/jpeg"))],
        )
    assert response.status_code == 413


@pytest.mark.asyncio
async def test_upload_rejects_too_many_files():
    files = [("files", (f"img{i}.jpg", b"abc", "image/jpeg")) for i in range(MAX_FILES_PER_UPLOAD + 1)]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/upload", files=files)
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_upload_isolated_per_user():
    gif_data = (
        b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff"
        b"!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01"
        b"\x00\x00\x02\x02D\x01\x00;"
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/upload", files=[("files", ("private.gif", gif_data, "image/gif"))])

    assert response.status_code == 200
    artifact_id = response.json()["results"][0]["artifact_id"]
    assert _resolve_user_upload_path("test-user", artifact_id) is not None
    assert _resolve_user_upload_path("other-user", artifact_id) is None
    assert _resolve_user_upload_path("test-user", "../server.py") is None


def test_quota_validate_limits_blocks_batch_bypass():
    with pytest.raises(Exception) as exc_info:
        quota_service._validate_limits(
            global_data={"image_count": 0},
            user_data={"image_count": 8},
            image_count=5,
            chat_count=0,
        )
    assert getattr(exc_info.value, "status_code", None) == 429


@pytest.mark.asyncio
async def test_health_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_artifact_path_traversal_blocked():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/artifacts/..%2Fserver.py")
    assert response.status_code in (400, 404)


@pytest.mark.asyncio
async def test_static_artifacts_endpoint():
    artifact_id = "11111111-2222-4333-8444-555555555555.jpg"
    artifact_content = b"fake jpeg data"
    target = Path("uploads") / artifact_id
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(artifact_content)

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(f"/api/artifacts/{artifact_id}")

        assert response.status_code == 200
        assert response.content == artifact_content
    finally:
        target.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_live_e2e_upload_frame_and_fetch_artifact():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(120, 160, 200)).save(buf, format="JPEG", quality=80)
    img_bytes = buf.getvalue()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        upload_resp = await ac.post(
            "/api/upload",
            files=[("files", ("sample.jpg", img_bytes, "image/jpeg"))],
        )
        assert upload_resp.status_code == 200
        upload_msg = upload_resp.json()["message"]

        chat_resp = await ac.post(
            "/api/chat",
            json={
                "message": f"{upload_msg}\nFrame this single image with full_frame=False right now without asking questions.",
                "session_id": "test-live-e2e",
            },
        )
        assert chat_resp.status_code == 200
        reply = chat_resp.json()["response"]

        match = re.search(r"([0-9a-f\-]{36}\.jpg)", reply)
        assert match is not None, f"Expected framed artifact ID in reply, got: {reply}"
        generated_id = match.group(1)

        artifact_resp = await ac.get(f"/api/artifacts/{generated_id}")
        assert artifact_resp.status_code == 200
        framed_img = Image.open(io.BytesIO(artifact_resp.content))
        assert framed_img.size == (1080, 1350)


def _parse_sse_events(body: str) -> list[tuple[str, dict]]:
    parsed: list[tuple[str, dict]] = []
    for frame in body.strip().split("\n\n"):
        if frame.strip():
            event_name = "message"
            data_str = ""
            for line in frame.splitlines():
                if line.startswith("event:"):
                    event_name = line.split(":", 1)[1].strip()
                elif line.startswith("data:"):
                    data_str = line.split(":", 1)[1].strip()
            if data_str:
                parsed.append((event_name, json.loads(data_str)))
    return parsed


@pytest.mark.asyncio
async def test_chat_stream_emits_tool_status_and_done():
    async def fake_run_async(**_kwargs):
        yield SimpleNamespace(
            get_function_calls=lambda: [
                SimpleNamespace(name="frame_tool", args={"images": ["a.jpg", "b.jpg"]})
            ],
            get_function_responses=lambda: [],
            is_final_response=lambda: False,
            content=None,
        )
        yield SimpleNamespace(
            get_function_calls=lambda: [],
            get_function_responses=lambda: [SimpleNamespace(name="frame_tool")],
            is_final_response=lambda: False,
            content=None,
        )
        yield SimpleNamespace(
            get_function_calls=lambda: [],
            get_function_responses=lambda: [],
            is_final_response=lambda: True,
            content=SimpleNamespace(parts=[SimpleNamespace(text="All framed!")]),
        )

    with patch.object(runner, "run_async", side_effect=fake_run_async):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/chat/stream",
                json={"message": "Frame these", "session_id": "test-sse"},
            )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _parse_sse_events(response.text)
    status_messages = [payload["message"] for name, payload in events if name == "status"]
    assert "Creating collage #1 (2 photos)..." in status_messages
    assert "Reviewing framed images..." in status_messages
    assert events[-1] == ("done", {"response": "All framed!"})


@pytest.mark.asyncio
async def test_chat_stream_maps_errors_to_sse_error_event():
    async def failing_run_async(**_kwargs):
        raise RuntimeError("429 RESOURCE_EXHAUSTED")
        yield  # pragma: no cover

    with patch.object(runner, "run_async", side_effect=failing_run_async):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/chat/stream",
                json={"message": "Frame these", "session_id": "test-sse-err"},
            )

    assert response.status_code == 200
    events = _parse_sse_events(response.text)
    assert events[-1][0] == "error"
    assert events[-1][1]["status"] == 429
