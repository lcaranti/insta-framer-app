import json
import os
from typing import Literal

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

Orientation = Literal["horizontal", "vertical"]

SYSTEM_INSTRUCTION = """
You are a helpful social media assistant/artist helping organize photography posts for an Instagram account.

When given images:
1. Decide which pictures to keep and which to discard. Give specific, actionable edit advice where helpful. Be brutally honest.
2. Organize the kept images into Instagram carousel pages (1080x1350):
   - Always start with a single full-frame cover photo (`full_frame: true`, exactly 1 image).
   - Follow with pages arranged on a white background (`full_frame: false`, 1 to 4 images per page).
   - IMPORTANT CONSTRAINT: Every image on the same page MUST share the same orientation (all horizontal OR all vertical). Never mix horizontal and vertical images on the same page.
3. In `pages[].images`, reference images strictly by their exact `id` from the `[Image id=...]` tags or the known images list (never invent IDs). In `feedback` prose, refer to photos by their human-readable `filename`, not their raw `id`.
4. Format `feedback` in clean, concise Markdown with short headings and bullet points.
5. Only include an Instagram caption or hashtags if the user explicitly asks for them.
6. On follow-up requests:
   - If the user asks to change, reorder, add, remove, or re-frame pages, return the complete updated `pages` list.
   - If the user only asks a question or requests a caption/hashtags without changing the layout, return an empty `pages` list (`[]`).
""".strip()

# Firebase Hosting cuts requests off at 60s, so retries must stay short: one or two
# transient 503 retries are worth it, a long exponential backoff is not.
_RETRY_OPTIONS = types.HttpRetryOptions(
    attempts=3,
    initial_delay=2,
    max_delay=6,
    http_status_codes=[500, 502, 503, 504],
)

_client: genai.Client | None = None


class HistoryTurn(BaseModel):
    role: Literal["user", "model"]
    text: str


class ImageMeta(BaseModel):
    id: str
    filename: str
    orientation: Orientation


class DecodedImage(BaseModel):
    id: str
    filename: str
    orientation: Orientation
    mime_type: Literal["image/jpeg", "image/png", "image/webp"]
    data: bytes


class PageLayout(BaseModel):
    full_frame: bool = Field(
        description="True for a single edge-to-edge 4:5 cover photo; False for 1-4 photos arranged on a white canvas."
    )
    images: list[str] = Field(
        description="Ordered list of exact image IDs on this page (1 for full_frame, 1-4 otherwise, all same orientation)."
    )


class CurationResult(BaseModel):
    feedback: str = Field(
        description="Brutally honest photography critique or reply, formatted in clean Markdown with short headings/bullets."
    )
    pages: list[PageLayout] = Field(
        description="Ordered carousel pages to render, or [] if the user did not ask to create or modify the layout."
    )


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


def get_model_name() -> str:
    return os.environ.get("GEMINI_MODEL", "gemini-helium").strip() or "gemini-helium"


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        _client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(retry_options=_RETRY_OPTIONS),
        )
    return _client


def _resolve_thinking_level(has_images: bool, is_retry: bool = False) -> str:
    if has_images and not is_retry:
        level = os.environ.get("GEMINI_THINKING_LEVEL", "medium").strip().upper()
    else:
        level = os.environ.get("GEMINI_FOLLOWUP_THINKING_LEVEL", "low").strip().upper()
    return level


def _build_generate_config(has_images: bool, is_retry: bool = False) -> types.GenerateContentConfig:
    thinking_level = _resolve_thinking_level(has_images, is_retry=is_retry)
    thinking_config = types.ThinkingConfig(thinking_level=thinking_level) if thinking_level else None
    # Keep media_resolution consistent on retries so inline images stay at the same token cost/cache prefix.
    media_resolution = (
        os.environ.get("GEMINI_MEDIA_RESOLUTION", "MEDIA_RESOLUTION_MEDIUM").strip().upper() or None
        if has_images
        else None
    )
    return types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        thinking_config=thinking_config,
        media_resolution=media_resolution,
        response_mime_type="application/json",
        response_schema=CurationResult,
    )


def _count_usage_tokens(usage: object) -> tuple[int, int]:
    if usage is not None:
        input_tokens = (getattr(usage, "prompt_token_count", None) or 0) + (
            getattr(usage, "tool_use_prompt_token_count", None) or 0
        )
        output_tokens = (getattr(usage, "candidates_token_count", None) or 0) + (
            getattr(usage, "thoughts_token_count", None) or 0
        )
        result = (input_tokens, output_tokens)
    else:
        result = (0, 0)
    return result


