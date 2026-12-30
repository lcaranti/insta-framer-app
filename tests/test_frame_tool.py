import base64
import io
from unittest.mock import AsyncMock, MagicMock

import pytest
from google.genai.types import Blob, Part
from PIL import Image

from services.insta_agent.tools.frame_tool import frame_tool


def _make_jpeg_bytes(
    width: int,
    height: int,
    color: tuple[int, int, int] = (200, 50, 50),
    exif_orientation: int | None = None,
) -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    if exif_orientation is not None:
        exif = img.getexif()
        exif[0x0112] = exif_orientation
        img.save(buf, format="JPEG", exif=exif.tobytes())
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_tool_context(artifacts: dict[str, bytes] | None = None):
    store = dict(artifacts or {})
    saved: dict[str, Part] = {}

    async def load_artifact(filename: str, version: int | None = None):
        if filename in store:
            return Part(inline_data=Blob(mime_type="image/jpeg", data=store[filename]))
        return None

    async def save_artifact(filename: str, artifact: Part, custom_metadata=None):
        saved[filename] = artifact
        return 1

    ctx = MagicMock()
    ctx.load_artifact = AsyncMock(side_effect=load_artifact)
    ctx.save_artifact = AsyncMock(side_effect=save_artifact)
    return ctx, saved


@pytest.mark.asyncio
async def test_frame_tool_empty_images_returns_error():
    ctx, saved = _make_tool_context()
    res = await frame_tool(ctx, images=[])
    assert res.startswith("Error: No valid images could be decoded")
    assert saved == {}


@pytest.mark.asyncio
async def test_frame_tool_invalid_input_returns_error():
    ctx, saved = _make_tool_context()
    res = await frame_tool(ctx, images=["nonexistent_artifact_id.jpg"])
    assert res.startswith("Error: No valid images could be decoded")
    assert saved == {}


@pytest.mark.asyncio
async def test_frame_tool_full_frame_landscape_and_portrait():
    landscape = _make_jpeg_bytes(1600, 1000, color=(10, 120, 220))
    portrait = _make_jpeg_bytes(1000, 1600, color=(220, 80, 20))
    ctx, saved = _make_tool_context({"land.jpg": landscape, "port.jpg": portrait})

    res_land = await frame_tool(ctx, images=["land.jpg"], full_frame=True)
    art_id_land = res_land.split("ID: ")[1]
    img_land = Image.open(io.BytesIO(saved[art_id_land].inline_data.data))
    assert img_land.size == (1080, 1350)
    assert img_land.getpixel((10, 10))[2] > 150

    res_port = await frame_tool(ctx, images=["port.jpg"], full_frame=True)
    art_id_port = res_port.split("ID: ")[1]
    img_port = Image.open(io.BytesIO(saved[art_id_port].inline_data.data))
    assert img_port.size == (1080, 1350)
    assert img_port.getpixel((10, 10))[0] > 150


@pytest.mark.asyncio
async def test_frame_tool_single_padded_image():
    landscape = _make_jpeg_bytes(1200, 800, color=(20, 180, 60))
    ctx, saved = _make_tool_context({"img1.jpg": landscape})

    res = await frame_tool(ctx, images=["img1.jpg"], full_frame=False)
    art_id = res.split("ID: ")[1]
    out_img = Image.open(io.BytesIO(saved[art_id].inline_data.data))
    assert out_img.size == (1080, 1350)
    assert out_img.getpixel((10, 10)) == (255, 255, 255)
    assert out_img.getpixel((540, 675))[1] > 140


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [2, 3, 4])
async def test_frame_tool_multi_image_layouts_horizontal_and_vertical(count: int):
    horiz_imgs = {
        f"h{i}.jpg": _make_jpeg_bytes(800, 500, color=(40 * i, 100, 180))
        for i in range(1, count + 1)
    }
    vert_imgs = {
        f"v{i}.jpg": _make_jpeg_bytes(500, 800, color=(180, 40 * i, 100))
        for i in range(1, count + 1)
    }
    ctx, saved = _make_tool_context({**horiz_imgs, **vert_imgs})

    res_h = await frame_tool(ctx, images=list(horiz_imgs.keys()), full_frame=False)
    art_h = res_h.split("ID: ")[1]
    img_h = Image.open(io.BytesIO(saved[art_h].inline_data.data))
    assert img_h.size == (1080, 1350)

    res_v = await frame_tool(ctx, images=list(vert_imgs.keys()), full_frame=False)
    art_v = res_v.split("ID: ")[1]
    img_v = Image.open(io.BytesIO(saved[art_v].inline_data.data))
    assert img_v.size == (1080, 1350)


@pytest.mark.asyncio
async def test_frame_tool_mixed_orientation_returns_error():
    horiz = _make_jpeg_bytes(800, 500)
    vert = _make_jpeg_bytes(500, 800)
    ctx, saved = _make_tool_context({"h.jpg": horiz, "v.jpg": vert})

    res = await frame_tool(ctx, images=["h.jpg", "v.jpg"], full_frame=False)
    assert res.startswith("Error: All images on one page")
    assert saved == {}


@pytest.mark.asyncio
async def test_frame_tool_exif_orientation_transposed():
    # EXIF Orientation 6 (Rotate 90 CW) turns an 800x500 sensor image into a 500x800 portrait.
    exif_rotated_vert = _make_jpeg_bytes(800, 500, exif_orientation=6)
    true_vert = _make_jpeg_bytes(500, 800)
    ctx, saved = _make_tool_context({"exif_v.jpg": exif_rotated_vert, "true_v.jpg": true_vert})

    res = await frame_tool(ctx, images=["exif_v.jpg", "true_v.jpg"], full_frame=False)
    art_id = res.split("ID: ")[1]
    out_img = Image.open(io.BytesIO(saved[art_id].inline_data.data))
    assert out_img.size == (1080, 1350)


@pytest.mark.asyncio
async def test_frame_tool_base64_input():
    raw = _make_jpeg_bytes(600, 600, color=(90, 20, 190))
    b64_data = "data:image/jpeg;base64," + base64.b64encode(raw).decode()
    ctx, saved = _make_tool_context()

    res = await frame_tool(ctx, images=[b64_data], full_frame=False)
    art_id = res.split("ID: ")[1]
    out_img = Image.open(io.BytesIO(saved[art_id].inline_data.data))
    assert out_img.size == (1080, 1350)
