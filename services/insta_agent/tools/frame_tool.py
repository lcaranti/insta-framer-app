import base64
import binascii
import io
import re
import urllib.error
import urllib.request
from typing import List
from uuid import uuid4

from google.adk.tools import ToolContext
from google.genai.types import Blob, Part
from PIL import Image, ImageOps, UnidentifiedImageError

CANVAS_WIDTH = 1080
CANVAS_HEIGHT = 1350
PADDING = 50
UUID_PATTERN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def _decode_bytes(data: bytes) -> Image.Image:
    return ImageOps.exif_transpose(Image.open(io.BytesIO(data)))


async def _load_single_image(tool_context: ToolContext, img_str: str) -> Image.Image | None:
    try:
        part = await tool_context.load_artifact(filename=img_str)
        if part and part.inline_data:
            return _decode_bytes(part.inline_data.data)
    except (ValueError, OSError, UnidentifiedImageError):
        pass

    if img_str.startswith(("http://", "https://", "file://")):
        if match := UUID_PATTERN.search(img_str):
            try:
                part = await tool_context.load_artifact(filename=match.group(0))
                if part and part.inline_data:
                    return _decode_bytes(part.inline_data.data)
            except (ValueError, OSError, UnidentifiedImageError):
                pass

        try:
            with urllib.request.urlopen(img_str) as response:
                return _decode_bytes(response.read())
        except (urllib.error.URLError, ValueError, OSError, UnidentifiedImageError):
            pass

    raw_b64 = img_str.split(",", 1)[1] if "," in img_str else img_str
    missing_padding = len(raw_b64) % 4
    if missing_padding:
        raw_b64 += "=" * (4 - missing_padding)

    try:
        return _decode_bytes(base64.b64decode(raw_b64))
    except (binascii.Error, ValueError, OSError, UnidentifiedImageError):
        return None


def _paste_full_frame(canvas: Image.Image, img: Image.Image) -> None:
    img_ratio = img.width / img.height
    canvas_ratio = CANVAS_WIDTH / CANVAS_HEIGHT

    if img_ratio > canvas_ratio:
        new_height = CANVAS_HEIGHT
        new_width = int(new_height * img_ratio)
    else:
        new_width = CANVAS_WIDTH
        new_height = int(new_width / img_ratio)

    resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
    left = (new_width - CANVAS_WIDTH) // 2
    top = (new_height - CANVAS_HEIGHT) // 2
    canvas.paste(resized, (-left, -top))


def _paste_linear_stack(canvas: Image.Image, imgs: list[Image.Image]) -> None:
    count = len(imgs)
    is_horizontal = imgs[0].width >= imgs[0].height

    if is_horizontal:
        slot_width = CANVAS_WIDTH - 2 * PADDING
        slot_height = (CANVAS_HEIGHT - (count + 1) * PADDING) // count
        for idx, img in enumerate(imgs):
            img.thumbnail((slot_width, slot_height), Image.Resampling.LANCZOS)
            x = (CANVAS_WIDTH - img.width) // 2
            slot_top = PADDING + idx * (slot_height + PADDING)
            y = slot_top + (slot_height - img.height) // 2
            canvas.paste(img, (x, y))
    else:
        slot_width = (CANVAS_WIDTH - (count + 1) * PADDING) // count
        slot_height = CANVAS_HEIGHT - 2 * PADDING
        for idx, img in enumerate(imgs):
            img.thumbnail((slot_width, slot_height), Image.Resampling.LANCZOS)
            slot_left = PADDING + idx * (slot_width + PADDING)
            x = slot_left + (slot_width - img.width) // 2
            y = (CANVAS_HEIGHT - img.height) // 2
            canvas.paste(img, (x, y))


def _paste_grid_2x2(canvas: Image.Image, imgs: list[Image.Image]) -> None:
    cell_width = (CANVAS_WIDTH - 3 * PADDING) // 2
    cell_height = (CANVAS_HEIGHT - 3 * PADDING) // 2

    for idx, img in enumerate(imgs[:4]):
        img.thumbnail((cell_width, cell_height), Image.Resampling.LANCZOS)
        col, row = idx % 2, idx // 2
        slot_x = PADDING + col * (cell_width + PADDING)
        slot_y = PADDING + row * (cell_height + PADDING)
        x = slot_x + (cell_width - img.width) // 2
        y = slot_y + (cell_height - img.height) // 2
        canvas.paste(img, (x, y))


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
        A string indicating the artifact ID of the generated image, or an error
        message starting with "Error:" explaining how to fix the request.
    """
    # Invalid input is returned as text rather than raised: an exception aborts the
    # whole agent run (HTTP 500), whereas a message lets the model regroup and retry.
    decoded_images = [
        img for img_str in images if (img := await _load_single_image(tool_context, img_str)) is not None
    ]
    orientations = {img.width >= img.height for img in decoded_images}

    if decoded_images and len(orientations) == 1:
        canvas = Image.new("RGB", (CANVAS_WIDTH, CANVAS_HEIGHT), "white")

        if full_frame:
            _paste_full_frame(canvas, decoded_images[0])
        elif len(decoded_images) <= 3:
            _paste_linear_stack(canvas, decoded_images)
        else:
            _paste_grid_2x2(canvas, decoded_images)

        img_byte_arr = io.BytesIO()
        canvas.save(img_byte_arr, format="JPEG", quality=95)
        output_part = Part(inline_data=Blob(mime_type="image/jpeg", data=img_byte_arr.getvalue()))

        artifact_id = f"{uuid4()}.jpg"
        await tool_context.save_artifact(filename=artifact_id, artifact=output_part)
        return f"Framed image saved as artifact with ID: {artifact_id}"
    elif decoded_images:
        return (
            "Error: All images on one page must be either entirely horizontal/square or entirely vertical. "
            "Regroup the images by orientation and call frame_tool again."
        )
    else:
        return (
            "Error: No valid images could be decoded from the input. "
            "Use the exact artifact IDs from the [Uploaded Image] tags."
        )
