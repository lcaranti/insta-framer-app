import base64
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from services.gemini_service import CurationResult, PageLayout, TokenUsage
from services.pricing import estimate_cost_usd_micros
from services.server import (
    MAX_HISTORY_TURNS,
    MAX_IMAGE_BYTES,
    MAX_TEXT_CHARS,
    app,
    get_current_user,
    quota_service,
)


@pytest.fixture(autouse=True)
def bypass_auth_and_quota():
    app.dependency_overrides[get_current_user] = lambda: "test-user"
    with patch.object(quota_service, "reserve_quota"):
        yield
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_health_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_endpoint_reserves_combined_quota_and_records_tokens():
    async def fake_curate(*_args, usage_tracker: TokenUsage, **_kwargs):
        usage_tracker.input_tokens = 2_500
        usage_tracker.output_tokens = 350
        return CurationResult(
            feedback="Solid cover.",
            pages=[PageLayout(full_frame=True, images=["img-1"])],
        )

    b64_img = base64.b64encode(b"\xff\xd8\xff\xd9").decode()
    with (
        patch("services.server.curate_photos", side_effect=fake_curate),
        patch.object(quota_service, "reserve_quota") as reserve_quota,
        patch.object(quota_service, "record_usage") as record_usage,
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/chat",
                json={
                    "message": "Analyze",
                    "images": [
                        {
                            "id": "img-1",
                            "filename": "photo.jpg",
                            "orientation": "horizontal",
                            "mime_type": "image/jpeg",
                            "data_b64": b64_img,
                        }
                    ],
                },
            )

    assert response.status_code == 200
    assert response.json() == {
        "feedback": "Solid cover.",
        "pages": [{"full_frame": True, "images": ["img-1"]}],
    }
    reserve_quota.assert_called_once_with("test-user", image_count=1, chat_count=1)
    record_usage.assert_called_once()
    uid, input_tokens, output_tokens, _cost = record_usage.call_args.args
    assert (uid, input_tokens, output_tokens) == ("test-user", 2_500, 350)


@pytest.mark.asyncio
async def test_endpoint_rejects_oversized_history_and_images():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        too_many_turns = await ac.post(
            "/api/chat",
            json={
                "message": "hi",
                "history": [{"role": "user", "text": "x"}] * (MAX_HISTORY_TURNS + 1),
            },
        )
        assert too_many_turns.status_code == 422

        oversized_turn = await ac.post(
            "/api/chat",
            json={
                "message": "hi",
                "history": [{"role": "user", "text": "x" * (MAX_TEXT_CHARS + 1)}],
            },
        )
        assert oversized_turn.status_code == 400

        oversized_img = await ac.post(
            "/api/chat",
            json={
                "message": "Analyze",
                "images": [
                    {
                        "id": "img-1",
                        "filename": "huge.jpg",
                        "orientation": "horizontal",
                        "data_b64": base64.b64encode(b"a" * (MAX_IMAGE_BYTES + 1)).decode(),
                    }
                ],
            },
        )
        assert oversized_img.status_code == 413

        bad_b64 = await ac.post(
            "/api/chat",
            json={
                "message": "Analyze",
                "images": [
                    {
                        "id": "img-1",
                        "filename": "bad.jpg",
                        "orientation": "horizontal",
                        "data_b64": "!!!not-base64!!!",
                    }
                ],
            },
        )
        assert bad_b64.status_code == 400


@pytest.mark.asyncio
async def test_endpoint_still_answers_when_usage_recording_fails():
    async def fake_curate(*_args, usage_tracker: TokenUsage, **_kwargs):
        usage_tracker.input_tokens = 10
        usage_tracker.output_tokens = 5
        return CurationResult(feedback="Hello", pages=[])

    with (
        patch("services.server.curate_photos", side_effect=fake_curate),
        patch.object(quota_service, "_get_client", side_effect=RuntimeError("firestore down")),
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/chat", json={"message": "hi"})

    assert response.status_code == 200
    assert response.json() == {"feedback": "Hello", "pages": []}


def test_quota_validate_limits_blocks_batch_bypass():
    with pytest.raises(Exception) as exc_info:
        quota_service._validate_limits(
            global_data={"image_count": 0},
            user_data={"image_count": 8},
            image_count=5,
            chat_count=0,
        )
    assert getattr(exc_info.value, "status_code", None) == 429


def test_estimate_cost_usd_micros_uses_model_price_and_high_fallback():
    assert estimate_cost_usd_micros("gemini-3.5-flash-lite", 1_000_000, 0) == 300_000
    assert estimate_cost_usd_micros("gemini-3.5-flash-lite", 0, 1_000) == 2_500
    assert estimate_cost_usd_micros("unknown-model", 1_000_000, 0) == 1_500_000


def test_get_usage_sums_month_and_reports_today():
    today_id = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    fake_client = MagicMock()
    fake_client.get_all.return_value = [
        SimpleNamespace(id=today_id, exists=True, to_dict=lambda: {
            "image_count": 7, "chat_count": 3, "input_tokens": 100, "output_tokens": 20, "cost_usd_micros": 80,
        }),
        SimpleNamespace(id="earlier-day", exists=True, to_dict=lambda: {
            "image_count": 9, "input_tokens": 50, "output_tokens": 10, "cost_usd_micros": 40,
        }),
        SimpleNamespace(id="missing-day", exists=False, to_dict=lambda: None),
    ]

    with patch.object(quota_service, "_get_client", return_value=fake_client):
        usage = quota_service.get_usage("test-user")

    assert usage["today"]["images_used"] == 7
    assert usage["today"]["chats_used"] == 3
    assert usage["month"] == {"input_tokens": 150, "output_tokens": 30, "cost_usd_micros": 120}


@pytest.mark.asyncio
async def test_live_chat_structured_output():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post(
            "/api/chat",
            json={"message": "Reply with the exact word PONG in feedback and an empty pages list."},
        )

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data.get("feedback"), str)
    assert len(data["feedback"]) > 0
    assert data.get("pages") == []
