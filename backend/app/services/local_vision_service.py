"""Local Vision AI Service using Ollama (Qwen3-VL) with adaptive multi-view cropping, caching, and resource limits."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import platform
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageStat, UnidentifiedImageError
from pydantic import BaseModel, Field

from ..config.config import settings

logger = logging.getLogger(__name__)

# Explicit processing status vocabulary aligned with Phases 6 & 7
VISION_STATUS_LOCAL_AI = "LOCAL_AI_GENERATED"
VISION_STATUS_EXTERNAL_AI = "EXTERNAL_AI_GENERATED"
VISION_STATUS_CACHED_AI = "CACHED_AI_GENERATED"
VISION_STATUS_PARTIAL = "PARTIAL_ANALYSIS"
VISION_STATUS_UNAVAILABLE = "VISION_UNAVAILABLE"
VISION_STATUS_FAILED = "PROCESSING_FAILED"

_SUPPORTED_IMAGE_FORMATS = {"PNG", "JPEG", "JPG", "WEBP", "BMP", "TIFF"}
_MEMORY_ERROR_PHRASES = (
    "out of memory",
    "cannot allocate",
    "not enough memory",
    "insufficient memory",
    "oom",
    "cudamalloc",
    "unable to allocate",
    "memory layout",
    "requires more system memory",
)

# Enforce sequential local vision inference so 16 GB RAM hosts never load multiple models concurrently
_local_inference_lock = threading.Lock()
_disk_cache_lock = threading.Lock()
_hardware_cache_lock = threading.Lock()
_hardware_cache: Optional[Tuple[float, Dict[str, Any]]] = None
_HARDWARE_CACHE_TTL_SECONDS = 300.0


class LocalVisionObservationSchema(BaseModel):
    """Strict structured visual extraction returned per product view/image."""

    object_identity_and_category: Optional[str] = None
    shape_and_structure: Optional[str] = None
    visible_proportions: Optional[str] = None
    material_appearance: Optional[str] = None
    surface_texture: Optional[str] = None
    colours_and_finishes: List[str] = Field(default_factory=list)
    decorative_elements: List[str] = Field(default_factory=list)
    manufacturing_characteristics_visible: List[str] = Field(default_factory=list)
    design_patterns: List[str] = Field(default_factory=list)
    cultural_or_artistic_features: List[str] = Field(default_factory=list)
    visible_damage_or_defects: List[str] = Field(default_factory=list)
    possible_product_variants: List[str] = Field(default_factory=list)
    packaging_visible: Optional[str] = None
    readable_text: Optional[str] = None
    model_interpretations: List[str] = Field(default_factory=list)
    speculative_inferences: List[str] = Field(default_factory=list)
    unknown_unverifiable_from_image: List[str] = Field(default_factory=list)


def _ollama_base_url() -> str:
    return (os.getenv("OLLAMA_BASE_URL") or settings.OLLAMA_BASE_URL or "http://127.0.0.1:11434").rstrip("/")


def _selected_vision_model() -> str:
    return (os.getenv("OLLAMA_VISION_MODEL") or settings.OLLAMA_VISION_MODEL or "qwen3-vl:2b").strip()


def _view_max_dim() -> int:
    raw = os.getenv("LOCAL_VISION_VIEW_MAX_DIM")
    if raw:
        try:
            return max(256, min(2048, int(raw)))
        except ValueError:
            pass
    return int(settings.LOCAL_VISION_VIEW_MAX_DIM)


def _ollama_timeout_seconds() -> float:
    raw = os.getenv("OLLAMA_TIMEOUT_SECONDS")
    if raw:
        try:
            return max(10.0, min(600.0, float(raw)))
        except ValueError:
            pass
    return float(settings.OLLAMA_TIMEOUT_SECONDS)


def _is_local_vision_enabled() -> bool:
    raw = os.getenv("LOCAL_VISION_ENABLED")
    if raw is not None:
        return raw.strip().lower() not in {"0", "false", "no", "off"}
    return bool(settings.LOCAL_VISION_ENABLED)


def _get_cache_dir() -> Path:
    raw = Path(os.getenv("LOCAL_VISION_CACHE_DIR") or settings.LOCAL_VISION_CACHE_DIR)
    if not raw.is_absolute():
        backend_root = Path(__file__).resolve().parent.parent.parent
        raw = backend_root / raw
    raw.mkdir(parents=True, exist_ok=True)
    return raw.resolve()


def _is_cache_enabled() -> bool:
    raw = os.getenv("LOCAL_VISION_CACHE_ENABLED")
    if raw is not None:
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    return bool(settings.LOCAL_VISION_CACHE_ENABLED)


def clear_local_vision_cache() -> None:
    """Clear on-disk local vision response cache (primarily for testing/maintenance)."""
    cdir = _get_cache_dir()
    with _disk_cache_lock:
        for p in cdir.glob("*.json"):
            try:
                p.unlink()
            except OSError:
                pass


def detect_hardware_profile() -> Dict[str, Any]:
    """Safely inspect CPU, RAM, OS, disk, and GPU metadata with TTL caching."""
    global _hardware_cache
    now = time.monotonic()
    with _hardware_cache_lock:
        if _hardware_cache is not None and (now - _hardware_cache[0]) < _HARDWARE_CACHE_TTL_SECONDS:
            return dict(_hardware_cache[1])

    os_name = platform.system()
    os_release = f"{platform.system()} {platform.release()} ({platform.machine()})"
    cpu_count = os.cpu_count() or 1
    total_ram_gb = None
    free_ram_gb = None
    disk_c_free_gb = None
    disk_d_free_gb = None
    gpu_name = "Unknown"
    dedicated_vram_mb: Optional[int] = None

    try:
        du_c = shutil.disk_usage("C:\\" if os_name == "Windows" else "/")
        disk_c_free_gb = round(du_c.free / (1024 ** 3), 2)
        if os_name == "Windows" and Path("D:\\").exists():
            du_d = shutil.disk_usage("D:\\")
            disk_d_free_gb = round(du_d.free / (1024 ** 3), 2)
    except OSError:
        pass

    if os_name == "Windows":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                total_ram_gb = round(stat.ullTotalPhys / (1024 ** 3), 2)
                free_ram_gb = round(stat.ullAvailPhys / (1024 ** 3), 2)
        except Exception:
            pass

    ollama_bin = shutil.which("ollama")
    if not ollama_bin and os_name == "Windows":
        for cand in (
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
            Path("C:/Program Files/Ollama/ollama.exe"),
        ):
            if cand.exists():
                ollama_bin = str(cand)
                break

    recommended_model = "qwen3-vl:2b"
    if total_ram_gb is not None and free_ram_gb is not None:
        if total_ram_gb >= 24.0 and free_ram_gb >= 10.0:
            recommended_model = "qwen3-vl:8b"
        elif total_ram_gb >= 16.0 and free_ram_gb >= 8.5:
            recommended_model = "qwen3-vl:4b"
        else:
            recommended_model = "qwen3-vl:2b"

    profile = {
        "os": os_release,
        "cpu_logical_threads": cpu_count,
        "total_ram_gb": total_ram_gb,
        "free_ram_gb": free_ram_gb,
        "disk_primary_free_gb": disk_c_free_gb,
        "disk_secondary_free_gb": disk_d_free_gb,
        "gpu_note": gpu_name,
        "dedicated_vram_mb": dedicated_vram_mb,
        "ollama_binary_found": bool(ollama_bin),
        "ollama_binary_path": ollama_bin,
        "recommended_model": recommended_model,
    }
    with _hardware_cache_lock:
        _hardware_cache = (now, dict(profile))
    return profile


def check_ollama_health(model: Optional[str] = None, *, timeout: float = 3.0) -> Dict[str, Any]:
    """Inspect local Ollama daemon availability, version, and model readiness."""
    base_url = _ollama_base_url()
    target_model = (model or _selected_vision_model()).strip()
    enabled = _is_local_vision_enabled()
    hw = detect_hardware_profile()

    if not enabled:
        return {
            "enabled": False,
            "ollama_installed": hw["ollama_binary_found"],
            "ollama_running": False,
            "ollama_version": None,
            "base_url": base_url,
            "selected_model": target_model,
            "model_installed": False,
            "installed_models": [],
            "ready": False,
            "acceleration_mode": "disabled",
            "status_reason": "Local Ollama vision analysis is disabled (LOCAL_VISION_ENABLED=false).",
            "hardware": hw,
        }

    running = False
    version = None
    installed_models: List[str] = []
    running_models: List[Dict[str, Any]] = []
    reason = None

    try:
        with httpx.Client(timeout=timeout) as client:
            ver_resp = client.get(f"{base_url}/api/version")
            if ver_resp.status_code == 200:
                running = True
                version = ver_resp.json().get("version")
            tags_resp = client.get(f"{base_url}/api/tags")
            if tags_resp.status_code == 200:
                running = True
                for m in tags_resp.json().get("models") or []:
                    if isinstance(m, dict) and m.get("name"):
                        installed_models.append(str(m["name"]))
            try:
                ps_resp = client.get(f"{base_url}/api/ps")
                if ps_resp.status_code == 200:
                    running_models = list(ps_resp.json().get("models") or [])
            except Exception:
                pass
    except Exception as exc:
        reason = f"Ollama daemon unreachable at {base_url} ({type(exc).__name__})."

    def _matches_model(candidate: str, target: str) -> bool:
        c = candidate.lower().strip()
        t = target.lower().strip()
        return c == t or (":" not in t and c == f"{t}:latest") or c.startswith(f"{t}-")

    model_installed = any(_matches_model(m, target_model) for m in installed_models)
    if running and not model_installed:
        reason = f"Model '{target_model}' is not installed in Ollama (installed: {', '.join(installed_models) or 'none'})."

    accel_mode = "unknown"
    if running:
        accel_mode = "cpu_or_vulkan_unified"
        for rm in running_models:
            vram = int(rm.get("size_vram") or 0)
            tot = int(rm.get("size") or 0)
            if vram > 0 and tot > 0:
                accel_mode = "gpu_accelerated" if vram >= tot * 0.8 else "hybrid_gpu_cpu"
            elif tot > 0:
                accel_mode = "cpu_inference"

    return {
        "enabled": True,
        "ollama_installed": hw["ollama_binary_found"] or running,
        "ollama_running": running,
        "ollama_version": version,
        "base_url": base_url,
        "selected_model": target_model,
        "model_installed": model_installed,
        "installed_models": installed_models,
        "running_models": running_models,
        "ready": bool(running and model_installed),
        "acceleration_mode": accel_mode,
        "status_reason": reason or ("Ready for local vision inference." if (running and model_installed) else "Ollama unavailable."),
        "hardware": hw,
    }


def detect_and_crop_views(
    image_path: Path,
    *,
    filename: str = "",
    max_views: Optional[int] = None,
    max_dim: Optional[int] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], Optional[str]]:
    """Inspect image safely and segment genuine multi-panel grids into cropped RGB PNG payloads.

    Returns (image_metadata, view_crops, error_message).
    Supports 1x1 standalone images as well as general CxR multi-view product grids without hardcoding 18 views.
    """
    cap_views = max_views or int(getattr(settings, "LOCAL_VISION_MAX_VIEWS_PER_IMAGE", 18))
    target_dim = max_dim or _view_max_dim()
    meta: Dict[str, Any] = {
        "filename": filename or image_path.name,
        "width": None,
        "height": None,
        "resolution": "unknown",
        "format": None,
        "color_mode": None,
        "size_bytes": image_path.stat().st_size if image_path.exists() else 0,
        "is_probable_multiview_composite": False,
        "detected_grid": None,
        "estimated_grid": None,
        "detected_view_count": 0,
    }
    if not image_path.exists():
        return meta, [], "Stored image file could not be found."

    try:
        with Image.open(image_path) as raw_img:
            fmt = (raw_img.format or "").upper()
            if fmt and fmt not in _SUPPORTED_IMAGE_FORMATS:
                return meta, [], f"Unsupported image format '{fmt}'."
            raw_img.load()
            w, h = raw_img.size
            meta["width"] = w
            meta["height"] = h
            meta["resolution"] = f"{w}x{h}"
            meta["format"] = fmt or raw_img.format
            meta["color_mode"] = raw_img.mode
            rgb = raw_img.convert("RGB")
    except UnidentifiedImageError:
        return meta, [], "Corrupt or unreadable image file."
    except Exception as exc:
        return meta, [], f"Failed to decode image ({type(exc).__name__}): {exc}"

    def _compute_dhash(img_obj: Image.Image, hash_size: int = 8) -> str:
        gray = img_obj.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
        px = list(gray.tobytes())
        bits = 0
        for row in range(hash_size):
            off = row * (hash_size + 1)
            for col in range(hash_size):
                bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
        return f"{bits:016x}"

    def _encode_crop(img_obj: Image.Image, label: str, bbox: Tuple[int, int, int, int]) -> Dict[str, Any]:
        cw, ch = img_obj.size
        resized = img_obj
        if max(cw, ch) > target_dim:
            scale = target_dim / float(max(cw, ch))
            resized = img_obj.resize((max(64, int(cw * scale)), max(64, int(ch * scale))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="PNG", optimize=True)
        raw_bytes = buf.getvalue()
        return {
            "view_index": len(views) + 1,
            "view_label": label,
            "bbox": list(bbox),
            "crop_width": resized.width,
            "crop_height": resized.height,
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "dhash": _compute_dhash(resized),
            "png_bytes": raw_bytes,
        }

    # General uniform-gutter detector for multi-view sheets (downsampled fast projection)
    views: List[Dict[str, Any]] = []
    boxes = _detect_grid_cell_boxes(rgb)
    if len(boxes) > 1:
        meta["is_probable_multiview_composite"] = True
        cols = len({b[0] for b in boxes})
        rows = len({b[1] for b in boxes})
        meta["detected_grid"] = f"{cols}x{rows}"
        meta["estimated_grid"] = f"Multi-angle studio sheet ({len(boxes)} detected panels in {cols}x{rows} grid)"
        for idx, box in enumerate(boxes[:cap_views], start=1):
            crop_img = rgb.crop(box)
            # Skip mostly blank padding cells
            st = ImageStat.Stat(crop_img.convert("L"))
            if st.stddev[0] < 3.5:
                continue
            views.append(_encode_crop(crop_img, f"Panel {idx}", box))

    if not views:
        # Standalone image (or fallback full-frame if grid split yielded nothing meaningful)
        views.append(_encode_crop(rgb, "Full Product View", (0, 0, w, h)))
        meta["detected_view_count"] = 1
    else:
        meta["detected_view_count"] = len(views)

    return meta, views, None


def _find_uniform_bands(
    profile: List[float],
    length: int,
    min_band: int,
    *,
    threshold: Optional[float] = None,
    min_gap_ratio: float = 0.008,
) -> List[Tuple[int, int]]:
    """Find contiguous foreground bands separated by uniform/low-contrast gutters."""
    if not profile:
        return []
    min_gap = max(2, int(length * min_gap_ratio))
    if threshold is None:
        s_vals = sorted(profile)
        low_v = s_vals[0]
        med_v = s_vals[len(s_vals) // 2]
        threshold = max(9.0, min(20.0, low_v + 0.30 * max(0.0, med_v - low_v)))
    active = [v >= threshold for v in profile]
    raw_spans: List[Tuple[int, int]] = []
    start: Optional[int] = None
    gap_run = 0
    for idx, is_act in enumerate(active):
        if is_act:
            if start is None:
                start = idx
            gap_run = 0
        else:
            if start is not None:
                gap_run += 1
                if gap_run >= min_gap:
                    end = idx - gap_run + 1
                    if end - start >= min_band:
                        raw_spans.append((start, end))
                    start = None
                    gap_run = 0
    if start is not None:
        end = length - gap_run
        if end - start >= min_band:
            raw_spans.append((start, end))
    return raw_spans


def _detect_grid_cell_boxes(rgb: Image.Image) -> List[Tuple[int, int, int, int]]:
    """Detect rectangular grid panels across arbitrary CxR multi-view studio sheets using edge-gradient gutters."""
    w, h = rgb.size
    if w < 360 or h < 360:
        return []
    sw = min(480, w)
    sh = max(120, int(h * (sw / float(w))))
    gray = rgb.resize((sw, sh), Image.Resampling.BILINEAR).convert("L")
    px = gray.tobytes()

    row_grads: List[float] = [0.0] * sh
    for y in range(sh):
        off = y * sw
        row = px[off : off + sw]
        s = 0
        for x in range(1, sw):
            s += abs(row[x] - row[x - 1])
        row_grads[y] = s / float(sw - 1)

    col_grads: List[float] = [0.0] * sw
    for x in range(sw):
        col = [px[y * sw + x] for y in range(sh)]
        s = 0
        for y in range(1, sh):
            s += abs(col[y] - col[y - 1])
        col_grads[x] = s / float(sh - 1)

    def _gutter_activity(grads: List[float]) -> List[float]:
        sg = sorted(grads)
        g_th = max(0.8, min(6.2, sg[0] + 0.45 * max(0.0, sg[len(sg) // 2] - sg[0])))
        # 10.0 = active foreground, 0.0 = smooth/uniform gutter
        return [0.0 if g < g_th else 10.0 for g in grads]

    y_bands = _find_uniform_bands(
        _gutter_activity(row_grads),
        sh,
        min_band=max(24, sh // 10),
        threshold=5.0,
        min_gap_ratio=0.008,
    )
    if not y_bands:
        y_bands = [(0, sh)]

    x_bands = _find_uniform_bands(
        _gutter_activity(col_grads),
        sw,
        min_band=max(20, sw // 12),
        threshold=5.0,
        min_gap_ratio=0.008,
    )
    if len(y_bands) * len(x_bands) < 2 or len(y_bands) * len(x_bands) > 36:
        return []

    sx = w / float(sw)
    sy = h / float(sh)
    boxes: List[Tuple[int, int, int, int]] = []
    for y0, y1 in y_bands:
        for x0, x1 in x_bands:
            bx0 = max(0, int(x0 * sx) - 4)
            by0 = max(0, int(y0 * sy) - 4)
            bx1 = min(w, int(x1 * sx) + 4)
            by1 = min(h, int(y1 * sy) + 4)
            if bx1 - bx0 >= 80 and by1 - by0 >= 80:
                boxes.append((bx0, by0, bx1, by1))
    return boxes


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    cleaned = (raw_text or "").strip()
    if not cleaned:
        raise ValueError("Empty response from vision model")
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    first = cleaned.find("{")
    last = cleaned.rfind("}")
    if first != -1 and last > first:
        parsed = json.loads(cleaned[first : last + 1])
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("No valid JSON object found in vision model output")


def _cache_file_for_view(view_sha256: str, model: str, role: str) -> Path:
    key = hashlib.sha256(f"v1|{model}|{role}|{view_sha256}".encode("utf-8")).hexdigest()
    return _get_cache_dir() / f"{key}.json"


def _load_cached_view(view_sha256: str, model: str, role: str) -> Optional[Dict[str, Any]]:
    if not _is_cache_enabled():
        return None
    p = _cache_file_for_view(view_sha256, model, role)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("observation"):
            return data
    except Exception:
        return None
    return None


def _save_cached_view(view_sha256: str, model: str, role: str, payload: Dict[str, Any]) -> None:
    if not _is_cache_enabled():
        return
    p = _cache_file_for_view(view_sha256, model, role)
    try:
        with _disk_cache_lock:
            p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _is_memory_error_text(msg: str) -> bool:
    low = (msg or "").lower()
    return any(tok in low for tok in _MEMORY_ERROR_PHRASES)


_OLLAMA_VISION_FORMAT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "object_identity_and_category": {"type": "string"},
        "shape_and_structure": {"type": "string"},
        "visible_proportions": {"type": "string"},
        "material_appearance": {"type": "string"},
        "surface_texture": {"type": "string"},
        "colours_and_finishes": {"type": "array", "items": {"type": "string"}},
        "decorative_elements": {"type": "array", "items": {"type": "string"}},
        "manufacturing_characteristics_visible": {"type": "array", "items": {"type": "string"}},
        "design_patterns": {"type": "array", "items": {"type": "string"}},
        "cultural_or_artistic_features": {"type": "array", "items": {"type": "string"}},
        "visible_damage_or_defects": {"type": "array", "items": {"type": "string"}},
        "possible_product_variants": {"type": "array", "items": {"type": "string"}},
        "packaging_visible": {"type": ["string", "null"]},
        "readable_text": {"type": ["string", "null"]},
        "model_interpretations": {"type": "array", "items": {"type": "string"}},
        "speculative_inferences": {"type": "array", "items": {"type": "string"}},
        "unknown_unverifiable_from_image": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "object_identity_and_category",
        "shape_and_structure",
        "material_appearance",
        "surface_texture",
        "colours_and_finishes",
        "decorative_elements",
        "cultural_or_artistic_features",
        "model_interpretations",
        "unknown_unverifiable_from_image",
    ],
}


def _call_ollama_vision_single(
    *,
    png_bytes: bytes,
    prompt: str,
    model: str,
    timeout_seconds: float,
) -> LocalVisionObservationSchema:
    """Call local Ollama `/api/chat` sequentially with structured JSON schema and memory-safe options."""
    base_url = _ollama_base_url()
    b64 = base64.b64encode(png_bytes).decode("ascii")
    is_qwen3 = "qwen3" in (model or "").lower()
    messages: List[Dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "Inspect uploaded product images concisely and honestly. Output valid JSON only. "
                "Max 12 words per string field; max 3 short items (under 8 words each) per array; "
                "leave optional secondary arrays [] if not clearly visible. "
                "Separate DIRECT visual observations from model interpretations and guesses. "
                "NEVER claim exact weight, physical dimensions, unit cost, chemical/mineral composition, "
                "manufacturing technique authenticity, or historical/country origin is verified from a photograph alone."
            ),
        },
        {
            "role": "user",
            "content": prompt,
            "images": [b64],
        },
    ]
    if is_qwen3:
        # Prefill closes Qwen3 thinking blocks cleanly so constrained JSON generation finishes quickly on CPU.
        messages.append({"role": "assistant", "content": "<think>\n\n</think>\n{"})

    payload = {
        "model": model,
        "stream": False,
        "keep_alive": "5m",
        "format": _OLLAMA_VISION_FORMAT_SCHEMA,
        "options": {
            "temperature": 0.1,
            "num_ctx": 2048,
            "num_predict": 600,
        },
        "messages": messages,
    }
    with _local_inference_lock:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(f"{base_url}/api/chat", json=payload)
    if resp.status_code != 200:
        body_snippet = resp.text[:300]
        if _is_memory_error_text(body_snippet):
            raise MemoryError(f"Ollama memory failure (HTTP {resp.status_code}): {body_snippet}")
        raise RuntimeError(f"Ollama HTTP {resp.status_code}: {body_snippet}")
    data = resp.json()
    content = str(((data.get("message") or {}).get("content")) or "")
    if is_qwen3 and content.strip() and not content.lstrip().startswith("{"):
        content = "{" + content
    raw_obj = _extract_json_object(content)
    obs = LocalVisionObservationSchema.model_validate(raw_obj)
    has_signal = any(
        [
            bool((obs.object_identity_and_category or "").strip()),
            bool((obs.shape_and_structure or "").strip()),
            bool((obs.visible_proportions or "").strip()),
            bool((obs.material_appearance or "").strip()),
            bool((obs.surface_texture or "").strip()),
            bool(obs.colours_and_finishes),
            bool(obs.decorative_elements),
            bool(obs.cultural_or_artistic_features),
        ]
    )
    if not has_signal:
        raise ValueError("Vision model returned empty visual observation fields")
    return obs


def analyze_image_with_local_ollama(
    image_path: Path,
    *,
    image_id: str,
    original_filename: str,
    role_or_category: str = "reference",
    model: Optional[str] = None,
    timeout_seconds: Optional[float] = None,
    max_retries: Optional[int] = None,
) -> Dict[str, Any]:
    """Analyze a single or multi-view uploaded image using local Ollama with view caching and retry of failed views."""
    target_model = (model or _selected_vision_model()).strip()
    timeout_s = timeout_seconds or _ollama_timeout_seconds()
    retries = settings.LOCAL_VISION_MAX_RETRIES if max_retries is None else max_retries

    meta, views, decode_err = detect_and_crop_views(image_path, filename=original_filename)
    if decode_err or not views:
        return {
            "image_id": image_id,
            "original_filename": original_filename,
            "role": role_or_category,
            "status": VISION_STATUS_FAILED,
            "provider": "ollama",
            "model": target_model,
            "cached": False,
            "image_metadata": meta,
            "views_detected": 0,
            "views_succeeded": 0,
            "views_partially_analyzed": 0,
            "views_failed": 1,
            "view_results": [],
            "error": decode_err or "No decodable views extracted from image.",
        }

    if not _is_local_vision_enabled():
        return {
            "image_id": image_id,
            "original_filename": original_filename,
            "role": role_or_category,
            "status": VISION_STATUS_UNAVAILABLE,
            "provider": "ollama",
            "model": target_model,
            "cached": False,
            "image_metadata": meta,
            "views_detected": len(views),
            "views_succeeded": 0,
            "views_partially_analyzed": 0,
            "views_failed": len(views),
            "view_results": [],
            "error": "Local Ollama vision analysis is disabled (LOCAL_VISION_ENABLED=false).",
        }

    # Check if every view is already cached before touching Ollama daemon
    cached_hits: Dict[int, Dict[str, Any]] = {}
    for v in views:
        hit = _load_cached_view(v["sha256"], target_model, role_or_category)
        if hit is not None:
            cached_hits[v["view_index"]] = hit

    health = check_ollama_health(target_model)
    if len(cached_hits) < len(views) and not health.get("ready"):
        return {
            "image_id": image_id,
            "original_filename": original_filename,
            "role": role_or_category,
            "status": VISION_STATUS_UNAVAILABLE,
            "provider": "ollama",
            "model": target_model,
            "cached": False,
            "image_metadata": meta,
            "views_detected": len(views),
            "views_succeeded": len(cached_hits),
            "views_partially_analyzed": 0,
            "views_failed": len(views) - len(cached_hits),
            "view_results": [],
            "error": health.get("status_reason") or "Local Ollama vision model unavailable.",
        }

    view_results: List[Dict[str, Any]] = []
    failed_indices: List[int] = []
    cached_count = 0

    def _run_one_view(v: Dict[str, Any]) -> Tuple[Optional[LocalVisionObservationSchema], Optional[str], bool]:
        if v["view_index"] in cached_hits:
            try:
                obs = LocalVisionObservationSchema.model_validate(cached_hits[v["view_index"]]["observation"])
                return obs, None, True
            except Exception:
                pass
        prompt = (
            f"Analyze panel/view '{v['view_label']}' of {len(views)} "
            f"(file: {original_filename}, role: {role_or_category}, {v['crop_width']}x{v['crop_height']}). "
            "Read any printed panel header/title or label text into readable_text first. "
            "Then report only directly visible shape, material appearance, texture, colours, motifs, defects, and packaging; "
            "put non-visual properties (exact weight, mm dimensions, cost, mineral purity, quarry/origin) in unknown_unverifiable_from_image."
        )
        try:
            obs = _call_ollama_vision_single(
                png_bytes=v["png_bytes"],
                prompt=prompt,
                model=target_model,
                timeout_seconds=timeout_s,
            )
            _save_cached_view(
                v["sha256"],
                target_model,
                role_or_category,
                {"observation": obs.model_dump(mode="json"), "cached_at": time.time()},
            )
            return obs, None, False
        except httpx.TimeoutException:
            return None, f"Local inference timed out after {timeout_s:.0f}s on {v['view_label']}.", False
        except MemoryError as exc:
            return None, str(exc), False
        except Exception as exc:
            msg = str(exc)
            if _is_memory_error_text(msg):
                return None, f"Memory limit exceeded during {v['view_label']}: {msg}", False
            return None, f"Local vision error on {v['view_label']} ({type(exc).__name__}): {msg[:180]}", False

    # Pass 1: Sequential processing across all detected views
    for idx, v in enumerate(views):
        obs, err, was_cached = _run_one_view(v)
        if was_cached:
            cached_count += 1
        if obs is not None:
            obs_dict = obs.model_dump(mode="json")
            hdr_txt = str(obs_dict.get("readable_text") or "").strip()
            eff_label = hdr_txt[:60] if (hdr_txt and re.match(r"^\d{1,2}\.\s*[A-Za-z]", hdr_txt)) else v["view_label"]
            view_results.append(
                {
                    "view_index": v["view_index"],
                    "panel_index": v["view_index"],
                    "view_label": v["view_label"],
                    "panel_label": eff_label,
                    "detected_header": hdr_txt or None,
                    "bbox": v["bbox"],
                    "crop_width": v.get("crop_width"),
                    "crop_height": v.get("crop_height"),
                    "sha256": v.get("sha256"),
                    "dhash": v.get("dhash"),
                    "status": "ANALYZED",
                    "cached": was_cached,
                    "observation": obs_dict,
                    "error": None,
                }
            )
        else:
            failed_indices.append(idx)
            view_results.append(
                {
                    "view_index": v["view_index"],
                    "panel_index": v["view_index"],
                    "view_label": v["view_label"],
                    "panel_label": v["view_label"],
                    "detected_header": None,
                    "bbox": v["bbox"],
                    "crop_width": v.get("crop_width"),
                    "crop_height": v.get("crop_height"),
                    "sha256": v.get("sha256"),
                    "dhash": v.get("dhash"),
                    "status": "FAILED",
                    "cached": False,
                    "observation": None,
                    "error": err,
                }
            )

    # Pass 2: Retry ONLY failed views (never re-run succeeded or cached views)
    for _attempt in range(max(0, retries)):
        if not failed_indices:
            break
        still_failed: List[int] = []
        for idx in failed_indices:
            v = views[idx]
            obs, err, was_cached = _run_one_view(v)
            if obs is not None:
                if was_cached:
                    cached_count += 1
                obs_dict = obs.model_dump(mode="json")
                hdr_txt = str(obs_dict.get("readable_text") or "").strip()
                eff_label = hdr_txt[:60] if (hdr_txt and re.match(r"^\d{1,2}\.\s*[A-Za-z]", hdr_txt)) else v["view_label"]
                view_results[idx] = {
                    "view_index": v["view_index"],
                    "panel_index": v["view_index"],
                    "view_label": v["view_label"],
                    "panel_label": eff_label,
                    "detected_header": hdr_txt or None,
                    "bbox": v["bbox"],
                    "crop_width": v.get("crop_width"),
                    "crop_height": v.get("crop_height"),
                    "sha256": v.get("sha256"),
                    "dhash": v.get("dhash"),
                    "status": "ANALYZED",
                    "cached": was_cached,
                    "retried": True,
                    "observation": obs_dict,
                    "error": None,
                }
            else:
                still_failed.append(idx)
                view_results[idx]["error"] = err
                view_results[idx]["retried"] = True
        failed_indices = still_failed

    succeeded = sum(1 for r in view_results if r["status"] == "ANALYZED")
    failed = len(view_results) - succeeded
    all_cached = succeeded > 0 and cached_count == succeeded and failed == 0

    if succeeded == 0:
        img_status = VISION_STATUS_FAILED
    elif failed > 0:
        img_status = VISION_STATUS_PARTIAL
    elif all_cached:
        img_status = VISION_STATUS_CACHED_AI
    else:
        img_status = VISION_STATUS_LOCAL_AI

    # Detect exact or near-duplicate panels within the image via sha256 & 64-bit dhash
    duplicate_views: List[Dict[str, Any]] = []
    for i in range(len(view_results)):
        va = view_results[i]
        for j in range(i + 1, len(view_results)):
            vb = view_results[j]
            same_sha = bool(va.get("sha256") and va.get("sha256") == vb.get("sha256"))
            near_dhash = False
            if va.get("dhash") and vb.get("dhash"):
                try:
                    hamming = bin(int(va["dhash"], 16) ^ int(vb["dhash"], 16)).count("1")
                    near_dhash = hamming <= 4
                except ValueError:
                    pass
            if same_sha or near_dhash:
                duplicate_views.append(
                    {
                        "view_a": va["view_label"],
                        "view_b": vb["view_label"],
                        "match_type": "EXACT_SHA256" if same_sha else "NEAR_DUPLICATE_DHASH",
                    }
                )

    merged = _merge_view_observations(view_results, meta=meta)
    return {
        "image_id": image_id,
        "original_filename": original_filename,
        "role": role_or_category,
        "status": img_status,
        "provider": "ollama",
        "model": target_model,
        "cached": all_cached,
        "image_metadata": meta,
        "views_detected": len(views),
        "views_succeeded": succeeded,
        "views_partially_analyzed": 1 if (0 < succeeded < len(views)) else 0,
        "views_failed": failed,
        "duplicate_views": duplicate_views,
        "view_results": view_results,
        "consolidated_observation": merged,
        "error": "; ".join(r["error"] for r in view_results if r.get("error"))[:300] or None,
    }


def _merge_view_observations(view_results: List[Dict[str, Any]], *, meta: Dict[str, Any]) -> Dict[str, Any]:
    """Synthesize direct observations, interpretations, inferences, and unknown boundaries across views."""
    identities: List[str] = []
    shapes: List[str] = []
    proportions: List[str] = []
    materials: List[str] = []
    textures: List[str] = []
    colours: List[str] = []
    decor: List[str] = []
    mfg_cues: List[str] = []
    patterns: List[str] = []
    cultural: List[str] = []
    defects: List[str] = []
    variants: List[str] = []
    packaging: List[str] = []
    texts: List[str] = []
    interpretations: List[str] = []
    inferences: List[str] = []
    unknowns: List[str] = [
        "Exact physical dimensions (mm/cm) and unit weight (kg) cannot be verified from photographs alone.",
        "Manufacturing cost, wholesale price, retail price, and quarry/material purity require documentation or lab testing.",
        "Cultural, religious, or historical authenticity cannot be verified solely from visual appearance.",
    ]

    def _add_unique(target: List[str], item: Any) -> None:
        s = str(item or "").strip()
        if s and s not in target:
            target.append(s)

    for vr in view_results:
        obs = vr.get("observation")
        if not isinstance(obs, dict):
            continue
        _add_unique(identities, obs.get("object_identity_and_category"))
        _add_unique(shapes, obs.get("shape_and_structure"))
        _add_unique(proportions, obs.get("visible_proportions"))
        _add_unique(materials, obs.get("material_appearance"))
        _add_unique(textures, obs.get("surface_texture"))
        _add_unique(packaging, obs.get("packaging_visible"))
        _add_unique(texts, obs.get("readable_text"))
        for col in obs.get("colours_and_finishes") or []:
            _add_unique(colours, col)
        for dec in obs.get("decorative_elements") or []:
            _add_unique(decor, dec)
        for mc in obs.get("manufacturing_characteristics_visible") or []:
            _add_unique(mfg_cues, mc)
        for pt in obs.get("design_patterns") or []:
            _add_unique(patterns, pt)
        for cu in obs.get("cultural_or_artistic_features") or []:
            _add_unique(cultural, cu)
        for df in obs.get("visible_damage_or_defects") or []:
            _add_unique(defects, df)
        for va in obs.get("possible_product_variants") or []:
            _add_unique(variants, va)
        for mi in obs.get("model_interpretations") or []:
            _add_unique(interpretations, mi)
        for inf in obs.get("speculative_inferences") or []:
            _add_unique(inferences, inf)
        for un in obs.get("unknown_unverifiable_from_image") or []:
            _add_unique(unknowns, un)

    differences_across_views: List[str] = []
    if len(view_results) > 1:
        analyzed = [vr for vr in view_results if vr.get("status") == "ANALYZED" and vr.get("observation")]
        if len(analyzed) > 1:
            view_ids = [
                f"{vr.get('panel_label') or vr['view_label']}: {vr['observation'].get('object_identity_and_category') or vr['observation'].get('shape_and_structure') or 'view inspected'}"
                for vr in analyzed[:18]
            ]
            differences_across_views = view_ids

    direct_visual_observations: List[str] = []
    if identities:
        direct_visual_observations.append(f"Visible object: {'; '.join(identities[:3])}")
    if shapes:
        direct_visual_observations.append(f"Structure & form: {'; '.join(shapes[:3])}")
    if materials:
        direct_visual_observations.append(f"Apparent surface material (visual only): {'; '.join(materials[:3])}")
    if textures:
        direct_visual_observations.append(f"Surface texture: {'; '.join(textures[:3])}")
    if colours:
        direct_visual_observations.append(f"Colours & finishes: {', '.join(colours[:6])}")
    if decor:
        direct_visual_observations.append(f"Decorative elements: {', '.join(decor[:6])}")
    if packaging:
        direct_visual_observations.append(f"Visible packaging: {'; '.join(packaging[:2])}")
    if defects:
        direct_visual_observations.append(f"Visible blemishes/defects noted: {'; '.join(defects[:3])}")

    return {
        "direct_visual_observations": direct_visual_observations,
        "structured_observations": {
            "object_identity_and_category": identities,
            "shape_and_structure": shapes,
            "visible_proportions": proportions,
            "material_appearance": materials,
            "surface_texture": textures,
            "colours_and_finishes": colours,
            "decorative_elements": decor,
            "manufacturing_characteristics_visible": mfg_cues,
            "design_patterns": patterns,
            "cultural_or_artistic_features": cultural,
            "visible_damage_or_defects": defects,
            "differences_between_views": differences_across_views,
            "possible_product_variants": variants,
            "visible_packaging": packaging,
            "readable_text": texts,
        },
        "model_interpretations": interpretations,
        "inferences": inferences,
        "unknown_information": unknowns,
        "image_geometry": meta,
    }
