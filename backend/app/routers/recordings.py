from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, RedirectResponse

from app.agents.orchestrator import AndaazAgentOrchestrator, build_initial_stages
from app.config import get_settings
from app.models.schemas import (
    DemoSessionRequest,
    ProcessRecordingRequest,
    RecordingRecord,
    RecordingStatus,
)
from app.services.database import get_db_service
from app.services.storage import get_storage_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/recordings", tags=["recordings"])

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac", ".weba"}
ALLOWED_EXTENSIONS = ALLOWED_VIDEO_EXTENSIONS | ALLOWED_AUDIO_EXTENSIONS

CHUNK_SIZE = 1024 * 1024  # 1 MB streaming chunks for large video uploads


def _detect_media_type(filename: str, content_type: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in ALLOWED_VIDEO_EXTENSIONS:
        return "video"
    if ext in ALLOWED_AUDIO_EXTENSIONS:
        return "audio"
    if content_type.startswith("video/"):
        return "video"
    if content_type.startswith("audio/"):
        return "audio"
    return "unknown"


@router.get("", response_model=List[RecordingRecord])
def list_recordings() -> List[RecordingRecord]:
    db = get_db_service()
    return db.list_recordings()


@router.post("/upload", response_model=RecordingRecord, status_code=status.HTTP_201_CREATED)
async def upload_recording(
    file: UploadFile = File(...),
    title_hint: Optional[str] = Form(default=None),
    cook_name: str = Form(default="Dadi"),
    language_hint: str = Form(default="hinglish"),
) -> RecordingRecord:
    """Stream-upload a cooking video or audio file with validation and size enforcement."""
    settings = get_settings()
    storage = get_storage_service()
    db = get_db_service()

    original_name = Path(file.filename or "recording.webm").name
    ext = Path(original_name).suffix.lower()
    content_type = file.content_type or "application/octet-stream"

    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file type '{ext}'. Upload video ({', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}) "
                f"or audio ({', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))})."
            ),
        )

    media_type = _detect_media_type(original_name, content_type)
    if media_type == "unknown":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not verify uploaded file as video or audio.",
        )

    recording_id = f"rec-{uuid.uuid4().hex[:10]}"
    staging_dir = Path(settings.local_storage_dir).resolve() / "_staging"
    staging_dir.mkdir(parents=True, exist_ok=True)
    staged_path = staging_dir / f"{recording_id}{ext or ('.webm' if media_type == 'video' else '.wav')}"

    total_bytes = 0
    try:
        with staged_path.open("wb") as out:
            while True:
                chunk = await file.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
                    )
                out.write(chunk)
    except HTTPException:
        if staged_path.exists():
            staged_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        if staged_path.exists():
            staged_path.unlink(missing_ok=True)
        logger.exception("Upload failed")
        raise HTTPException(status_code=500, detail=f"Failed to save upload: {exc}")
    finally:
        await file.close()

    if total_bytes == 0:
        staged_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty. Please choose a valid recording.",
        )

    backend, storage_key, media_url = storage.save_upload(
        recording_id=recording_id,
        filename=original_name,
        content_type=content_type,
        source_path=staged_path,
    )

    recording = RecordingRecord(
        id=recording_id,
        filename=original_name,
        content_type=content_type,
        media_type=media_type,
        size_bytes=total_bytes,
        storage_backend=backend,
        storage_key=storage_key,
        media_url=media_url,
        title_hint=title_hint.strip() if title_hint else None,
        cook_name=(cook_name or "Dadi").strip() or "Dadi",
        language_hint=(language_hint or "hinglish").lower(),
        status=RecordingStatus.UPLOADED,
        stages=build_initial_stages((cook_name or "Dadi").strip() or "Dadi"),
    )
    db.save_recording(recording)
    return recording


