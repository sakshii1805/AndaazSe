from __future__ import annotations

import logging
import re
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status

from app.config import get_settings
from app.models.schemas import (
    RecipeRecord,
    RecipeUpdateRequest,
    RecordingRecord,
    RecordingStatus,
    SubstituteResponse,
)
from app.routers.recordings import ALLOWED_EXTENSIONS, CHUNK_SIZE, _detect_media_type
from app.services.database import get_db_service
from app.services.storage import get_storage_service
from app.services.video_processor import extract_frame_at
from app.services.measurement import compute_measurement_summary
from app.services.pdf_export import generate_recipe_pdf
from app.services.substitutions import get_substitutes

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/recipes", tags=["recipes"])


@router.get("", response_model=List[RecipeRecord])
def list_recipes(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    cook_name: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
) -> List[RecipeRecord]:
    db = get_db_service()
    return db.list_recipes(search=search, category=category, cook_name=cook_name, language=language)


@router.get("/shared/{token}", response_model=RecipeRecord)
def get_shared_recipe(token: str) -> RecipeRecord:
    """Read-only lookup for family share links."""
    if len(token) < 8:
        raise HTTPException(status_code=404, detail="This share link is not valid.")
    db = get_db_service()
    for recipe in db.list_recipes():
        if recipe.share_token and recipe.share_token == token:
            return recipe
    raise HTTPException(status_code=404, detail="This share link is not valid or was removed.")


