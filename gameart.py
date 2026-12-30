"""Local reference, staging QA, preview, and explicit approval utilities."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont, ImageSequence
except ImportError:
    print("Pillow is required. Install with: python -m pip install -r requirements.txt", file=sys.stderr)
    raise SystemExit(2)

ROOT = Path(__file__).resolve().parent
REFERENCES = ROOT / "References"
STAGING = ROOT / "Staging"
FINAL = ROOT / "Final"
CATALOG = ROOT / "reference_catalog.json"


def catalog() -> list[dict]:
    return json.loads(CATALOG.read_text(encoding="utf-8"))["entries"]


def safe_under(path: Path, parent: Path) -> Path:
    resolved = path.resolve()
    if resolved == parent.resolve() or parent.resolve() not in resolved.parents:
        raise ValueError(f"Path must be inside {parent}")
    return resolved


def inspect_references() -> None:
    entries = []
    for path in sorted(p for p in REFERENCES.rglob("*") if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}):
        with Image.open(path) as im:
            rgba = im.convert("RGBA")
            alpha = [a for *_, a in rgba.getdata()]
            counts = Counter(alpha)
            rgb_count = len(rgba.convert("RGB").getcolors(maxcolors=rgba.width * rgba.height) or [])
            entries.append({"path": path.relative_to(REFERENCES).as_posix(), "size": list(im.size), "format": im.format, "mode": im.mode, "unique_rgb": rgb_count, "alpha": {"transparent": counts[0], "partial": sum(v for k, v in counts.items() if 0 < k < 255), "opaque": counts[255]}, "frames": getattr(im, "n_frames", 1)})
    out = ROOT / "reference_catalog.latest.json"
    out.write_text(json.dumps({"root": "References/", "entries": entries}, indent=2), encoding="utf-8")
    print(f"Wrote {len(entries)} image records to {out.name}")


def validate(path: Path, expected: tuple[int, int] | None = None) -> dict:
    path = safe_under(path, STAGING)
    with Image.open(path) as im:
        rgba = im.convert("RGBA")
        alpha = [a for *_, a in rgba.getdata()]
        counts = Counter(alpha)
        colors = len(rgba.convert("RGB").getcolors(maxcolors=rgba.width * rgba.height) or [])
        report = {"path": str(path.relative_to(ROOT)), "format": im.format, "mode": im.mode, "dimensions": list(im.size), "unique_rgb": colors, "alpha": {"transparent": counts[0], "partial": sum(v for k, v in counts.items() if 0 < k < 255), "opaque": counts[255]}, "animated_frames": getattr(im, "n_frames", 1), "checks": {"png": im.format == "PNG", "expected_dimensions": expected is None or list(expected) == list(im.size), "has_transparency": "A" in im.getbands()}} 
    report["checks"]["empty"] = report["alpha"]["opaque"] + report["alpha"]["partial"] == 0
    report["passed_technical_checks"] = all(v for k, v in report["checks"].items() if k != "empty") and not report["checks"]["empty"]
    report_path = path.with_name(path.stem + "__qa.json")
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


def compare(reference: Path, candidate: Path, output: Path) -> None:
    reference = safe_under(reference, REFERENCES)
    candidate = safe_under(candidate, STAGING)
    output = safe_under(output, STAGING)
    with Image.open(reference) as a, Image.open(candidate) as b:
        def fit(im: Image.Image, box=(600, 500)) -> Image.Image:
            x = im.convert("RGBA"); x.thumbnail(box, Image.Resampling.NEAREST)
            canvas = Image.new("RGBA", box, (38, 39, 45, 255)); canvas.alpha_composite(x, ((box[0]-x.width)//2, (box[1]-x.height)//2)); return canvas
        left, right = fit(a), fit(b)
        sheet = Image.new("RGB", (1200, 540), (25, 26, 30)); sheet.paste(left.convert("RGB"), (0, 40)); sheet.paste(right.convert("RGB"), (600, 40))
        draw = ImageDraw.Draw(sheet); draw.text((16, 12), f"REFERENCE · {reference.name}", fill="white"); draw.text((616, 12), f"STAGING · {candidate.name}", fill="white")
        output.parent.mkdir(parents=True, exist_ok=True); sheet.save(output)
    print(f"Wrote visual comparison: {output}")


def preview(path: Path, output: Path, duration: int = 100) -> None:
    path = safe_under(path, STAGING); output = safe_under(output, STAGING)
    with Image.open(path) as im:
        frames = [frame.convert("RGBA") for frame in ImageSequence.Iterator(im)]
        if len(frames) == 1:
            raise ValueError("Preview requires an animated GIF or a horizontally sliced strip via --frame-size")
        w = max(x.width for x in frames); h = max(x.height for x in frames)
        frames = [x.resize((w*4, h*4), Image.Resampling.NEAREST) for x in frames]
        frames[0].save(output, save_all=True, append_images=frames[1:], duration=duration, loop=0, disposal=2)
    print(f"Wrote animation preview: {output}")


def slice_preview(path: Path, frame_size: tuple[int, int], output: Path, duration: int = 100) -> None:
    path = safe_under(path, STAGING); output = safe_under(output, STAGING)
    with Image.open(path) as im:
        fw, fh = frame_size
        if fw <= 0 or fh <= 0 or im.width % fw or im.height % fh:
            raise ValueError("Frame dimensions must divide the sheet exactly")
        frames = [im.crop((x, y, x+fw, y+fh)).convert("RGBA").resize((fw*4, fh*4), Image.Resampling.NEAREST) for y in range(0, im.height, fh) for x in range(0, im.width, fw)]
        if not frames: raise ValueError("No frames found")
        frames[0].save(output, save_all=True, append_images=frames[1:], duration=duration, loop=0, disposal=2)
    print(f"Wrote {len(frames)}-frame preview: {output}")


def scene(paths: list[Path], output: Path) -> None:
    images = []
    for p in paths:
        p = safe_under(p, STAGING)
        im = Image.open(p).convert("RGBA"); im.thumbnail((384, 216), Image.Resampling.NEAREST); images.append((p.name, im.copy())); im.close()
    output = safe_under(output, STAGING)
    sheet = Image.new("RGBA", (384 * len(images), 250), (54, 70, 48, 255)); draw = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(images):
        sheet.alpha_composite(im, (i*384, 0)); draw.text((i*384+8, 222), name, fill="white")
    output.parent.mkdir(parents=True, exist_ok=True); sheet.save(output); print(f"Wrote scene strip: {output}")


def plan(request: str) -> None:
    words = set(request.lower().replace("-", " ").split()); matches = []
    for entry in catalog():
        categories = " ".join(entry["category"]).lower()
        filename = entry["path"].lower().replace("_", " ").replace("-", " ")
        score = sum(2 for w in words if w in categories) + sum(1 for w in words if w in filename)
        if score: matches.append((score, entry))
    matches.sort(key=lambda x: (-x[0], x[1]["path"]))
    print(json.dumps({"request": request, "provider": "unconfigured", "references": [x[1]["path"] for x in matches[:8]], "warning": "No generation was invoked. Set up and test a provider adapter before requesting artwork."}, indent=2))


def approve(source: Path, name: str) -> None:
    source = safe_under(source, STAGING)
    destination = safe_under(FINAL / name, FINAL)
    if destination.exists(): raise FileExistsError(f"Refusing to overwrite approved asset: {destination}")
    if destination.suffix.lower() != ".png": raise ValueError("Only PNG files can be approved through this command")
    FINAL.mkdir(exist_ok=True); shutil.copy2(source, destination)
    print(f"Copied explicitly approved asset to {destination}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Game art reference and staging tools")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("inspect", help="Recursively inventory supported references")
    v = sub.add_parser("validate", help="Run deterministic staging image checks"); v.add_argument("image", type=Path); v.add_argument("--size", nargs=2, type=int)
    c = sub.add_parser("compare", help="Create reference/candidate comparison PNG"); c.add_argument("reference", type=Path); c.add_argument("candidate", type=Path); c.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("preview", help="Make enlarged GIF preview of frame grid"); p.add_argument("image", type=Path); p.add_argument("--frame-size", nargs=2, type=int, required=True); p.add_argument("--out", type=Path, required=True); p.add_argument("--duration", type=int, default=100)
    s = sub.add_parser("scene", help="Compose staged assets side-by-side for scale/color review"); s.add_argument("images", nargs="+", type=Path); s.add_argument("--out", type=Path, required=True)
    pl = sub.add_parser("plan", help="Find matching references; does not generate artwork"); pl.add_argument("request")
    a = sub.add_parser("approve", help="Explicitly copy one staged PNG to Final without overwrite"); a.add_argument("image", type=Path); a.add_argument("--name", required=True)
    args = parser.parse_args()
    if args.command == "inspect": inspect_references()
    elif args.command == "validate": validate(args.image, tuple(args.size) if args.size else None)
    elif args.command == "compare": compare(args.reference, args.candidate, args.out)
    elif args.command == "preview": slice_preview(args.image, tuple(args.frame_size), args.out, args.duration)
    elif args.command == "scene": scene(args.images, args.out)
    elif args.command == "plan": plan(args.request)
    elif args.command == "approve": approve(args.image, args.name)


if __name__ == "__main__":
    main()
