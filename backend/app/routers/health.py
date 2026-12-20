from fastapi import APIRouter

from app.agents.tools import STRANDS_SDK_AVAILABLE
from app.config import get_settings
from app.models.schemas import HealthResponse
from app.services.database import get_db_service
from app.services.storage import get_storage_service
from app.services.video_processor import check_opencv_available

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    db = get_db_service()
    storage = get_storage_service()

    if STRANDS_SDK_AVAILABLE and settings.openai_configured and settings.strands_enabled:
        ai_mode = "live_strands"
    elif settings.openai_configured:
        ai_mode = "hybrid_openai"
    else:
        ai_mode = "demo"

    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        storage_backend=storage.backend,
        database_backend=db.backend,
        ai_mode=ai_mode,
        strands_sdk_available=STRANDS_SDK_AVAILABLE,
        opencv_available=check_opencv_available(),
        openai_configured=settings.openai_configured,
        s3_configured=settings.s3_configured,
        mongo_configured=settings.mongo_configured,
        extra={"max_upload_size_mb": settings.max_upload_size_mb},
    )