@router.get("/{recipe_id}", response_model=RecipeRecord)
def get_recipe(recipe_id: str) -> RecipeRecord:
    db = get_db_service()
    recipe = db.get_recipe(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    return recipe


@router.get("/{recipe_id}/ingredients/{ingredient_id}/substitutes", response_model=SubstituteResponse)
def ingredient_substitutes(
    recipe_id: str,
    ingredient_id: str,
    region: Optional[str] = Query(default=None, description="IN, US, UK, CA, AU, AE, EU or OTHER"),
    dietary: List[str] = Query(default=[], description="vegan, dairy_free, gluten_free, nut_free"),
) -> SubstituteResponse:
    db = get_db_service()
    recipe = db.get_recipe(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    ingredient = next((i for i in recipe.ingredients if i.id == ingredient_id), None)
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    result = get_substitutes(
        ingredient.name,
        hindi_name=ingredient.hindi_name,
        region=region,
        dietary=dietary,
        certainty=ingredient.certainty.value if hasattr(ingredient.certainty, "value") else str(ingredient.certainty),
    )
    return SubstituteResponse(ingredient_id=ingredient.id, **result)


@router.put("/{recipe_id}", response_model=RecipeRecord)
def update_recipe(recipe_id: str, payload: RecipeUpdateRequest) -> RecipeRecord:
    db = get_db_service()
    recipe = db.get_recipe(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")

    old_starts = {st.id: st.start_time for st in recipe.steps}

    # Merge the edits and re-validate, so steps and ingredients stay typed objects (not raw dicts).
    update_data = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None}
    recipe = RecipeRecord.model_validate({**recipe.model_dump(), **update_data})

    # A user-corrected step time should show the frame from that moment, not the old one.
    recording = db.get_recording(recipe.recording_id) if recipe.recording_id else None
    for st in recipe.steps:
        if st.id in old_starts and abs(st.start_time - old_starts[st.id]) > 0.5:
            if recording and recording.frames:
                nearest = min(recording.frames, key=lambda f: abs(f.timestamp - st.start_time))
                st.frame_url = nearest.image_url
            elif recording and recipe.media_type == "video":
                st.frame_url = _frame_from_video(recording, st.id, st.start_time) or st.frame_url
            st.timestamp_label = f"{int(st.start_time) // 60:02d}:{int(st.start_time) % 60:02d}"

    # Recompute honest measurement summary whenever ingredients change
    recipe.measurement_summary = compute_measurement_summary(recipe.ingredients)
    db.save_recipe(recipe)
    return recipe


def _frame_from_video(recording: RecordingRecord, step_id: str, seconds: float) -> Optional[str]:
    """Pull the frame at `seconds` out of the stored video so a corrected step shows what really happens then."""
    local_path = get_storage_service().get_local_path(recording.storage_key)
    if not local_path:
        return None
    name = f"step_{re.sub(r'[^A-Za-z0-9_-]', '', step_id)}_{int(seconds)}s.jpg"
    out_path = Path(get_settings().frames_dir).resolve() / recording.id / name
    if not extract_frame_at(local_path, seconds, out_path):
        return None
    return f"/api/recordings/{recording.id}/frames/{name}"


@router.post("/{recipe_id}/media", response_model=RecipeRecord)
async def attach_recipe_media(
    recipe_id: str,
    file: UploadFile = File(...),
    replace: bool = Query(default=False),
) -> RecipeRecord:
    """Attach an original video or audio recording to a saved recipe (for example the sample recipes).

    The recipe's step times were never matched to this file, so every step the user has not
    verified is marked as needing a check, and placeholder pictures are removed. Nothing is invented."""
    settings = get_settings()
    storage = get_storage_service()
    db = get_db_service()

    recipe = db.get_recipe(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    if recipe.media_url and not replace:
        raise HTTPException(status_code=409, detail="This recipe already has a recording attached.")

    original_name = Path(file.filename or "recording.mp4").name
    ext = Path(original_name).suffix.lower()
    content_type = file.content_type or "application/octet-stream"
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'. Please attach a video or audio recording.")
    media_type = _detect_media_type(original_name, content_type)
    if media_type == "unknown":
        raise HTTPException(status_code=400, detail="Could not verify the file as video or audio.")

    recording_id = f"rec-{uuid.uuid4().hex[:10]}"
    staging_dir = Path(settings.local_storage_dir).resolve() / "_staging"
    staging_dir.mkdir(parents=True, exist_ok=True)
    staged_path = staging_dir / f"{recording_id}{ext or ('.mp4' if media_type == 'video' else '.wav')}"

    total_bytes = 0
    try:
        with staged_path.open("wb") as out:
            while True:
                chunk = await file.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > settings.max_upload_bytes:
                    raise HTTPException(status_code=413, detail=f"File exceeds the maximum size of {settings.max_upload_size_mb} MB.")
                out.write(chunk)
    except HTTPException:
        staged_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        staged_path.unlink(missing_ok=True)
        logger.exception("Attach failed")
        raise HTTPException(status_code=500, detail=f"Failed to save the file: {exc}")
    finally:
        await file.close()

    if total_bytes == 0:
        staged_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="The file is empty. Please choose a valid recording.")

    backend, storage_key, media_url = storage.save_upload(
        recording_id=recording_id, filename=original_name, content_type=content_type, source_path=staged_path,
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
        title_hint=recipe.title,
        cook_name=recipe.cook_name,
        language_hint=recipe.language,
        status=RecordingStatus.COMPLETED,
        progress_percent=100,
        processing_mode="attached",
        recipe_id=recipe.id,
    )
    db.save_recording(recording)

    recipe.recording_id = recording.id
    recipe.media_url = media_url
    recipe.media_type = media_type
    for st in recipe.steps:
        if st.verified_by_user:
            continue
        st.alignment_status = "uncertain"
        st.alignment_confidence = min(st.alignment_confidence, 0.3)
        st.uncertainty_warning = (
            "This recording was attached after the recipe was written, so this step's time has not been "
            "matched to it. Play the recording, pause where this step happens, and set the time."
        )
        if st.frame_url and st.frame_url.startswith("/images/"):
            st.frame_url = None  # a stock picture, not a frame from this recording
    db.save_recipe(recipe)
    return recipe


@router.delete("/{recipe_id}", status_code=status.HTTP_200_OK)
def delete_recipe(recipe_id: str):
    db = get_db_service()
    deleted = db.delete_recipe(recipe_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    return {"deleted": True, "id": recipe_id}


@router.post("/{recipe_id}/export")
def export_recipe_pdf(recipe_id: str):
    db = get_db_service()
    recipe = db.get_recipe(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")

    pdf_bytes = generate_recipe_pdf(recipe)
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", recipe.title.lower()).strip("_") or "andaaz_se_recipe"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_slug}.pdf"'},
    )


@router.post("/{recipe_id}/share")
def create_share_link(recipe_id: str):
    db = get_db_service()
    recipe = db.get_recipe(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    if not recipe.share_token:
        recipe.share_token = uuid.uuid4().hex[:12]
        db.save_recipe(recipe)
    return {
        "recipe_id": recipe.id,
        "share_token": recipe.share_token,
        "share_path": f"/share/{recipe.share_token}",
    }
