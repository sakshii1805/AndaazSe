from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.config import get_settings
from app.models.schemas import VisualFrameInfo

logger = logging.getLogger(__name__)


def format_timestamp(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def check_opencv_available() -> bool:
    try:
        import cv2  # noqa: F401
        return True
    except Exception:
        return False


def _rgb_to_hex(r: float, g: float, b: float) -> str:
    return f"#{int(max(0, min(255, r))):02x}{int(max(0, min(255, g))):02x}{int(max(0, min(255, b))):02x}"


def _classify_frame_cue(
    warmth: float,
    motion_score: float,
    brightness_delta: float,
    saturation: float,
    frame_index: int,
    total_frames: int,
) -> Tuple[str, str, float]:
    """OpenCV colour and motion can only hint at what is happening, so cap how sure we claim to be."""
    title, cue, confidence = _classify_frame_cue_raw(
        warmth, motion_score, brightness_delta, saturation, frame_index, total_frames
    )
    return title, cue, min(confidence, 0.6)


def _classify_frame_cue_raw(
    warmth: float,
    motion_score: float,
    brightness_delta: float,
    saturation: float,
    frame_index: int,
    total_frames: int,
) -> Tuple[str, str, float]:
    """Infer observable visual cooking state from CV metrics without over-claiming."""
    ratio = frame_index / max(1, total_frames - 1)

    if motion_score > 18.0 and warmth > 0.12:
        return (
            "Active stirring & roasting",
            "Noticeable movement over warm-toned ingredients suggests stirring or sautéing. Verify exact utensil action in clip.",
            0.84,
        )
    if saturation > 105 and warmth > 0.22:
        return (
            "Rich orange/red color stage",
            "Strong warm colours in this frame. What they come from was not identified.",
            0.81,
        )
    if brightness_delta > 16.0:
        return (
            "Noticeable appearance / brightness shift",
            "Frame brightness changed noticeably compared to the previous moment. The cause was not identified.",
            0.76,
        )
    if motion_score > 11.0:
        return (
            "Ingredient handling / mixing",
            "Moderate motion detected around the cooking area; likely adding, grating, or folding ingredients.",
            0.74,
        )
    if ratio < 0.2:
        return (
            "Initial setup & preparation",
            "Early frame showing kitchen setup before major heat or color transformation.",
            0.79,
        )
    if ratio > 0.8:
        return (
            "Finishing & serving stage",
            "Late session frame with calmer motion—consistent with resting, garnishing, or plating.",
            0.75,
        )
    return (
        "Gentle simmering / steady heat",
        "Relatively steady visual appearance; food may be simmering or warming evenly. Confirm via audio explanation.",
        0.70,
    )


def analyze_video_with_opencv(
    recording_id: str,
    video_path: Path,
    max_frames: int = 8,
) -> Tuple[float, List[VisualFrameInfo], Dict[str, Any]]:
    """Extract evenly spaced JPEG keyframes using OpenCV and compute visual cue metrics."""
    settings = get_settings()
    out_dir = Path(settings.frames_dir).resolve() / recording_id
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        import cv2
        import numpy as np
    except Exception as exc:
        logger.warning("OpenCV/NumPy unavailable (%s). Skipping real frame extraction.", exc)
        return 0.0, [], {"opencv_used": False, "reason": str(exc)}

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        logger.warning("OpenCV could not open media file: %s", video_path)
        return 0.0, [], {"opencv_used": False, "reason": "Could not open video stream (possibly audio-only)"}

    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = (frame_count / fps) if fps > 0 and frame_count > 0 else 0.0

    # If frame_count metadata is missing (common in browser WebM recordings), probe duration gracefully
    if frame_count <= 0:
        sampled_frames = []
        idx = 0
        while idx < max_frames * 20:
            ok, frame = cap.read()
            if not ok:
                break
            sampled_frames.append((idx, frame))
            idx += 1
        cap.release()
        if not sampled_frames:
            return 0.0, [], {"opencv_used": True, "reason": "No readable video frames found"}
        effective_fps = fps if fps > 0 else 15.0
        duration = len(sampled_frames) / effective_fps
        step = max(1, len(sampled_frames) // max_frames)
        picked = [(i / effective_fps, fr) for i, fr in sampled_frames[::step]][:max_frames]
    else:
        num_samples = min(max_frames, max(3, min(frame_count, int(math.ceil(duration / 8.0)) + 2)))
        target_indices = [
            int(round(i * (frame_count - 1) / max(1, num_samples - 1))) for i in range(num_samples)
        ]
        # Remove duplicates while preserving order
        seen = set()
        unique_indices = [i for i in target_indices if not (i in seen or seen.add(i))]
        picked = []
        for f_idx in unique_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
            ok, frame = cap.read()
            if ok and frame is not None:
                ts = f_idx / fps if fps > 0 else 0.0
                picked.append((ts, frame))
        cap.release()

    if not picked:
        return duration, [], {"opencv_used": True, "reason": "Failed to extract keyframes"}

    frames: List[VisualFrameInfo] = []
    prev_gray = None
    prev_brightness = None

    for i, (ts, frame) in enumerate(picked):
        # Resize to crisp lightweight preview keeping aspect ratio
        h, w = frame.shape[:2]
        max_w = 800
        if w > max_w:
            scale = max_w / float(w)
            resized = cv2.resize(frame, (max_w, int(h * scale)), interpolation=cv2.INTER_AREA)
        else:
            resized = frame

        filename = f"frame_{i + 1:02d}.jpg"
        dest_file = out_dir / filename
        cv2.imwrite(str(dest_file), resized, [int(cv2.IMWRITE_JPEG_QUALITY), 86])

        # Compute computer vision descriptors
        mean_bgr = resized.mean(axis=(0, 1))
        b_val, g_val, r_val = float(mean_bgr[0]), float(mean_bgr[1]), float(mean_bgr[2])
        warmth = (r_val - b_val) / 255.0

        hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
        saturation = float(hsv[:, :, 1].mean())
        brightness = float(hsv[:, :, 2].mean())
        brightness_delta = abs(brightness - prev_brightness) if prev_brightness is not None else 0.0
        prev_brightness = brightness

        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        if prev_gray is not None and prev_gray.shape == gray.shape:
            diff = cv2.absdiff(prev_gray, gray)
            motion_score = float(np.mean(diff))
        else:
            motion_score = 0.0
        prev_gray = gray

        detected_action, visual_cue, confidence = _classify_frame_cue(
            warmth=warmth,
            motion_score=motion_score,
            brightness_delta=brightness_delta,
            saturation=saturation,
            frame_index=i,
            total_frames=len(picked),
        )

        frames.append(
            VisualFrameInfo(
                frame_id=f"frm-{i + 1}",
                timestamp=round(ts, 2),
                timestamp_label=format_timestamp(ts),
                image_url=f"/api/recordings/{recording_id}/frames/{filename}",
                detected_action=detected_action,
                visual_cue=visual_cue,
                dominant_color_hex=_rgb_to_hex(r_val, g_val, b_val),
                warmth_score=round(warmth, 3),
                motion_score=round(motion_score, 2),
                confidence=round(confidence, 2),
            )
        )

    meta = {
        "opencv_used": True,
        "frames_extracted": len(frames),
        "fps": round(fps, 2),
        "duration_seconds": round(duration, 2),
    }
    return round(duration, 2), frames, meta


def extract_frame_at(video_path: Path, seconds: float, out_path: Path) -> bool:
    """Save the single frame at `seconds` as a JPEG. Returns False when it can't be done
    (OpenCV missing, audio-only file, time past the end), so callers simply show no frame."""
    try:
        import cv2
    except Exception as exc:
        logger.warning("OpenCV unavailable, cannot extract a frame (%s)", exc)
        return False

    cap = cv2.VideoCapture(str(video_path))
    try:
        if not cap.isOpened():
            return False
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, seconds) * 1000.0)
        ok, frame = cap.read()
        if not ok or frame is None:
            return False
        out_path.parent.mkdir(parents=True, exist_ok=True)
        return bool(cv2.imwrite(str(out_path), frame))
    finally:
        cap.release()
