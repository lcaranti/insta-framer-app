import glob
import hashlib
import io
import logging
import os
import re
from pathlib import Path

import firebase_admin
import uvicorn
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth
from google.adk.apps.app import App
from google.adk.artifacts.file_artifact_service import FileArtifactService
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai.types import Blob, Content, Part
from PIL import Image, ImageOps
from pydantic import BaseModel


def load_env(path: str) -> None:
    env_path = Path(path)
    if env_path.is_file():
        for raw_line in env_path.read_text().splitlines():
            line = raw_line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


load_env("services/.env")
load_env(".env")

from services.insta_agent.agent import root_agent
from services.pricing import estimate_cost_usd_micros
from services.quota_service import quota_service

logger = logging.getLogger(__name__)

UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

MAX_UPLOAD_FILE_BYTES = int(os.environ.get("MAX_UPLOAD_FILE_BYTES", str(20 * 1024 * 1024)))
MAX_FILES_PER_UPLOAD = int(os.environ.get("MAX_FILES_PER_UPLOAD", "10"))
UPLOADED_ARTIFACT_TAG_RE = re.compile(r"\[Uploaded Image\] artifact_id: (usr_img_[0-9a-f]{16}\.[a-zA-Z0-9]+)")
SAFE_EXTENSION_RE = re.compile(r"^[a-zA-Z0-9]{1,10}$")


def _get_user_upload_dir(uid: str) -> Path:
    # Hash the UID so directory names are always fixed-length hex with no path separators.
    uid_hash = hashlib.sha256(uid.encode()).hexdigest()[:32]
    return Path(UPLOAD_DIR).resolve() / "users" / uid_hash


def _resolve_user_upload_path(uid: str, artifact_id: str) -> Path | None:
    user_dir = _get_user_upload_dir(uid)
    candidate = (user_dir / artifact_id).resolve()
    if candidate.is_relative_to(user_dir) and candidate.is_file():
        resolved: Path | None = candidate
    else:
        resolved = None
    return resolved

session_service = InMemorySessionService()
artifact_service = FileArtifactService(root_dir=UPLOAD_DIR)
app_adk = App(name="insta_agent", root_agent=root_agent)
runner = Runner(
    app=app_adk,
    session_service=session_service,
    artifact_service=artifact_service,
)

app = FastAPI(title="Margy API")

# Bind projectId explicitly so token audience checks match the frontend Firebase project
# even when local gcloud ADC defaults to a different GCP project.
if not firebase_admin._apps:
    firebase_project_id = os.environ.get("FIREBASE_PROJECT_ID")
    fb_options = {"projectId": firebase_project_id} if firebase_project_id else None
    firebase_admin.initialize_app(options=fb_options)

security = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    cred: HTTPAuthorizationCredentials | None = Depends(security),
) -> str:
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


cors_origins_env = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
allowed_origins = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials="*" not in allowed_origins,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/artifacts/{artifact_id}")
async def get_artifact(artifact_id: str) -> FileResponse:
    safe_id = os.path.basename(artifact_id)
    if (
        not safe_id
        or safe_id != artifact_id
        or not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.jpg", safe_id)
    ):
        raise HTTPException(status_code=400, detail="Invalid artifact ID")

    root_path = os.path.join(UPLOAD_DIR, safe_id)
    if os.path.isfile(root_path):
        return FileResponse(root_path)

    # FileArtifactService nests artifacts under apps/{app}/users/{user}/.../versions/{ver}/{id}.
    patterns = (
        os.path.join(UPLOAD_DIR, "apps", "*", "users", "*", "sessions", "*", "artifacts", safe_id, "versions", "[0-9]*", safe_id),
        os.path.join(UPLOAD_DIR, "apps", "*", "users", "*", "artifacts", safe_id, "versions", "[0-9]*", safe_id),
    )
    matches = sorted(match for pattern in patterns for match in glob.glob(pattern))
    if matches:
        return FileResponse(matches[-1])

    raise HTTPException(status_code=404, detail="Artifact not found")


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default-session"


class ChatResponse(BaseModel):
    response: str


class TodayUsage(BaseModel):
    images_used: int
    images_limit: int
    chats_used: int
    chats_limit: int


class MonthUsage(BaseModel):
    input_tokens: int
    output_tokens: int
    cost_usd: float


class UsageResponse(BaseModel):
    today: TodayUsage
    month: MonthUsage


def _count_event_tokens(event: object) -> tuple[int, int]:
    usage = getattr(event, "usage_metadata", None)
    if usage is not None:
        input_tokens = (usage.prompt_token_count or 0) + (usage.tool_use_prompt_token_count or 0)
        output_tokens = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        result = (input_tokens, output_tokens)
    else:
        result = (0, 0)
    return result


def _record_chat_usage(uid: str, input_tokens: int, output_tokens: int) -> None:
    model_name = root_agent.model if isinstance(root_agent.model, str) else ""
    cost_usd_micros = estimate_cost_usd_micros(model_name, input_tokens, output_tokens)
    try:
        quota_service.record_usage(uid, input_tokens, output_tokens, cost_usd_micros)
    except Exception:
        # Usage tracking is informational; a failed write must not discard an answer the user already paid quota for.
        logger.exception("Failed to record chat token usage")


def _encode_image_part(path: str) -> Part | None:
    # Downscale before sending to Gemini so raw 20+ MP camera uploads don't exceed request limits.
    try:
        with Image.open(path) as raw_img:
            img = ImageOps.exif_transpose(raw_img)
            img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")

            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=85)
            return Part(inline_data=Blob(data=buffer.getvalue(), mime_type="image/jpeg"))
    except Exception as e:
        print(f"Failed to load image from {path}: {e}")
        return None


