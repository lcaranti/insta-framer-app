import hashlib
from typing import List
from google.adk.agents.llm_agent import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents import LiveRequest
from google.genai.types import Part
from .tools.frame_tool import frame_tool


async def _handle_image_upload(part: Part, callback_context: CallbackContext, existing_artifacts: set) -> List[Part]:
    artifact_id = _make_artifact_id(part)

    # KEY: only save if not already stored — prevents re-saving on every LLM call
    if artifact_id not in existing_artifacts:
        await callback_context.save_artifact(filename=artifact_id, artifact=part)
        existing_artifacts.add(artifact_id)

    # Use type(part) to dynamically instantiate the correct Part class (handles test fakes seamlessly)
    return [
        type(part)(text=f"[Uploaded Image] artifact_id: {artifact_id}"),
        part,  # Keep inline so LLM can also visually see it
    ]

def _make_artifact_id(part: Part) -> str:
    """Stable hash-based ID derived from content — same image = same ID."""
    name = getattr(part.inline_data, 'display_name', "image") or "image"
    data = part.inline_data.data
    digest = hashlib.sha256(name.encode() + data).hexdigest()[:16]
    ext = part.inline_data.mime_type.split("/")[-1]
    return f"usr_img_{digest}.{ext}"


async def before_model_callback(
    callback_context: CallbackContext, llm_request: LiveRequest
) -> None:
    """Intercept LLM request: save new image uploads as artifacts, inject artifact ID as text."""
    existing_artifacts = set(await callback_context.list_artifacts())

    for content in llm_request.contents:
        if not content.parts:
            continue

        modified_parts = []
        for part in content.parts:
            if getattr(part, 'inline_data', None):
                processed = await _handle_image_upload(part, callback_context, existing_artifacts)
            else:
                processed = [part]
            modified_parts.extend(processed)

        content.parts = modified_parts


class InstaFramerAgent(Agent):
    """Custom agent class to ensure correct app name inference by ADK."""
    pass

root_agent = InstaFramerAgent(
    model='gemini-3-flash-preview',
    name='root_agent',
    description='A helpful assistant for user questions.',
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
    before_model_callback=before_model_callback
)
