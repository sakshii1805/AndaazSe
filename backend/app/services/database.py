from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import get_settings
from app.models.schemas import RecipeRecord, RecordingRecord, utc_now_iso

logger = logging.getLogger(__name__)


class DatabaseService:
    """MongoDB persistence with automatic local JSON repository fallback for seamless local demos."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.data_dir = Path(self.settings.local_data_dir).resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.recordings_file = self.data_dir / "recordings.json"
        self.recipes_file = self.data_dir / "recipes.json"
        self._lock = threading.RLock()

        self.backend = "local_json"
        self._mongo_db = None

        if self.settings.mongo_configured:
            try:
                from pymongo import MongoClient

                client = MongoClient(self.settings.mongodb_uri, serverSelectionTimeoutMS=2500)
                client.admin.command("ping")
                self._mongo_db = client[self.settings.mongodb_db_name]
                self.backend = "mongodb"
                logger.info("Connected to MongoDB database: %s", self.settings.mongodb_db_name)
            except Exception as exc:
                logger.warning("MongoDB unavailable, falling back to local JSON store: %s", exc)
                self.backend = "local_json"

        self._ensure_json_files()

    def _ensure_json_files(self) -> None:
        for file_path in (self.recordings_file, self.recipes_file):
            if not file_path.exists():
                file_path.write_text("{}", encoding="utf-8")

    def _read_json(self, path: Path) -> Dict[str, Any]:
        try:
            raw = path.read_text(encoding="utf-8")
            return json.loads(raw) if raw.strip() else {}
        except Exception:
            return {}

    def _write_json(self, path: Path, payload: Dict[str, Any]) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    # --- Recordings ---
    def save_recording(self, recording: RecordingRecord) -> RecordingRecord:
        recording.updated_at = utc_now_iso()
        data = recording.model_dump()
        if self.backend == "mongodb" and self._mongo_db is not None:
            self._mongo_db.recordings.replace_one({"id": recording.id}, data, upsert=True)
            return recording

        with self._lock:
            store = self._read_json(self.recordings_file)
            store[recording.id] = data
            self._write_json(self.recordings_file, store)
        return recording

    def get_recording(self, recording_id: str) -> Optional[RecordingRecord]:
        if self.backend == "mongodb" and self._mongo_db is not None:
            doc = self._mongo_db.recordings.find_one({"id": recording_id}, {"_id": 0})
            return RecordingRecord(**doc) if doc else None

        with self._lock:
            store = self._read_json(self.recordings_file)
            doc = store.get(recording_id)
            return RecordingRecord(**doc) if doc else None

    def list_recordings(self) -> List[RecordingRecord]:
        if self.backend == "mongodb" and self._mongo_db is not None:
            docs = list(self._mongo_db.recordings.find({}, {"_id": 0}).sort("created_at", -1))
            return [RecordingRecord(**d) for d in docs]

        with self._lock:
            store = self._read_json(self.recordings_file)
            items = [RecordingRecord(**d) for d in store.values()]
            items.sort(key=lambda r: r.created_at, reverse=True)
            return items

    # --- Recipes ---
    def save_recipe(self, recipe: RecipeRecord) -> RecipeRecord:
        recipe.updated_at = utc_now_iso()
        data = recipe.model_dump()
        if self.backend == "mongodb" and self._mongo_db is not None:
            self._mongo_db.recipes.replace_one({"id": recipe.id}, data, upsert=True)
            return recipe

        with self._lock:
            store = self._read_json(self.recipes_file)
            store[recipe.id] = data
            self._write_json(self.recipes_file, store)
        return recipe

    def get_recipe(self, recipe_id: str) -> Optional[RecipeRecord]:
        if self.backend == "mongodb" and self._mongo_db is not None:
            doc = self._mongo_db.recipes.find_one({"id": recipe_id}, {"_id": 0})
            return RecipeRecord(**doc) if doc else None

        with self._lock:
            store = self._read_json(self.recipes_file)
            doc = store.get(recipe_id)
            return RecipeRecord(**doc) if doc else None

    def list_recipes(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        cook_name: Optional[str] = None,
        language: Optional[str] = None,
    ) -> List[RecipeRecord]:
        if self.backend == "mongodb" and self._mongo_db is not None:
            docs = list(self._mongo_db.recipes.find({}, {"_id": 0}).sort("created_at", -1))
            recipes = [RecipeRecord(**d) for d in docs]
        else:
            with self._lock:
                store = self._read_json(self.recipes_file)
                recipes = [RecipeRecord(**d) for d in store.values()]
                recipes.sort(key=lambda r: r.created_at, reverse=True)

        if search:
            q = search.strip().lower()
            recipes = [
                r
                for r in recipes
                if q in r.title.lower()
                or q in r.introduction.lower()
                or q in r.cook_name.lower()
                or any(q in i.name.lower() for i in r.ingredients)
                or any(q in t.lower() for t in r.tags)
            ]
        if category and category.lower() != "all":
            recipes = [r for r in recipes if r.category.lower() == category.lower()]
        if cook_name and cook_name.lower() != "all":
            recipes = [r for r in recipes if r.cook_name.lower() == cook_name.lower()]
        if language and language.lower() != "all":
            recipes = [r for r in recipes if r.language.lower() == language.lower()]
        return recipes

    def delete_recipe(self, recipe_id: str) -> bool:
        if self.backend == "mongodb" and self._mongo_db is not None:
            res = self._mongo_db.recipes.delete_one({"id": recipe_id})
            return res.deleted_count > 0

        with self._lock:
            store = self._read_json(self.recipes_file)
            if recipe_id not in store:
                return False
            del store[recipe_id]
            self._write_json(self.recipes_file, store)
            return True

    def count_recipes(self) -> int:
        if self.backend == "mongodb" and self._mongo_db is not None:
            return self._mongo_db.recipes.count_documents({})
        with self._lock:
            return len(self._read_json(self.recipes_file))


_db_service: Optional[DatabaseService] = None


def get_db_service() -> DatabaseService:
    global _db_service
    if _db_service is None:
        _db_service = DatabaseService()
    return _db_service