def _raise_mapped_chat_error(error: Exception) -> None:
    msg = str(error)
    msg_lower = msg.lower()

    if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg_lower:
        raise HTTPException(
            status_code=429,
            detail="Our AI model quota has been temporarily exceeded. Please wait a moment and try again.",
        )
    elif "503" in msg or "UNAVAILABLE" in msg:
        raise HTTPException(
            status_code=503,
            detail="The AI model is experiencing a temporary spike in high demand and is unavailable. Please try again.",
        )
    elif "size exceeds" in msg_lower or "too large" in msg_lower or "400" in msg:
        raise HTTPException(
            status_code=413,
            detail="The requested image payload is too large. Please resize photos before processing.",
        )
    else:
        logger.exception("Unhandled error during chat invocation")
        raise HTTPException(
            status_code=500,
            detail="An internal error occurred while processing your request.",
        )


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, uid: str = Depends(get_current_user)) -> ChatResponse:
    quota_service.reserve_quota(uid, chat_count=1)
    input_tokens = 0
    output_tokens = 0
    try:
        session = await session_service.get_session(
            app_name=app_adk.name,
            user_id=uid,
            session_id=request.session_id,
        )
        if not session:
            await session_service.create_session(
                app_name=app_adk.name,
                user_id=uid,
                session_id=request.session_id,
            )

        artifact_ids = UPLOADED_ARTIFACT_TAG_RE.findall(request.message)
        # Strip upload tags so the LLM uses the canonical artifact_id injected by before_model_callback.
        message_text = UPLOADED_ARTIFACT_TAG_RE.sub("", request.message).strip()

        parts: list[Part] = [Part(text=message_text)] if message_text else []
        for artifact_id in artifact_ids:
            resolved_path = _resolve_user_upload_path(uid, artifact_id)
            if resolved_path is not None and (img_part := _encode_image_part(str(resolved_path))):
                parts.append(img_part)

        new_message = Content(role="user", parts=parts or [Part(text=" ")])

        text_chunks: list[str] = []
        async for event in runner.run_async(
            user_id=uid,
            session_id=request.session_id,
            new_message=new_message,
        ):
            event_input_tokens, event_output_tokens = _count_event_tokens(event)
            input_tokens += event_input_tokens
            output_tokens += event_output_tokens
            if event.is_final_response() and event.content and event.content.parts:
                text_chunks.extend(part.text for part in event.content.parts if part.text)

        final_text = "".join(text_chunks) or "The agent did not return a text response."
        return ChatResponse(response=final_text)
    except HTTPException:
        raise
    except Exception as e:
        _raise_mapped_chat_error(e)
    finally:
        # Record in finally so tokens spent before a mid-run failure still count toward the estimate.
        _record_chat_usage(uid, input_tokens, output_tokens)


@app.get("/api/usage", response_model=UsageResponse)
async def usage_endpoint(uid: str = Depends(get_current_user)) -> UsageResponse:
    usage = quota_service.get_usage(uid)
    month = usage["month"]
    return UsageResponse(
        today=TodayUsage(**usage["today"]),
        month=MonthUsage(
            input_tokens=month["input_tokens"],
            output_tokens=month["output_tokens"],
            cost_usd=month["cost_usd_micros"] / 1_000_000,
        ),
    )


@app.post("/api/upload")
async def upload_images(
    files: list[UploadFile] = File(...),
    uid: str = Depends(get_current_user),
) -> dict[str, object]:
    if not files or len(files) > MAX_FILES_PER_UPLOAD:
        raise HTTPException(
            status_code=400,
            detail=f"You can upload between 1 and {MAX_FILES_PER_UPLOAD} images per request.",
        )
    else:
        for file in files:
            if not (file.content_type or "").startswith("image/"):
                raise HTTPException(status_code=400, detail=f"File {file.filename} must be an image")

        file_payloads: list[tuple[UploadFile, bytes]] = []
        for file in files:
            # Read one byte past the limit so oversized uploads fail fast without exhausting container RAM.
            contents = await file.read(MAX_UPLOAD_FILE_BYTES + 1)
            if len(contents) > MAX_UPLOAD_FILE_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=f"File {file.filename} exceeds the {MAX_UPLOAD_FILE_BYTES // (1024 * 1024)} MB limit.",
                )
            file_payloads.append((file, contents))

        quota_service.reserve_quota(uid, image_count=len(file_payloads))

        results: list[dict[str, str | None]] = []
        messages: list[str] = []
        user_dir = _get_user_upload_dir(uid)
        user_dir.mkdir(parents=True, exist_ok=True)

        try:
            for file, contents in file_payloads:
                filename = file.filename or "image"
                digest = hashlib.sha256(filename.encode() + contents).hexdigest()[:16]
                raw_ext = (
                    filename.rsplit(".", 1)[-1]
                    if "." in filename
                    else (file.content_type or "image/jpeg").split("/")[-1]
                )
                ext = raw_ext.lower() if SAFE_EXTENSION_RE.fullmatch(raw_ext) else "jpg"
                artifact_id = f"usr_img_{digest}.{ext}"

                file_path = user_dir / artifact_id
                file_path.write_bytes(contents)

                results.append({"artifact_id": artifact_id, "filename": file.filename})
                messages.append(f"[Uploaded Image] artifact_id: {artifact_id}")
        except Exception:
            logger.exception("Failed to persist uploaded images")
            raise HTTPException(status_code=500, detail="Failed to store uploaded images.")

        return {
            "results": results,
            "message": "Please include this exact text in your message to use the images:\n" + "\n".join(messages),
        }


if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
