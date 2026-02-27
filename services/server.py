from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional
import uvicorn
import io
import os
from google.genai.types import Part, Blob
from google.genai.types import Part, Blob, Content
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.adk.artifacts.file_artifact_service import FileArtifactService

# Load environment variables from insta_agent/.env if it exists
def load_env(path: str):
    if os.path.exists(path):
        with open(path, "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ[key.strip()] = value.strip()

load_env("services/insta_agent/.env")

# Patch google-genai BaseApiClient to prevent cleanup crash

# Patch google-genai BaseApiClient to prevent cleanup crash
# This addresses AttributeError: 'BaseApiClient' object has no attribute '_aiohttp_session'
import google.genai._api_client as api_client
original_aclose = api_client.BaseApiClient.aclose
async def patched_aclose(self):
    if not hasattr(self, '_aiohttp_session'):
        self._aiohttp_session = None
    return await original_aclose(self)
api_client.BaseApiClient.aclose = patched_aclose

from google.adk.apps.app import App

# Import the pre-configured agent
from services.insta_agent.agent import root_agent

# Initialize ADK App, Runner and Session Service
session_service = InMemorySessionService()
artifact_service = FileArtifactService(root_dir="uploads")
app_adk = App(
    name="insta_agent",
    root_agent=root_agent
)
runner = Runner(
    app=app_adk,
    session_service=session_service,
    artifact_service=artifact_service
)

app = FastAPI(title="Insta Framer API")

# Allow requests from the SvelteKit frontend (usually running on port 5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"], # Added * for easier testing as PWA
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.responses import FileResponse
import glob

# Serve artifacts from either the root uploads folder or the nested FileArtifactService structure
@app.get("/api/artifacts/{artifact_id}")
async def get_artifact(artifact_id: str):
    # Check root upload directory (user uploads)
    root_path = os.path.join("uploads", artifact_id)
    if os.path.exists(root_path):
        return FileResponse(root_path)

    # Check FileArtifactService directory structure (agent generated artifacts)
    search_pattern = os.path.join("uploads", "users", "*", "sessions", "*", "artifacts", artifact_id, "versions", "*", artifact_id)
    matches = glob.glob(search_pattern)
    if not matches:
        # Fallback for paths with different version numbers or extensions
        search_pattern = os.path.join("uploads", "users", "*", "sessions", "*", "artifacts", artifact_id, "versions", "*", "*")
        matches = glob.glob(search_pattern)

    if matches:
        return FileResponse(matches[0])
        
    raise HTTPException(status_code=404, detail="Artifact not found")

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = "default-session"

class ChatResponse(BaseModel):
    response: str

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """Send a message to the agent."""
    try:
        # Ensure session exists before running
        session = await session_service.get_session(
            app_name=app_adk.name,
            user_id="default_user",
            session_id=request.session_id
        )
        if not session:
            await session_service.create_session(
                app_name=app_adk.name,
                user_id="default_user",
                session_id=request.session_id
            )

        # Create a new message object
        new_message = Content(
            role='user',
            parts=[Part(text=request.message)]
        )
        
        # Run the agent via the runner
        final_text = ""
        async for event in runner.run_async(
            user_id="default_user",
            session_id=request.session_id,
            new_message=new_message
        ):
            if event.is_final_response() and event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        final_text += part.text
        
        # Fallback if no text was found (though unlikely for a successful run)
        if not final_text:
            final_text = "The agent did not return a text response."
            
        return ChatResponse(response=final_text)
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg or "quota" in error_msg.lower():
            raise HTTPException(
                status_code=429, 
                detail="Our AI model quota has been temporarily exceeded. Please wait a moment and try again."
            )
        raise HTTPException(status_code=500, detail=error_msg)

@app.post("/api/upload")
async def upload_images(files: List[UploadFile] = File(...)):
    """
    Upload images to the backend. The images will be processed and returned as artifact IDs.
    The frontend can then include these IDs in the next chat message.
    """
    results = []
    messages = []
    
    for file in files:
        if not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail=f"File {file.filename} must be an image")
            
        try:
            contents = await file.read()
            import hashlib
            digest = hashlib.sha256(file.filename.encode() + contents).hexdigest()[:16]
            ext = file.filename.split('.')[-1] if '.' in file.filename else file.content_type.split('/')[-1]
            artifact_id = f"usr_img_{digest}.{ext}"
            
            os.makedirs("uploads", exist_ok=True)
            file_path = os.path.abspath(os.path.join("uploads", artifact_id))
            
            with open(file_path, "wb") as f:
                f.write(contents)
                
            file_url = f"file://{file_path}"
            
            results.append({
                "artifact_id": artifact_id, 
                "url": file_url,
                "filename": file.filename
            })
            messages.append(f"[Uploaded Image] artifact_id: {file_url}")
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    return {
        "results": results,
        "message": "Please include this exact text in your message to use the images:\n" + "\n".join(messages)
    }

if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
