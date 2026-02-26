"""Tests for before_model_callback artifact deduplication logic."""

import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


# --- Lightweight fakes to avoid importing the full ADK stack ---

class FakePart:
    """Mimics google.genai.types.Part with inline_data or text."""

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
    name = "test_image"
    data = payload
    digest = hashlib.sha256(name.encode() + data).hexdigest()[:16]
    return f"usr_img_{digest}.png"


def _build_callback_context(existing_artifact_keys: list[str] | None = None):
    """Create a mock CallbackContext with controllable list_artifacts/save_artifact."""
    ctx = MagicMock()
    ctx.list_artifacts = AsyncMock(return_value=existing_artifact_keys or [])
    ctx.save_artifact = AsyncMock(return_value=0)
    return ctx


def _build_llm_request(contents: list[FakeContent]):
    return SimpleNamespace(contents=contents)


# --- Import the function under test ---
# We need to patch the import so it doesn't pull in the full ADK agent module
# which requires model credentials, etc.
# Instead we import just the function from the source file.

import importlib
import sys
from unittest.mock import MagicMock as _MagicMock

# Stub out heavy ADK imports so we can import agent.py in isolation
_adk_stubs = {
    "google": _MagicMock(),
    "google.adk": _MagicMock(),
    "google.adk.agents": _MagicMock(),
    "google.adk.agents.llm_agent": _MagicMock(),
    "google.adk.agents.callback_context": _MagicMock(),
    "google.adk.tools": _MagicMock(),
    "google.genai": _MagicMock(),
    "google.genai.types": _MagicMock(),
    "insta_agent.tools": _MagicMock(),
    "insta_agent.tools.frame_tool": _MagicMock(),
}

# Temporarily inject stubs, import the module, then restore
_saved = {}
for mod_name, stub in _adk_stubs.items():
    _saved[mod_name] = sys.modules.get(mod_name)
    sys.modules[mod_name] = stub

# Force re-import
if "insta_agent.agent" in sys.modules:
    del sys.modules["insta_agent.agent"]

import importlib.util, pathlib

_spec = importlib.util.spec_from_file_location(
    "insta_agent.agent",
    pathlib.Path(__file__).resolve().parent.parent / "services" / "insta_agent" / "agent.py",
)
_mod = importlib.util.module_from_spec(_spec)

# Patch hashlib into the module namespace (it imports it at top level)
import hashlib as _hashlib
_mod.hashlib = _hashlib
_spec.loader.exec_module(_mod)

before_model_callback = _mod.before_model_callback

# Restore original modules
for mod_name, original in _saved.items():
    if original is None:
        sys.modules.pop(mod_name, None)
    else:
        sys.modules[mod_name] = original


# --- Tests ---

@pytest.mark.asyncio
async def test_new_image_is_saved_and_noted():
    """First time seeing an image → save artifact + append system note."""
    payload = b"image-bytes-abc"
    part = _make_image_part(payload)
    content = FakeContent(parts=[part])
    ctx = _build_callback_context(existing_artifact_keys=[])
    req = _build_llm_request([content])

    await before_model_callback(ctx, req)

    expected_id = _artifact_id_for(payload)
    ctx.save_artifact.assert_called_once_with(filename=expected_id, artifact=part)

    # A system note should have been appended
    text_parts = [p for p in content.parts if getattr(p, 'text', None)]
    assert len(text_parts) == 1
    assert f"[Uploaded Image] artifact_id: {expected_id}" in text_parts[0].text


@pytest.mark.asyncio
async def test_already_saved_image_is_skipped():
    """Image whose artifact ID already exists → no save, but note IS injected."""
    payload = b"image-bytes-abc"
    artifact_id = _artifact_id_for(payload)

    part = _make_image_part(payload)
    content = FakeContent(parts=[part])
    ctx = _build_callback_context(existing_artifact_keys=[artifact_id])
    req = _build_llm_request([content])

    await before_model_callback(ctx, req)

    ctx.save_artifact.assert_not_called()

    # Note IS appended so the LLM knows the artifact ID (notes are ephemeral)
    text_parts = [p for p in content.parts if getattr(p, 'text', None)]
    assert len(text_parts) == 1
    assert f"[Uploaded Image] artifact_id: {artifact_id}" in text_parts[0].text


@pytest.mark.asyncio
async def test_mixed_new_and_existing_images():
    """Two images in the request: one already saved, one new."""
    old_payload = b"old-image"
    new_payload = b"new-image"
    old_id = _artifact_id_for(old_payload)

    old_part = _make_image_part(old_payload)
    new_part = _make_image_part(new_payload)
    content = FakeContent(parts=[old_part, new_part])
    ctx = _build_callback_context(existing_artifact_keys=[old_id])
    req = _build_llm_request([content])

    await before_model_callback(ctx, req)

    # Only the new image should be saved
    new_id = _artifact_id_for(new_payload)
    ctx.save_artifact.assert_called_once_with(filename=new_id, artifact=new_part)


@pytest.mark.asyncio
async def test_duplicate_image_in_same_request_saved_once():
    """Same image appearing in multiple content blocks → saved only once."""
    payload = b"duplicate-image"
    part1 = _make_image_part(payload)
    part2 = _make_image_part(payload)
    content1 = FakeContent(parts=[part1])
    content2 = FakeContent(parts=[part2])
    ctx = _build_callback_context(existing_artifact_keys=[])
    req = _build_llm_request([content1, content2])

    await before_model_callback(ctx, req)

    # Should only save once even though it appears twice
    assert ctx.save_artifact.call_count == 1


@pytest.mark.asyncio
async def test_simulated_multi_turn_dedup():
    """Simulates two turns: turn 1 saves, turn 2 should skip save but still note.
    
    This is the actual bug scenario — the callback fires again with the
    same image in history, but list_artifacts now returns it as existing.
    The note must still be injected because ADK rebuilds the request fresh.
    """
    payload = b"multi-turn-image"
    artifact_id = _artifact_id_for(payload)

    # Turn 1: no existing artifacts
    part_t1 = _make_image_part(payload)
    content_t1 = FakeContent(parts=[part_t1])
    ctx_t1 = _build_callback_context(existing_artifact_keys=[])
    req_t1 = _build_llm_request([content_t1])

    await before_model_callback(ctx_t1, req_t1)
    ctx_t1.save_artifact.assert_called_once()

    # Turn 2: ADK rebuilds the request from session history (no system notes),
    # but list_artifacts now returns the artifact we saved in turn 1.
    part_t2 = _make_image_part(payload)  # same bytes, fresh Part object
    content_t2 = FakeContent(parts=[part_t2])
    ctx_t2 = _build_callback_context(existing_artifact_keys=[artifact_id])
    req_t2 = _build_llm_request([content_t2])

    await before_model_callback(ctx_t2, req_t2)

    # Turn 2 must NOT save again
    ctx_t2.save_artifact.assert_not_called()

    # Note IS injected so the LLM still knows the artifact ID
    text_parts = [p for p in content_t2.parts if getattr(p, 'text', None)]
    assert len(text_parts) == 1
    assert f"[Uploaded Image] artifact_id: {artifact_id}" in text_parts[0].text


@pytest.mark.asyncio
async def test_no_inline_data_is_noop():
    """Content with only text parts → nothing happens."""
    part = FakePart(text="hello")
    content = FakeContent(parts=[part])
    ctx = _build_callback_context()
    req = _build_llm_request([content])

    await before_model_callback(ctx, req)

    ctx.save_artifact.assert_not_called()
