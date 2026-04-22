import glob
import hashlib
import mimetypes
import os
import re
import io
from PIL import Image

import uvicorn
import google.genai._api_client as api_client
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import FileResponse
from pydantic import BaseModel
import firebase_admin
from firebase_admin import auth as firebase_auth
from google.genai.types import Part, Blob, Content
from google.adk.apps.app import App
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.adk.artifacts.file_artifact_service import FileArtifactService

from services.insta_agent.agent import root_agent
from services.quota_service import quota_service

def load_env(path: str) -> None:
    if not os.path.exists(path):
        return
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ[key.strip()] = value.strip()

load_env("services/insta_agent/.env")

# Addresses AttributeError: 'BaseApiClient' object has no attribute '_aiohttp_session' when shutting down
original_aclose = api_client.BaseApiClient.aclose
async def patched_aclose(self):
    if not hasattr(self, '_aiohttp_session'):
        self._aiohttp_session = None
    return await original_aclose(self)
api_client.BaseApiClient.aclose = patched_aclose

session_service = InMemorySessionService()
artifact_service = FileArtifactService(root_dir="uploads")
app_adk = App(name="insta_agent", root_agent=root_agent)
runner = Runner(
    app=app_adk,
    session_service=session_service,
    artifact_service=artifact_service
)

app = FastAPI(title="Margy API")

# Initialize Firebase Admin with default credentials
# This will automatically pick up Application Default Credentials on Cloud Run.
# We supply the explicit `projectId` to ensure the token Audience is strictly validated
# against the frontend's Firebase project, avoiding ADC context mismatches locally.
if not firebase_admin._apps:
    firebase_admin.initialize_app(options={
        'projectId': os.environ.get('FIREBASE_PROJECT_ID', 'project-4b7a2105-304a-45be-820')
    })

security = HTTPBearer(auto_error=False)

async def get_current_user(request: Request, cred: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """
    Validates the Firebase Auth token and attaches the user UID to request.state.
    Returns the user UID.
    """
    if not cred or not cred.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        decoded_token = firebase_auth.verify_id_token(cred.credentials)
        uid = decoded_token.get("uid")
        if not uid:
            raise ValueError("No UID found in token")
        
        request.state.uid = uid
        return uid
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


app.add_middleware(
    CORSMiddleware,
    # SvelteKit dev runs on 5173. * added for PWA testing
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/artifacts/{artifact_id}")
async def get_artifact(artifact_id: str):
    root_path = os.path.join("uploads", artifact_id)
    if os.path.exists(root_path):
        return FileResponse(root_path)

    # Search FileArtifactService layout for agent-generated artifacts
    search_pattern = os.path.join("uploads", "users", "*", "sessions", "*", "artifacts", artifact_id, "versions", "*", artifact_id)
    matches = glob.glob(search_pattern)
    if not matches:
        search_pattern = os.path.join("uploads", "users", "*", "sessions", "*", "artifacts", artifact_id, "versions", "*", "*")
        matches = glob.glob(search_pattern)

    if matches:
        return FileResponse(matches[0])
        
    raise HTTPException(status_code=404, detail="Artifact not found")


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default-session"

class ChatResponse(BaseModel):
    response: str


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, uid: str = Depends(get_current_user)):
    quota_service.check_quota(uid, check_chats=True)
    try:
        session = await session_service.get_session(
            app_name=app_adk.name,
            user_id=uid,
            session_id=request.session_id
        )
        if not session:
            await session_service.create_session(
                app_name=app_adk.name,
                user_id=uid,
                session_id=request.session_id
            )

        message_text = request.message
        file_urls = re.findall(r'file://([^\s\n]+)', message_text)
        
        # Strip injected frontend IDs to prevent conflicting artifact IDs when LLM parses inline_data
        message_text = re.sub(r'\[Uploaded Image\] artifact_id: file://[^\s\n]+', '', message_text).strip()
        
        parts = []
        if message_text:
            parts.append(Part(text=message_text))
            
        for path in file_urls:
            if not os.path.exists(path):
                continue
            
            try:
                # Downscale large images before sending them to Gemini
                # Gemini doesn't need 30MB 24MP images to analyze layout
                with Image.open(path) as img:
                    # .thumbnail natively preserves the exact aspect ratio!
                    img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
                    # Convert RGBA to RGB for JPEG compatibility
                    if img.mode in ('RGBA', 'P'):
                        img = img.convert('RGB')
                    
                    buffer = io.BytesIO()
                    img.save(buffer, format="JPEG", quality=85)
                    file_bytes = buffer.getvalue()
                    mime_type = "image/jpeg"
                
                parts.append(Part(inline_data=Blob(data=file_bytes, mime_type=mime_type)))
            except Exception as e:
                print(f"Failed to load image from {path}: {e}")

        if not parts:
            parts.append(Part(text=" "))

        new_message = Content(role='user', parts=parts)
        
        final_text = ""
        async for event in runner.run_async(
            user_id=uid,
            session_id=request.session_id,
            new_message=new_message
        ):
            if event.is_final_response() and event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        final_text += part.text
        
        # Extremely unlikely fallback, ensures a valid return per response_model
        if not final_text:
            final_text = "The agent did not return a text response."
            
        quota_service.increment_quota(uid, chat_count=1)
        
        return ChatResponse(response=final_text)

    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg or "quota" in error_msg.lower():
            raise HTTPException(
                status_code=429, 
                detail="Our AI model quota has been temporarily exceeded. Please wait a moment and try again."
            )
        if "503" in error_msg or "UNAVAILABLE" in error_msg:
            raise HTTPException(
                status_code=503, 
                detail="The AI model is experiencing a temporary spike in high demand and is unavailable. Please try again."
            )
        if "size exceeds" in error_msg.lower() or "too large" in error_msg.lower() or "400" in error_msg:
            raise HTTPException(
                status_code=413, # Payload too large
                detail="The requested image payload is too large. Please resize photos before processing."
            )
        raise HTTPException(status_code=500, detail=error_msg)


@app.post("/api/upload")
async def upload_images(files: list[UploadFile] = File(...), uid: str = Depends(get_current_user)):
    quota_service.check_quota(uid, check_images=True)
    
    results = []
    messages = []
    
    for file in files:
        if not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail=f"File {file.filename} must be an image")
            
        try:
            contents = await file.read()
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

    if results:
        quota_service.increment_quota(uid, image_count=len(results))

    return {
        "results": results,
        "message": "Please include this exact text in your message to use the images:\n" + "\n".join(messages)
    }

if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
