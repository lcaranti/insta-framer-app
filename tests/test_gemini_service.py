from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from services.gemini_service import (
    CurationResult,
    DecodedImage,
    HistoryTurn,
    ImageMeta,
    PageLayout,
    TokenUsage,
    curate_photos,
    validate_pages,
)


def _fake_response(result: CurationResult, prompt_tok: int, cand_tok: int, thoughts_tok: int = 0):
    return SimpleNamespace(
        text=result.model_dump_json(),
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tok,
            tool_use_prompt_token_count=0,
            candidates_token_count=cand_tok,
            thoughts_token_count=thoughts_tok,
        ),
    )


def test_validate_pages_accepts_valid_layouts():
    orientations = {"h1": "horizontal", "h2": "horizontal", "v1": "vertical"}
    pages = [
        PageLayout(full_frame=True, images=["h1"]),
        PageLayout(full_frame=False, images=["h1", "h2"]),
        PageLayout(full_frame=False, images=["v1"]),
    ]
    assert validate_pages(pages, orientations) is None


def test_validate_pages_rejects_mixed_orientation_unknown_id_and_bad_full_frame():
    orientations = {"h1": "horizontal", "v1": "vertical"}
    assert "mixes horizontal and vertical" in (
        validate_pages([PageLayout(full_frame=False, images=["h1", "v1"])], orientations) or ""
    )
    assert "unknown image ID" in (
        validate_pages([PageLayout(full_frame=True, images=["missing"])], orientations) or ""
    )
    assert "exactly 1 image" in (
        validate_pages([PageLayout(full_frame=True, images=["h1", "h1"])], orientations) or ""
    )
    assert "between 1 and 4" in (
        validate_pages([PageLayout(full_frame=False, images=[])], orientations) or ""
    )


@pytest.mark.asyncio
async def test_curate_photos_routes_thinking_level_and_media_resolution(monkeypatch):
    monkeypatch.setenv("GEMINI_THINKING_LEVEL", "medium")
    monkeypatch.setenv("GEMINI_FOLLOWUP_THINKING_LEVEL", "low")
    monkeypatch.setenv("GEMINI_MEDIA_RESOLUTION", "MEDIA_RESOLUTION_MEDIUM")

    mock_generate = AsyncMock(
        return_value=_fake_response(
            CurationResult(feedback="Great set.", pages=[PageLayout(full_frame=True, images=["img1"])]),
            prompt_tok=4_000,
            cand_tok=300,
            thoughts_tok=500,
        )
    )
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=mock_generate)))

    img = DecodedImage(id="img1", filename="a.jpg", orientation="horizontal", mime_type="image/jpeg", data=b"\xff\xd8")
    with patch("services.gemini_service._get_client", return_value=fake_client):
        tracker = TokenUsage()
        result = await curate_photos("Analyze", [], [img], [], [], usage_tracker=tracker)

    assert result.pages == [PageLayout(full_frame=True, images=["img1"])]
    assert (tracker.input_tokens, tracker.output_tokens) == (4_000, 800)
    first_cfg = mock_generate.call_args.kwargs["config"]
    assert first_cfg.thinking_config.thinking_level.value == "MEDIUM"
    assert first_cfg.media_resolution.value == "MEDIA_RESOLUTION_MEDIUM"

    # Follow-up turn without images uses the lower thinking level and omits media_resolution.
    mock_generate.reset_mock()
    mock_generate.return_value = _fake_response(CurationResult(feedback="Nice caption!", pages=[]), 400, 80, 20)
    with patch("services.gemini_service._get_client", return_value=fake_client):
        followup = await curate_photos(
            "Write a caption",
            [HistoryTurn(role="user", text="Analyze"), HistoryTurn(role="model", text="Great set.")],
            [],
            [ImageMeta(id="img1", filename="a.jpg", orientation="horizontal")],
            [PageLayout(full_frame=True, images=["img1"])],
        )

    assert followup.pages == []
    second_cfg = mock_generate.call_args.kwargs["config"]
    assert second_cfg.thinking_config.thinking_level.value == "LOW"
    assert second_cfg.media_resolution is None


@pytest.mark.asyncio
async def test_curate_photos_retries_once_on_mixed_orientation_and_sums_tokens():
    bad = CurationResult(feedback="Review", pages=[PageLayout(full_frame=False, images=["h1", "v1"])])
    fixed = CurationResult(
        feedback="Review",
        pages=[
            PageLayout(full_frame=True, images=["h1"]),
            PageLayout(full_frame=False, images=["v1"]),
        ],
    )
    mock_generate = AsyncMock(
        side_effect=[
            _fake_response(bad, prompt_tok=1_000, cand_tok=100, thoughts_tok=200),
            _fake_response(fixed, prompt_tok=1_200, cand_tok=80, thoughts_tok=50),
        ]
    )
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=mock_generate)))
    imgs = [
        DecodedImage(id="h1", filename="h.jpg", orientation="horizontal", mime_type="image/jpeg", data=b"\xff\xd8"),
        DecodedImage(id="v1", filename="v.jpg", orientation="vertical", mime_type="image/jpeg", data=b"\xff\xd8"),
    ]

    with patch("services.gemini_service._get_client", return_value=fake_client):
        tracker = TokenUsage()
        result = await curate_photos("Analyze", [], imgs, [], [], usage_tracker=tracker)

    assert len(result.pages) == 2
    assert mock_generate.call_count == 2
    # Retry uses follow-up thinking level while keeping media_resolution aligned with the inline images.
    retry_cfg = mock_generate.call_args_list[1].kwargs["config"]
    assert retry_cfg.thinking_config.thinking_level.value == "LOW"
    assert retry_cfg.media_resolution.value == "MEDIA_RESOLUTION_MEDIUM"
    assert (tracker.input_tokens, tracker.output_tokens) == (2_200, 430)
