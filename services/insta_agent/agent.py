import hashlib
import os
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.llm_agent import Agent
from google.adk.models import LlmRequest, LlmResponse
from google.adk.models.google_llm import Gemini
from google.genai.types import GenerateContentConfig, HttpRetryOptions, Part, ThinkingConfig

from .tools.frame_tool import frame_tool


async def _handle_image_upload(
    part: Part,
    callback_context: CallbackContext,
    existing_artifacts: set[str],
) -> list[Part]:
    artifact_id = _make_artifact_id(part)

    # Deduplicate saves across multi-turn requests when ADK replays session history.
    if artifact_id not in existing_artifacts:
        await callback_context.save_artifact(filename=artifact_id, artifact=part)
        existing_artifacts.add(artifact_id)

    return [
        type(part)(text=f"[Uploaded Image] artifact_id: {artifact_id}"),
        part,
    ]


def _make_artifact_id(part: Part) -> str:
    """Derives a deterministic artifact ID from content so identical uploads deduplicate."""
    name = getattr(part.inline_data, "display_name", "image") or "image"
    data = part.inline_data.data
    digest = hashlib.sha256(name.encode() + data).hexdigest()[:16]
    ext = part.inline_data.mime_type.split("/")[-1]
    return f"usr_img_{digest}.{ext}"


async def before_model_callback(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> LlmResponse | None:
    existing_artifacts = set(await callback_context.list_artifacts())

    for content in llm_request.contents:
        if content.parts:
            modified_parts: list[Part] = []
            for part in content.parts:
                if getattr(part, "inline_data", None):
                    modified_parts.extend(await _handle_image_upload(part, callback_context, existing_artifacts))
                else:
                    modified_parts.append(part)
            content.parts = modified_parts


class InstaFramerAgent(Agent):
    pass


def _build_generate_config() -> GenerateContentConfig | None:
    # Unset means "use the model's default"; not every model accepts every level.
    thinking_level = os.environ.get("GEMINI_THINKING_LEVEL", "").strip().upper()
    if thinking_level:
        return GenerateContentConfig(thinking_config=ThinkingConfig(thinking_level=thinking_level))
    else:
        return None


# Firebase Hosting cuts requests off at 60s, so retries must stay short: one
# 503 "high demand" retry is worth it, a long exponential backoff is not.
_RETRY_OPTIONS = HttpRetryOptions(
    attempts=3,
    initial_delay=2,
    max_delay=6,
    http_status_codes=[500, 502, 503, 504],
)


root_agent = InstaFramerAgent(
    model=Gemini(
        model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        retry_options=_RETRY_OPTIONS,
    ),
    generate_content_config=_build_generate_config(),
    name="root_agent",
    description="A helpful assistant for user questions.",
    instruction="""
You are a helpful social media assistant/artist to help me organize my photography posts on my instagram account. 
Your task is to take as input a set of images, and create an engaging post. 
When you get a list of images, do the following:
1. Decide which pictures to keep and which ones to discard. If any should be improved, tell me to edit some further. Be brutally honest. 
2. Once the images are good, decide how to organize them into pages. The post should always start with a full-size photo, preferrably 5x4. Then it should proceed with a certain number of images, arranged with a white background (i.e. 2 or 3 or 4 per page). 
   IMPORTANT CONSTRAINT: When grouping 2 or 3 images for the same page, they MUST share the same orientation. They must be either ALL horizontal/square OR ALL vertical. Do not mix landscape and portrait images on the same page, as the framing tool will reject them.
3. Once decided the order and framing, send each image (or set of images) for each page of the post to the frame_tool.
   When the user uploads an image, you will see it tagged as:
   [Uploaded Image] artifact_id: <id>
   Use this artifact_id string when passing the image to the tool. Do NOT guess or fabricate artifact IDs.
   If you have an image URL, pass the URL string directly.
4. Check if the final result is good enough. If not, re-iterate with the frame_tool, repeating step 3, until your artistic creativity is satisfied. You can pass the artifact ID returned by the previous step back to the frame_tool if needed.
5. Return the framed images to the user by returning EXACTLY the string `artifact_id: <id>` for each generated image. Do NOT use Markdown image syntax (e.g. `![alt](id)`) to display images.
6. If the user explicitly asks for a caption or hashtags, generate a simple, short, professional Instagram caption and relevant hashtags for the images you just framed.
    """,
    tools=[frame_tool],
    before_model_callback=before_model_callback,
)
