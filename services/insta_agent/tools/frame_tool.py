from typing import List
from PIL import Image
import io
import base64
from uuid import uuid4

from google.adk.tools import ToolContext


async def frame_tool(tool_context: ToolContext, images: List[str], full_frame: bool = False) -> str:
    """
    A tool that frames one or more images and returns a single JPG image.
    IMPORTANT: All images passed for a single frame must share the same orientation.
    They must be either ALL horizontal/square (aspect ratio >= 1) or ALL vertical (aspect ratio < 1).

    Args:
        images: A list of one or more images to be framed. Each image can be:
               - An artifact ID (preferred)
               - A base64 encoded string
               - An image URL (fallback)
        full_frame: If true, creates a full frame image.

    Returns:
        A string indicating the artifact ID of the generated image.
    """
    if not images:
        raise ValueError("At least one image is required for framing.")

    decoded_images = []
    for img_str in images:
        # 1. Check if it's a direct artifact ID (UUID format or our hash format) by trying to load it
        try:
            part = await tool_context.load_artifact(filename=img_str)
            if part and part.inline_data:
                decoded_images.append(Image.open(io.BytesIO(part.inline_data.data)))
                continue
            else:
                print(f"[frame_tool] load_artifact('{img_str}') returned part={part}, inline_data={getattr(part, 'inline_data', None) if part else 'N/A'}")
        except Exception as e:
            print(f"[frame_tool] load_artifact('{img_str}') raised: {type(e).__name__}: {e}")
            
        # 2. Check if it's a URL (e.g. from ADK upload)
        if img_str.startswith('http') or img_str.startswith('file://'):
            # Try to extract a UUID-like string from the URL which might be the artifact ID
            # This is a heuristic.
            try:
                import re
                uuid_pattern = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
                match = re.search(uuid_pattern, img_str)
                if match:
                    potential_id = match.group(0)
                    part = await tool_context.load_artifact(filename=potential_id)
                    if part and part.inline_data:
                        decoded_images.append(Image.open(io.BytesIO(part.inline_data.data)))
                        continue
            except Exception:
                pass
            
            # Fallback to downloading
            try:
                import urllib.request
                with urllib.request.urlopen(img_str) as response:
                    data = response.read()
                    decoded_images.append(Image.open(io.BytesIO(data)))
                continue
            except Exception as e:
                print(f"Failed to fetch image from URL {img_str}: {e}")
                # Fallthrough to base64 check

        # 3. Try base64
        # Remove the data URL prefix (e.g., "data:image/png;base64,")
        if "," in img_str:
            img_str_clean = img_str.split(',')[1]
        else:
            img_str_clean = img_str
        
        # Add padding if needed
        missing_padding = len(img_str_clean) % 4
        if missing_padding:
            img_str_clean += '=' * (4 - missing_padding)
        
        try:
            decoded_images.append(Image.open(io.BytesIO(base64.b64decode(img_str_clean))))
        except Exception as e:
            # If it failed as base64, and we haven't loaded it yet, it's likely an invalid input
            # or a very short string that looked like base64 but wasn't.
            print(f"Failed to decode image string: {img_str[:50]}... Error: {e}")
            continue

    if not decoded_images:
        raise ValueError("No valid images could be decoded from the input. Please ensure inputs are valid artifact IDs, base64 strings, or accessible URLs.")

    # Prevent visual clipping and padding distortion by enforcing consistent orientation
    is_landscape_or_square = [img.width / img.height >= 1.0 for img in decoded_images]
    if not (all(is_landscape_or_square) or not any(is_landscape_or_square)):
        raise ValueError("All images must be either entirely horizontal/square or entirely vertical.")

    # Canvas settings
    CANVAS_WIDTH = 1080
    CANVAS_HEIGHT = 1350
    PADDING = 50
    
    output_image = Image.new('RGB', (CANVAS_WIDTH, CANVAS_HEIGHT), 'white')
    
    if full_frame:
        # Use the first image and resize to fill the canvas (cover)
        img = decoded_images[0]
        img_ratio = img.width / img.height
        canvas_ratio = CANVAS_WIDTH / CANVAS_HEIGHT
        
        if img_ratio > canvas_ratio:
            # Image is wider than canvas
            new_height = CANVAS_HEIGHT
            new_width = int(new_height * img_ratio)
        else:
            # Image is taller than canvas
            new_width = CANVAS_WIDTH
            new_height = int(new_width / img_ratio)
            
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Center crop
        left = (new_width - CANVAS_WIDTH) // 2
        top = (new_height - CANVAS_HEIGHT) // 2
        output_image.paste(img, (-left, -top))
        
    else:
        num_images = len(decoded_images)
        
        if num_images == 1:
            # Center single image with padding
            img = decoded_images[0]
            target_width = CANVAS_WIDTH - 2 * PADDING
            target_height = CANVAS_HEIGHT - 2 * PADDING
            
            img.thumbnail((target_width, target_height), Image.Resampling.LANCZOS)
            
            x = (CANVAS_WIDTH - img.width) // 2
            y = (CANVAS_HEIGHT - img.height) // 2
            output_image.paste(img, (x, y))
            
        elif num_images == 2:
            is_horizontal = decoded_images[0].width / decoded_images[0].height >= 1.0
            if is_horizontal:
                img_height = (CANVAS_HEIGHT - 3 * PADDING) // 2
                target_width = CANVAS_WIDTH - 2 * PADDING
                
                y_offset = PADDING
                for img in decoded_images[:2]:
                    img.thumbnail((target_width, img_height), Image.Resampling.LANCZOS)
                    x = (CANVAS_WIDTH - img.width) // 2
                    slot_y_center = y_offset + img_height // 2
                    y = slot_y_center - img.height // 2
                    output_image.paste(img, (x, y))
                    y_offset += img_height + PADDING
            else:
                img_width = (CANVAS_WIDTH - 3 * PADDING) // 2
                target_height = CANVAS_HEIGHT - 2 * PADDING
                
                x_offset = PADDING
                for img in decoded_images[:2]:
                    img.thumbnail((img_width, target_height), Image.Resampling.LANCZOS)
                    slot_x_center = x_offset + img_width // 2
                    x = slot_x_center - img.width // 2
                    y = (CANVAS_HEIGHT - img.height) // 2
                    output_image.paste(img, (x, y))
                    x_offset += img_width + PADDING

        elif num_images == 3:
            is_horizontal = decoded_images[0].width / decoded_images[0].height >= 1.0
            if is_horizontal:
                img_height = (CANVAS_HEIGHT - 4 * PADDING) // 3
                target_width = CANVAS_WIDTH - 2 * PADDING
                
                y_offset = PADDING
                for img in decoded_images[:3]:
                    img.thumbnail((target_width, img_height), Image.Resampling.LANCZOS)
                    x = (CANVAS_WIDTH - img.width) // 2
                    slot_y_center = y_offset + img_height // 2
                    y = slot_y_center - img.height // 2
                    output_image.paste(img, (x, y))
                    y_offset += img_height + PADDING
            else:
                img_width = (CANVAS_WIDTH - 4 * PADDING) // 3
                target_height = CANVAS_HEIGHT - 2 * PADDING
                
                x_offset = PADDING
                for img in decoded_images[:3]:
                    img.thumbnail((img_width, target_height), Image.Resampling.LANCZOS)
                    slot_x_center = x_offset + img_width // 2
                    x = slot_x_center - img.width // 2
                    y = (CANVAS_HEIGHT - img.height) // 2
                    output_image.paste(img, (x, y))
                    x_offset += img_width + PADDING
                
        elif num_images >= 4:
            # 2x2 Grid (take first 4)
            cell_width = (CANVAS_WIDTH - 3 * PADDING) // 2
            cell_height = (CANVAS_HEIGHT - 3 * PADDING) // 2
            
            positions = [
                (PADDING, PADDING),
                (PADDING * 2 + cell_width, PADDING),
                (PADDING, PADDING * 2 + cell_height),
                (PADDING * 2 + cell_width, PADDING * 2 + cell_height)
            ]
            
            for i, img in enumerate(decoded_images[:4]):
                img.thumbnail((cell_width, cell_height), Image.Resampling.LANCZOS)
                
                slot_x, slot_y = positions[i]
                # Center in slot
                x = slot_x + (cell_width - img.width) // 2
                y = slot_y + (cell_height - img.height) // 2
                
                output_image.paste(img, (x, y))

    # Save the output image to a byte buffer as a JPG
    img_byte_arr = io.BytesIO()
    output_image.save(img_byte_arr, format='JPEG', quality=95)
    img_bytes = img_byte_arr.getvalue()

    # Save the resulting image to the artifact service using ToolContext
    # We generate a UUID for the output artifact.
    # Note: We construct a Part-like object or pass bytes directly if allowed. 
    # Checking save_artifact signature usually it accepts 'artifact' which can be bytes or Part.
    # If it expects a Part, we might need to construct one, but often bytes work or we can make a simple object.
    # Let's try passing bytes first or constructing a minimal structure if needed.
    # Actually, let's look at how we saved input: `await context.save_artifact(filename=..., artifact=part)`
    # The `part` there was a `Part` object from the LLM request.
    # If we pass bytes, ADK might wrap it. 
    
    from google.genai.types import Part, Blob
    # Create a Part object for the image
    # We need to know the mime type, JPEG here.
    output_part = Part(inline_data=Blob(mime_type="image/jpeg", data=img_bytes))
    
    artifact_id = str(uuid4()) + ".jpg" # Adding extension makes it friendlier
    await tool_context.save_artifact(filename=artifact_id, artifact=output_part)

    return f"Framed image saved as artifact with ID: {artifact_id}"
