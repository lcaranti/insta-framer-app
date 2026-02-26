import pytest
from httpx import AsyncClient, ASGITransport
from services.server import app

@pytest.mark.asyncio
async def test_chat_endpoint_success():
    """Test the /api/chat endpoint with a valid message."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post(
            "/api/chat",
            json={"message": "Hello, bot!", "session_id": "test-session"}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert "response" in data
    assert isinstance(data["response"], str)
    assert len(data["response"]) > 0

@pytest.mark.asyncio
async def test_upload_endpoint_validation():
    """Test the /api/upload endpoint with invalid file type."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        files = {"file": ("test.txt", b"not an image", "text/plain")}
        response = await ac.post("/api/upload", files=files)
    
    assert response.status_code == 400
    assert response.json()["detail"] == "File must be an image"

@pytest.mark.asyncio
async def test_upload_endpoint_success():
    """Test the /api/upload endpoint with a fake image."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Minimal valid-looking GIF header
        gif_data = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
        files = {"file": ("test.gif", gif_data, "image/gif")}
        response = await ac.post("/api/upload", files=files)
    
    assert response.status_code == 200
    data = response.json()
    assert "artifact_id" in data
    assert "url" in data
    assert data["url"].startswith("file://")

@pytest.mark.asyncio
async def test_static_artifacts_endpoint():
    """Test the /api/artifacts prefix serves static files from uploads."""
    # Ensure an artifact exists
    artifact_id = "test_static.jpg"
    artifact_content = b"fake jpeg data"
    import os
    os.makedirs("uploads", exist_ok=True)
    with open("uploads/" + artifact_id, "wb") as f:
        f.write(artifact_content)
        
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get(f"/api/artifacts/{artifact_id}")
    
    assert response.status_code == 200
    assert response.content == artifact_content
    
    # Cleanup
    if os.path.exists("uploads/" + artifact_id):
        os.remove("uploads/" + artifact_id)
