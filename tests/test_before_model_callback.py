import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from services.insta_agent.agent import before_model_callback


class FakePart:
    def __init__(self, *, inline_data=None, text=None):
        self.inline_data = inline_data
        self.text = text


class FakeInlineData:
    def __init__(self, data: bytes):
        self.data = data
        self.mime_type = "image/png"
        self.display_name = "test_image"


class FakeContent:
    def __init__(self, parts: list[FakePart]):
        self.parts = parts


def _make_image_part(payload: bytes) -> FakePart:
    return FakePart(inline_data=FakeInlineData(payload))


def _artifact_id_for(payload: bytes) -> str:
    digest = hashlib.sha256(b"test_image" + payload).hexdigest()[:16]
    return f"usr_img_{digest}.png"


def _build_callback_context(existing_artifact_keys: list[str] | None = None):
    ctx = MagicMock()
    ctx.list_artifacts = AsyncMock(return_value=existing_artifact_keys or [])
    ctx.save_artifact = AsyncMock(return_value=0)
    return ctx


def _build_llm_request(contents: list[FakeContent]):
    return SimpleNamespace(contents=contents)


@pytest.mark.asyncio
async def test_new_image_is_saved_and_noted():
    payload = b"image-bytes-abc"
    part = _make_image_part(payload)
    content = FakeContent(parts=[part])
    ctx = _build_callback_context()
    req = _build_llm_request([content])

    await before_model_callback(ctx, req)

    expected_id = _artifact_id_for(payload)
    ctx.save_artifact.assert_called_once_with(filename=expected_id, artifact=part)

    text_parts = [p for p in content.parts if getattr(p, "text", None)]
    assert len(text_parts) == 1
    assert f"[Uploaded Image] artifact_id: {expected_id}" in text_parts[0].text


@pytest.mark.asyncio
async def test_already_saved_image_is_skipped():
    payload = b"image-bytes-abc"
    artifact_id = _artifact_id_for(payload)
    part = _make_image_part(payload)
    content = FakeContent(parts=[part])
    ctx = _build_callback_context(existing_artifact_keys=[artifact_id])
    req = _build_llm_request([content])

    await before_model_callback(ctx, req)

    ctx.save_artifact.assert_not_called()

    # The note must still be injected because ADK reconstructs the request without ephemeral notes.
    text_parts = [p for p in content.parts if getattr(p, "text", None)]
    assert len(text_parts) == 1
    assert f"[Uploaded Image] artifact_id: {artifact_id}" in text_parts[0].text


@pytest.mark.asyncio
async def test_mixed_new_and_existing_images():
    old_payload = b"old-image"
    new_payload = b"new-image"
    old_id = _artifact_id_for(old_payload)

    old_part = _make_image_part(old_payload)
    new_part = _make_image_part(new_payload)
    content = FakeContent(parts=[old_part, new_part])
    ctx = _build_callback_context(existing_artifact_keys=[old_id])
    req = _build_llm_request([content])

    await before_model_callback(ctx, req)

    new_id = _artifact_id_for(new_payload)
    ctx.save_artifact.assert_called_once_with(filename=new_id, artifact=new_part)


@pytest.mark.asyncio
async def test_duplicate_image_in_same_request_saved_once():
    payload = b"duplicate-image"
    content1 = FakeContent(parts=[_make_image_part(payload)])
    content2 = FakeContent(parts=[_make_image_part(payload)])
    ctx = _build_callback_context()
    req = _build_llm_request([content1, content2])

    await before_model_callback(ctx, req)

    assert ctx.save_artifact.call_count == 1


@pytest.mark.asyncio
async def test_simulated_multi_turn_dedup():
    payload = b"multi-turn-image"
    artifact_id = _artifact_id_for(payload)

    content_t1 = FakeContent(parts=[_make_image_part(payload)])
    ctx_t1 = _build_callback_context()
    await before_model_callback(ctx_t1, _build_llm_request([content_t1]))
    ctx_t1.save_artifact.assert_called_once()

    content_t2 = FakeContent(parts=[_make_image_part(payload)])
    ctx_t2 = _build_callback_context(existing_artifact_keys=[artifact_id])
    await before_model_callback(ctx_t2, _build_llm_request([content_t2]))
    ctx_t2.save_artifact.assert_not_called()

    text_parts = [p for p in content_t2.parts if getattr(p, "text", None)]
    assert len(text_parts) == 1
    assert f"[Uploaded Image] artifact_id: {artifact_id}" in text_parts[0].text


@pytest.mark.asyncio
async def test_no_inline_data_is_noop():
    content = FakeContent(parts=[FakePart(text="hello")])
    ctx = _build_callback_context()
    await before_model_callback(ctx, _build_llm_request([content]))
    ctx.save_artifact.assert_not_called()
