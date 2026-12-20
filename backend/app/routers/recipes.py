from __future__ import annotations

import re
import uuid
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.models.schemas import RecipeRecord, RecipeUpdateRequest
from app.services.database import get_db_service
from app.services.measurement import compute_measurement_summary
from app.services.pdf_export import generate_recipe_pdf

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


@router.get("/{recipe_id}", response_model=RecipeRecord)
def get_recipe(recipe_id: str) -> RecipeRecord:
    db = get_db_service()
    recipe = db.get_recipe(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    return recipe


@router.put("/{recipe_id}", response_model=RecipeRecord)
def update_recipe(recipe_id: str, payload: RecipeUpdateRequest) -> RecipeRecord:
    db = get_db_service()
    recipe = db.get_recipe(recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if value is not None:
            setattr(recipe, field, value)

    # Recompute honest measurement summary whenever ingredients change
    recipe.measurement_summary = compute_measurement_summary(recipe.ingredients)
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
        "share_path": f"/recipes/{recipe.id}?shared={recipe.share_token}",
    }
