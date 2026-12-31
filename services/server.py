import base64
import binascii
import logging
import os
from pathlib import Path
from typing import Literal

import firebase_admin
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth
from pydantic import BaseModel, Field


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

from services.gemini_service import (
    DecodedImage,
    HistoryTurn,
    ImageMeta,
    Orientation,
    PageLayout,
    TokenUsage,
    curate_photos,
    get_model_name,
)
from services.pricing import estimate_cost_usd_micros
from services.quota_service import quota_service

logger = logging.getLogger(__name__)

# Server-side caps on client-supplied history and thumbnails prevent token-stuffing
# and memory abuse in a stateless request model.
MAX_HISTORY_TURNS = 20
MAX_TEXT_CHARS = 4_000
MAX_IMAGES_PER_REQUEST = 16
MAX_KNOWN_IMAGES = 32
MAX_CURRENT_PAGES = 16
MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_IMAGE_B64_CHARS = (MAX_IMAGE_BYTES * 4) // 3 + 4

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
    if cred and cred.credentials:
        try:
            decoded_token = firebase_auth.verify_id_token(cred.credentials)
            uid = decoded_token.get("uid")
            if uid:
                request.state.uid = uid
                return uid
            else:
                raise ValueError("No UID found in token")
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication credentials",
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


class ImageInput(BaseModel):
    id: str = Field(..., min_length=1, max_length=128)
    filename: str = Field(..., min_length=1, max_length=256)
    orientation: Orientation
    mime_type: Literal["image/jpeg", "image/png", "image/webp"] = "image/jpeg"
    data_b64: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=MAX_TEXT_CHARS)
    history: list[HistoryTurn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)
    images: list[ImageInput] = Field(default_factory=list, max_length=MAX_IMAGES_PER_REQUEST)
    known_images: list[ImageMeta] = Field(default_factory=list, max_length=MAX_KNOWN_IMAGES)
    current_pages: list[PageLayout] = Field(default_factory=list, max_length=MAX_CURRENT_PAGES)


class ChatResponse(BaseModel):
    feedback: str
    pages: list[PageLayout]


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


def _record_chat_usage(uid: str, input_tokens: int, output_tokens: int) -> None:
    if input_tokens or output_tokens:
        cost_usd_micros = estimate_cost_usd_micros(get_model_name(), input_tokens, output_tokens)
        try:
            quota_service.record_usage(uid, input_tokens, output_tokens, cost_usd_micros)
        except Exception:
            # Usage tracking is informational; a failed write must not discard an answer the user already paid quota for.
            logger.exception("Failed to record chat token usage")


def _decode_request_images(images: list[ImageInput]) -> list[DecodedImage]:
    decoded: list[DecodedImage] = []
    for img in images:
        if len(img.data_b64) > MAX_IMAGE_B64_CHARS:
            raise HTTPException(
                status_code=413,
                detail=f"Image {img.filename} exceeds the {MAX_IMAGE_BYTES // (1024 * 1024)} MB thumbnail limit.",
            )
        else:
            try:
                raw_bytes = base64.b64decode(img.data_b64, validate=True)
            except (binascii.Error, ValueError):
                raise HTTPException(status_code=400, detail=f"Image {img.filename} contains invalid base64 data.")

            if not raw_bytes:
                raise HTTPException(status_code=400, detail=f"Image {img.filename} is empty.")
            elif len(raw_bytes) > MAX_IMAGE_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=f"Image {img.filename} exceeds the {MAX_IMAGE_BYTES // (1024 * 1024)} MB thumbnail limit.",
                )
            else:
                decoded.append(
                    DecodedImage(
                        id=img.id,
                        filename=img.filename,
                        orientation=img.orientation,
                        mime_type=img.mime_type,
                        data=raw_bytes,
                    )
                )
    return decoded


def _validate_history(history: list[HistoryTurn]) -> None:
    for turn in history:
        if len(turn.text) > MAX_TEXT_CHARS:
            raise HTTPException(
                status_code=400,
                detail=f"Each history message must be at most {MAX_TEXT_CHARS} characters.",
            )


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
    _validate_history(request.history)
    decoded_images = _decode_request_images(request.images)
    quota_service.reserve_quota(uid, image_count=len(decoded_images), chat_count=1)

    usage_tracker = TokenUsage()
    try:
        result = await curate_photos(
            message=request.message,
            history=request.history,
            images=decoded_images,
            known_images=request.known_images,
            current_pages=request.current_pages,
            usage_tracker=usage_tracker,
        )
        return ChatResponse(feedback=result.feedback, pages=result.pages)
    except HTTPException:
        raise
    except Exception as e:
        _raise_mapped_chat_error(e)
    finally:
        # Record in finally so tokens spent before a mid-run failure still count toward the estimate.
        _record_chat_usage(uid, usage_tracker.input_tokens, usage_tracker.output_tokens)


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


if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
