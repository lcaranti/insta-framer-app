from uuid import uuid4
from google.adk.agents.llm_agent import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents import LiveRequest
from google.adk.tools import ToolContext
from insta_agent.tools.frame_tool import frame_tool


async def before_model_callback(
    callback_context: CallbackContext, llm_request: LiveRequest
) -> None:
    """
    Scans the LLM request for inline data (images), saves them as artifacts,
    and injects a system note so the LLM knows the artifact ID to use.
    """
    for content in llm_request.contents:
        if not content.parts:
            continue
        
        # We need to iterate over a copy or use an index because we might modify parts
        for part in content.parts:
            if part.inline_data:
                # Generate a unique ID for this image
                artifact_id = str(uuid4())
                
                # Save the part (image) as an artifact
                await callback_context.save_artifact(
                    filename=artifact_id, 
                    artifact=part
                )
                
                # Inject a system note into the conversation so the model knows
                # "I have received an image, and its ID is <artifact_id>"
                # We can append a text part to this same content block
                content.parts.append(
                    type(part)(text=f"\n[System: Image saved as artifact ID: {artifact_id}]")
                )


root_agent = Agent(
    model='gemini-2.5-flash-lite',
    name='root_agent',
    description='A helpful assistant for user questions.',
    instruction="""
You are a helpful social media assistant/artist to help me organize my photography posts on my instagram account. 
Your task is to take as input a set of images, and create an engaging post. 
When you get a list of images, do the following:
1. Decide which pictures to keep and which ones to discard. If any should be improved, tell me to edit some further. Be brutally honest. 
2. Once the images are good, decide how to organize them into pages. The post should always start with a full-size 5x4 photo. Then it should with a certain number of images, arranged with a white background (i.e. 2 or 3 or 4 per page, for instance). Choose the order, framing and everything based on your artistic sense. If one or mroe pictures fall on the same page, they should have the same aspect ratio. They will be resized to be identical in appearance. 
3. Once decided the order and framing, send each image (or set of images) for each page of the post to the frame_tool. 
   - If the user uploaded an image and you have its artifact ID, pass the artifact ID string.
   - If you have an image URL, pass the URL string directly. The tool can handle URLs.
   - If you have the image data, pass it as a base64 encoded string.
   - The tool will reply with one framed image per page (as an artifact ID).
4. Check if the final result is good enough. If not, re-iterate with the frame_tool, repeating step 3, until your artistic creativity is satisfied. You can pass the artifact ID returned by the previous step back to the frame_tool if needed.
5. Return the framed images to the user. 
    """,
    tools=[frame_tool],
    before_model_callback=before_model_callback,
    before_tool_callback=debug_before_tool_callback,
)
