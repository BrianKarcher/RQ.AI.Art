"""Small REST adapter for PixelLab image generation APIs.

This adapter is not called unless explicitly invoked through `gameart.py generate`.
It uses only Python's standard HTTP library; credentials come from PIXELLAB_API_KEY.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import io
import time
import urllib.error
import urllib.request
from collections import Counter
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

API = "https://api.pixellab.ai/v2"


class PixelLabError(RuntimeError):
    pass


def _generate_image_v2_output_count(size: tuple[int, int]) -> int:
    largest = max(size)
    if largest <= 32: return 64
    if largest <= 35: return 49
    if largest <= 41: return 36
    if largest <= 50: return 25
    if largest <= 64: return 16
    if largest <= 84: return 9
    if largest == 85: return 16
    if largest <= 170: return 4
    return 1


def _json_request(url: str, token: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=body, method="POST" if payload is not None else "GET", headers={"Authorization": f"Bearer {token}", **({"Content-Type": "application/json"} if body else {})})
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:2000]
        raise PixelLabError(f"PixelLab returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise PixelLabError(f"Could not reach PixelLab: {exc.reason}") from exc


def _b64_image(path: Path, box: tuple[int, int, int, int] | None = None) -> tuple[dict[str, str], tuple[int, int]]:
    with Image.open(path) as im:
        source_format = im.format
        if box:
            x, y, width, height = box
            if width <= 0 or height <= 0 or x < 0 or y < 0 or x + width > im.width or y + height > im.height:
                raise PixelLabError(f"Reference crop is outside image bounds: {path}")
            im = im.crop((x, y, x + width, y + height))
        if im.width > 512 or im.height > 512:
            raise PixelLabError(f"Reference exceeds PixelLab's documented 512px per-side style-reference limit. Specify an exact --ref-box crop; no resize will be applied: {path}")
        fmt = "jpeg" if source_format == "JPEG" and box is None else "png"
        buf = io.BytesIO(); im.save(buf, format="JPEG" if fmt == "jpeg" else "PNG")
        dims = (im.width, im.height)
    raw = base64.b64encode(buf.getvalue()).decode("ascii")
    return {"type": "base64", "format": fmt, "base64": f"data:image/{fmt};base64,{raw}"}, dims


def _extract_images(last_response: dict[str, Any]) -> list[bytes]:
    candidates = last_response.get("images")
    if candidates is None and "image" in last_response:
        candidates = [last_response["image"]]
    if candidates is None and "base64" in last_response:
        candidates = [last_response]
    if isinstance(candidates, dict): candidates = [candidates]
    if not isinstance(candidates, list):
        raise PixelLabError("Completed job response contained no recognized image payload. Raw response is preserved in request.json.")
    result = []
    for item in candidates:
        if isinstance(item, str): data = item
        elif isinstance(item, dict): data = item.get("base64") or item.get("data") or ""
        else: continue
        if "," in data and data.startswith("data:"): data = data.split(",", 1)[1]
        try: result.append(base64.b64decode(data, validate=True))
        except (ValueError, TypeError): continue
    if not result: raise PixelLabError("PixelLab returned no decodable base64 PNG images.")
    return result


def _reference_palette(path: Path, box: tuple[int, int, int, int] | None = None) -> list[str]:
    with Image.open(path) as im:
        if box:
            x, y, width, height = box
            if width <= 0 or height <= 0 or x < 0 or y < 0 or x + width > im.width or y + height > im.height:
                raise PixelLabError(f"Reference crop is outside image bounds: {path}")
            im = im.crop((x, y, x + width, y + height))
        counts = Counter((r, g, b) for r, g, b, a in im.convert("RGBA").getdata() if a == 255)
    colors = [f"#{r:02X}{g:02X}{b:02X}" for (r, g, b), _ in counts.most_common(256)]
    if len(colors) < 2:
        raise PixelLabError(f"Could not extract at least two opaque palette colors from reference: {path}")
    return colors


def generate(*, prompt: str, size: tuple[int, int], references: list[Path], out_dir: Path, target_palette: dict[str, Any], palette_source: str, seed: int | None = None, style_description: str | None = None, reference_boxes: list[tuple[int, int, int, int] | None] | None = None, requested_outputs: int | None = None, timeout: int = 1800) -> list[Path]:
    token = os.environ.get("PIXELLAB_API_KEY")
    if not token:
        raise PixelLabError("PIXELLAB_API_KEY is not set. No provider request was made.")
    if not references:
        raise PixelLabError("At least one relevant original style reference is required.")
    colors = target_palette.get("colors")
    if not isinstance(colors, list) or not 2 <= len(colors) <= 256 or any(not isinstance(c, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in colors):
        raise PixelLabError("An entity target palette with 2-256 six-digit hex colors is required for sprite generation.")
    target_palette = {"name": target_palette.get("name", "Entity reference palette"), "colors": colors, **({"max_colors": target_palette["max_colors"]} if "max_colors" in target_palette else {})}
    width, height = size
    if width < 16 or height < 16:
        raise PixelLabError("Requested width and height must each be at least 16 pixels; no resize will be applied.")
    if requested_outputs is not None:
        if requested_outputs < 1: raise PixelLabError("Requested output count must be at least one.")
        expected = _generate_image_v2_output_count(size)
        if requested_outputs != expected:
            raise PixelLabError(f"Requested {requested_outputs} image(s), but /generate-image-v2 returns {expected} at this size. No provider request was made.")
    if len(references) > 4: raise PixelLabError("PixelLab accepts up to four reference images.")
    boxes = reference_boxes or [None] * len(references)
    if len(boxes) != len(references): raise PixelLabError("Supply one --ref-box for every --ref, using 'none' where uncropped.")
    refs = []
    for path, box in zip(references, boxes):
        image, (rw, rh) = _b64_image(path, box)
        refs.append({"size": {"width": rw, "height": rh}, "image": image})
    request = {"description": prompt, "image_size": {"width": width, "height": height}, "no_background": True, "reference_images": refs, "style_image": refs[0], "style_options": {"color_palette": False, "outline": True, "detail": True, "shading": True}, "target_palette": target_palette}
    if style_description: request["description"] += "\nStyle direction: " + style_description
    if seed is not None: request["seed"] = seed
    out_dir.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    response = _json_request(f"{API}/generate-image-v2", token, request)
    job_id = response.get("background_job_id")
    if not job_id: raise PixelLabError(f"PixelLab did not return a background job id: {response}")
    deadline = time.monotonic() + timeout
    status = response
    while time.monotonic() < deadline:
        time.sleep(min(5, max(0, deadline - time.monotonic())))
        status = _json_request(f"{API}/background-jobs/{job_id}", token)
        if status.get("status") in {"completed", "failed"}: break
    record = {"provider": "PixelLab", "endpoint": "/v2/generate-image-v2", "job_id": job_id, "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(), "request": {k: v for k, v in request.items() if k not in {"reference_images", "style_image"}}, "palette_source": palette_source, "palette_entity": target_palette.get("entity"), "palette_extraction": target_palette.get("extraction"), "references": [{"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "crop_box_xywh": box} for p, box in zip(references, boxes)], "initial_response": response, "last_response": status}
    if status.get("status") != "completed":
        record["error"] = "Timed out" if status.get("status") != "failed" else "Provider job failed"
        (out_dir / "request.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        raise PixelLabError(f"PixelLab job {job_id} ended with status {status.get('status')}; details saved to {out_dir / 'request.json'}")
    image_bytes = _extract_images(status.get("last_response") or {})
    paths = []
    for i, data in enumerate(image_bytes, 1):
        path = out_dir / f"asset__raw__pixellab__{i:02}.png"
        path.write_bytes(data)
        try:
            with Image.open(path) as im: im.verify()
        except Exception:
            path.unlink(missing_ok=True)
            raise PixelLabError(f"Provider output {i} was not a valid image; removed corrupt file.")
        paths.append(path)
    record["outputs"] = [{"path": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]
    record["usage"] = status.get("usage") or response.get("usage")
    (out_dir / "request.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    if requested_outputs is not None and len(paths) != requested_outputs:
        raise PixelLabError(f"PixelLab returned {len(paths)} image(s), expected {requested_outputs}; all returned images and metadata were saved in {out_dir}.")
    return paths


def generate_single_pro_flash(*, prompt: str, size: tuple[int, int], reference: Path, out_dir: Path, target_palette: dict[str, Any], palette_source: str, reference_box: tuple[int, int, int, int] | None = None, timeout: int = 1800) -> Path:
    """Generate exactly one PixelLab Pro Flash image with one style reference."""
    token = os.environ.get("PIXELLAB_API_KEY")
    if not token:
        raise PixelLabError("PIXELLAB_API_KEY is not set. No provider request was made.")
    width, height = size
    if not (16 <= width <= 256 and 16 <= height <= 256 and width % 4 == 0 and height % 4 == 0):
        raise PixelLabError("Pro Flash dimensions must be 16-256 pixels per side and multiples of four.")
    if not prompt.strip():
        raise PixelLabError("Prompt cannot be empty.")
    style_image, (rw, rh) = _b64_image(reference, reference_box)
    colors = target_palette.get("colors")
    if not isinstance(colors, list) or not 2 <= len(colors) <= 256 or any(not isinstance(c, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in colors):
        raise PixelLabError("Target palette must contain 2-256 six-digit hex colors such as #AABBCC.")
    target_palette = {"name": target_palette.get("name", "Entity reference palette"), "colors": colors, **({"max_colors": target_palette["max_colors"]} if "max_colors" in target_palette else {})}
    style_options = {"color_palette": False, "outline": True, "detail": True, "shading": True}
    request = {
        "description": prompt,
        "image_size": {"width": width, "height": height},
        "no_background": True,
        "style_image": {"size": {"width": rw, "height": rh}, "image": style_image},
        "style_options": style_options,
    }
    if target_palette:
        request["target_palette"] = target_palette
    out_dir.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    response: dict[str, Any] | None = None
    status: dict[str, Any] | None = None
    job_id: str | None = None
    record: dict[str, Any] = {
        "provider": "PixelLab",
        "endpoint": "/v2/create-image-pro-flash",
        "requested_output_count": 1,
        "started_utc": started,
        "request": {
            "description": prompt,
            "image_size": {"width": width, "height": height},
            "no_background": True,
            "style_options": request["style_options"],
            "style_image": {
                "path": str(reference),
                "sha256": hashlib.sha256(reference.read_bytes()).hexdigest(),
                "crop_box_xywh": list(reference_box) if reference_box else None,
                "size": {"width": rw, "height": rh},
                "usage_description": "Match Mortimer's palette, armor colors, contrast, and pixel rendering; do not copy the reference pose.",
            },
        },
    }
    if target_palette:
        record["request"]["target_palette"] = target_palette
        record["request"]["palette_source"] = palette_source
        record["request"]["palette_entity"] = target_palette.get("entity")
        record["request"]["palette_extraction"] = target_palette.get("extraction")
    try:
        response = _json_request(f"{API}/create-image-pro-flash", token, request)
        job_id = response.get("background_job_id")
        if not job_id:
            raise PixelLabError(f"PixelLab did not return a background job id: {response}")
        deadline = time.monotonic() + timeout
        status = response
        while status.get("status") not in {"completed", "failed"} and time.monotonic() < deadline:
            time.sleep(min(5, max(0, deadline - time.monotonic())))
            status = _json_request(f"{API}/background-jobs/{job_id}", token)
        record["job_id"] = job_id
        record["initial_response"] = response
        record["last_response"] = status
        record["finished_utc"] = datetime.now(timezone.utc).isoformat()
        if status.get("status") != "completed":
            record["error"] = "Timed out" if status.get("status") != "failed" else "Provider job failed"
            (out_dir / "request.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
            raise PixelLabError(f"PixelLab job {job_id} ended with status {status.get('status')}; details saved to {out_dir / 'request.json'}")
        images = _extract_images(status.get("last_response") or {})
        if len(images) != 1:
            record["error"] = f"Single-image endpoint returned {len(images)} image(s); expected one."
            (out_dir / "request.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
            raise PixelLabError(f"{record['error']} All returned images and metadata are saved in {out_dir}.")
        path = out_dir / "asset__raw__pixellab__01.png"
        path.write_bytes(images[0])
        try:
            with Image.open(path) as im:
                im.verify()
        except Exception as exc:
            record["outputs"] = [{"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}]
            record["error"] = f"Provider output was not a valid image: {exc}"
            (out_dir / "request.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
            raise PixelLabError(f"PixelLab output was not a valid PNG; raw output and metadata are preserved in {out_dir}.") from exc
        record["outputs"] = [{"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}]
        record["usage"] = status.get("usage") or response.get("usage")
        (out_dir / "request.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        return path
    except Exception as exc:
        if "finished_utc" not in record:
            record["finished_utc"] = datetime.now(timezone.utc).isoformat()
        if "error" not in record:
            record["error"] = str(exc)
        if "initial_response" not in record:
            record["initial_response"] = response
        if "last_response" not in record:
            record["last_response"] = status
        if job_id:
            record["job_id"] = job_id
        (out_dir / "request.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        raise