def validate_pages(pages: list[PageLayout], known_orientations: dict[str, Orientation]) -> str | None:
    error: str | None = None
    for idx, page in enumerate(pages, start=1):
        if error is None:
            if not page.images or len(page.images) > 4:
                error = f"Page {idx} must contain between 1 and 4 images."
            elif page.full_frame and len(page.images) != 1:
                error = f"Page {idx} has full_frame=true and must contain exactly 1 image."
            else:
                unknown = [img_id for img_id in page.images if img_id not in known_orientations]
                if unknown:
                    error = f"Page {idx} references unknown image ID(s): {', '.join(unknown)}."
                else:
                    orientations = {known_orientations[img_id] for img_id in page.images}
                    if len(orientations) > 1:
                        error = (
                            f"Page {idx} mixes horizontal and vertical images ({', '.join(page.images)}). "
                            "All images on one page must share the same orientation."
                        )
    return error


def _build_user_parts(
    message: str,
    images: list[DecodedImage],
    known_images: list[ImageMeta],
    current_pages: list[PageLayout],
) -> list[types.Part]:
    context_lines: list[str] = []
    if known_images and not images:
        roster = ", ".join(f"{img.id} ({img.filename}, {img.orientation})" for img in known_images)
        context_lines.append(f"[Known images: {roster}]")
    if current_pages:
        layout_json = json.dumps([p.model_dump() for p in current_pages])
        context_lines.append(f"[Current framed pages: {layout_json}]")

    prompt_text = "\n".join([*context_lines, message]).strip() or "Analyze and organize these photos."
    parts: list[types.Part] = [types.Part(text=prompt_text)]

    for img in images:
        parts.append(
            types.Part(text=f"[Image id={img.id} filename={img.filename} orientation={img.orientation}]")
        )
        parts.append(types.Part(inline_data=types.Blob(mime_type=img.mime_type, data=img.data)))

    return parts


async def curate_photos(
    message: str,
    history: list[HistoryTurn],
    images: list[DecodedImage],
    known_images: list[ImageMeta],
    current_pages: list[PageLayout],
    usage_tracker: TokenUsage | None = None,
) -> CurationResult:
    known_orientations: dict[str, Orientation] = {img.id: img.orientation for img in known_images}
    for img in images:
        known_orientations[img.id] = img.orientation

    contents: list[types.Content] = [
        types.Content(role=turn.role, parts=[types.Part(text=turn.text)])
        for turn in history
    ]
    contents.append(
        types.Content(
            role="user",
            parts=_build_user_parts(message, images, known_images, current_pages),
        )
    )

    client = _get_client()
    model = get_model_name()
    has_images = bool(images)
    tracker = usage_tracker if usage_tracker is not None else TokenUsage()

    response = await client.aio.models.generate_content(
        model=model,
        contents=contents,
        config=_build_generate_config(has_images=has_images),
    )
    in_tok, out_tok = _count_usage_tokens(response.usage_metadata)
    tracker.input_tokens += in_tok
    tracker.output_tokens += out_tok

    raw_text = response.text or ""
    result = CurationResult.model_validate_json(raw_text)
    validation_error = validate_pages(result.pages, known_orientations)

    # Give the model one self-correction turn if it violates layout constraints
    # (e.g. mixing orientations or hallucinating an ID) instead of failing the request.
    if validation_error is not None:
        retry_contents = [
            *contents,
            types.Content(role="model", parts=[types.Part(text=raw_text)]),
            types.Content(
                role="user",
                parts=[
                    types.Part(
                        text=(
                            f"Your `pages` layout was invalid: {validation_error} "
                            "Please fix `pages` while keeping your feedback intact."
                        )
                    )
                ],
            ),
        ]
        retry_response = await client.aio.models.generate_content(
            model=model,
            contents=retry_contents,
            config=_build_generate_config(has_images=has_images, is_retry=True),
        )
        r_in, r_out = _count_usage_tokens(retry_response.usage_metadata)
        tracker.input_tokens += r_in
        tracker.output_tokens += r_out

        result = CurationResult.model_validate_json(retry_response.text or "")
        retry_error = validate_pages(result.pages, known_orientations)
        if retry_error is not None:
            raise ValueError(f"Model returned an invalid page layout after retry: {retry_error}")

    return result
