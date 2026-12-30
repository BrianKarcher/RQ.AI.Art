"""Small REST adapter for PixelLab's documented generate-image-v2 API.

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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

API = "https://api.pixellab.ai/v2"


class PixelLabError(RuntimeError):
    pass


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


def generate(*, prompt: str, size: tuple[int, int], references: list[Path], out_dir: Path, seed: int | None = None, style_description: str | None = None, reference_boxes: list[tuple[int, int, int, int] | None] | None = None, timeout: int = 1800) -> list[Path]:
    token = os.environ.get("PIXELLAB_API_KEY")
    if not token:
        raise PixelLabError("PIXELLAB_API_KEY is not set. No provider request was made.")
    if not references:
        raise PixelLabError("At least one relevant original style reference is required.")
    width, height = size
    if width < 16 or height < 16:
        raise PixelLabError("Requested width and height must each be at least 16 pixels; no resize will be applied.")
    if len(references) > 4: raise PixelLabError("PixelLab accepts up to four reference images.")
    boxes = reference_boxes or [None] * len(references)
    if len(boxes) != len(references): raise PixelLabError("Supply one --ref-box for every --ref, using 'none' where uncropped.")
    refs = []
    for path, box in zip(references, boxes):
        image, (rw, rh) = _b64_image(path, box)
        refs.append({"width": rw, "height": rh, "image": image})
    request = {"description": prompt, "image_size": {"width": width, "height": height}, "no_background": True, "reference_images": refs, "style_image": refs[0], "style_options": {"color_palette": True, "outline": True, "detail": True, "shading": True}}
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
    record = {"provider": "PixelLab", "endpoint": "/v2/generate-image-v2", "job_id": job_id, "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(), "request": {k: v for k, v in request.items() if k not in {"reference_images", "style_image"}}, "references": [{"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "crop_box_xywh": box} for p, box in zip(references, boxes)], "initial_response": response, "last_response": status}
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
    return paths