@router.post("/demo-session", response_model=RecordingRecord, status_code=status.HTTP_201_CREATED)
def create_demo_session(payload: DemoSessionRequest, background_tasks: BackgroundTasks) -> RecordingRecord:
    """Launch a realistic sample cooking session (Dadi's Gajar Ka Halwa) through all 5 agents."""
    db = get_db_service()
    recording_id = f"demo-{uuid.uuid4().hex[:8]}"
    cook = (payload.cook_name or "Dadi").strip() or "Dadi"
    recording = RecordingRecord(
        id=recording_id,
        filename="dadi_gajar_ka_halwa_session.mp4",
        content_type="video/mp4",
        media_type="video",
        size_bytes=24_800_000,
        duration_seconds=210.0,
        storage_backend="demo",
        storage_key=f"demo/{recording_id}.mp4",
        media_url="",
        title_hint=f"{cook}'s Gajar Ka Halwa",
        cook_name=cook,
        language_hint="hinglish",
        is_demo=True,
        status=RecordingStatus.QUEUED,
        processing_mode="demo",
        stages=build_initial_stages(cook),
    )
    db.save_recording(recording)

    orchestrator = AndaazAgentOrchestrator()
    background_tasks.add_task(
        orchestrator.run_pipeline,
        recording_id=recording_id,
        title_hint=recording.title_hint,
        cook_name=cook,
        language_hint="hinglish",
        use_demo_mode=True,
    )
    return recording


@router.post("/process", response_model=RecordingRecord)
def process_recording(payload: ProcessRecordingRequest, background_tasks: BackgroundTasks) -> RecordingRecord:
    """Start the 5-agent Strands AI workflow in the background."""
    db = get_db_service()
    recording = db.get_recording(payload.recording_id)
    if not recording:
        raise HTTPException(status_code=404, detail="Recording not found.")

    if payload.title_hint:
        recording.title_hint = payload.title_hint.strip()
    if payload.cook_name:
        recording.cook_name = payload.cook_name.strip()
    if payload.language_hint:
        recording.language_hint = payload.language_hint.lower()

    recording.status = RecordingStatus.QUEUED
    recording.progress_percent = 2
    recording.error_message = None
    recording.stages = build_initial_stages(recording.cook_name)
    db.save_recording(recording)

    orchestrator = AndaazAgentOrchestrator()
    background_tasks.add_task(
        orchestrator.run_pipeline,
        recording_id=recording.id,
        title_hint=payload.title_hint,
        cook_name=payload.cook_name,
        language_hint=payload.language_hint,
        use_demo_mode=payload.use_demo_mode,
    )
    return recording


@router.get("/{recording_id}/status", response_model=RecordingRecord)
def get_recording_status(recording_id: str) -> RecordingRecord:
    db = get_db_service()
    recording = db.get_recording(recording_id)
    if not recording:
        raise HTTPException(status_code=404, detail="Recording not found.")
    return recording


@router.get("/{recording_id}/transcript")
def get_recording_transcript(recording_id: str):
    db = get_db_service()
    recording = db.get_recording(recording_id)
    if not recording:
        raise HTTPException(status_code=404, detail="Recording not found.")
    return {
        "recording_id": recording.id,
        "cook_name": recording.cook_name,
        "language_hint": recording.language_hint,
        "segments": [s.model_dump() for s in recording.transcript],
    }


@router.get("/{recording_id}/media")
def stream_recording_media(recording_id: str):
    db = get_db_service()
    storage = get_storage_service()
    recording = db.get_recording(recording_id)
    if not recording:
        raise HTTPException(status_code=404, detail="Recording not found.")

    if recording.storage_backend == "s3":
        presigned = storage.get_presigned_url(recording.storage_key)
        if presigned:
            return RedirectResponse(url=presigned)

    local_path = storage.get_local_path(recording.storage_key)
    if not local_path or not local_path.exists():
        raise HTTPException(status_code=404, detail="Media file not found on storage.")
    return FileResponse(path=str(local_path), media_type=recording.content_type, filename=recording.filename)


@router.get("/{recording_id}/frames/{filename}")
def get_extracted_frame(recording_id: str, filename: str):
    settings = get_settings()
    safe_name = Path(filename).name
    frame_path = (Path(settings.frames_dir).resolve() / recording_id / safe_name).resolve()
    frames_root = Path(settings.frames_dir).resolve()
    if frames_root not in frame_path.parents or not frame_path.exists():
        raise HTTPException(status_code=404, detail="Frame not found.")
    return FileResponse(path=str(frame_path), media_type="image/jpeg")
