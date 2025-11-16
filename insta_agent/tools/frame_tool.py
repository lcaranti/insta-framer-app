from typing import List
from PIL import Image
import io
import base64

from google.adk.tools import ToolContext

from insta_agent.services.artifact_service import artifact_service

# TODO
# PASS THE INFO AS TOOL CONTEXT OF THE IMAGE
# SAVE THE IMAGE IN A CALLBACK TO THE CONTEXT

def frame_tool(tool_context: ToolContext, images: List[str], full_frame: bool = False) -> str:
    """
    A tool that frames one or more images and returns a single JPG image.

    Args:
        images: A list of one or more base64 encoded images to be framed.
        full_frame: If true, creates a full frame image.

    Returns:
        A string indicating the artifact ID of the generated image.
    """
    if not images:
        raise ValueError("At least one image is required for framing.")

    decoded_images = []
    for img_str in images:
        # Remove the data URL prefix (e.g., "data:image/png;base64,")
        if "," in img_str:
            img_str = img_str.split(',')[1]
        
        # Add padding if needed
        missing_padding = len(img_str) % 4
        if missing_padding:
            img_str += '=' * (4 - missing_padding)
        
        decoded_images.append(Image.open(io.BytesIO(base64.b64decode(img_str))))

    # This is a placeholder for the actual framing logic.
    # For now, it creates a white image with the dimensions of the first input image.
    first_image = decoded_images[0]
    width, height = first_image.size
    
    # Create a new blank image
    output_image = Image.new('RGB', (width, height), 'white')

    # In a real implementation, you would composite the images here
    # based on the `full_frame` flag and other parameters.

    # Save the output image to a byte buffer as a JPG
    img_byte_arr = io.BytesIO()
    output_image.save(img_byte_arr, format='JPEG')
    img_bytes = img_byte_arr.getvalue()

    # Save the resulting image to the artifact service
    artifact_id = artifact_service.save_artifact(img_bytes)

    return f"Framed image saved as artifact with ID: {artifact_id}"
