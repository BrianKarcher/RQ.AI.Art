"""Local reference, staging QA, preview, and explicit approval utilities."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import hashlib
import re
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


def ensure_new_file(path: Path) -> Path:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite an existing staging output: {path}")
    return path


def inspect_references() -> None:
    known = {e["path"]: e for e in catalog()}
    entries = []
    for path in sorted(p for p in REFERENCES.rglob("*") if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}):
        with Image.open(path) as im:
            rgba = im.convert("RGBA")
            counts = Counter(rgba.getchannel("A").tobytes())
            rgb_count = len(rgba.convert("RGB").getcolors(maxcolors=rgba.width * rgba.height) or [])
            rel = path.relative_to(REFERENCES).as_posix()
            entries.append({**known.get(rel, {}), "path": rel, "dimensions": list(im.size), "format": im.format, "decoded_pixel_mode": im.mode, "unique_rgb": rgb_count, "alpha": {"fully_transparent": counts[0], "partial": sum(v for k, v in counts.items() if 0 < k < 255), "opaque": counts[255]}, "animated_frames": getattr(im, "n_frames", 1)})
    CATALOG.write_text(json.dumps({"generated_from": "References/ (recursive)", "image_count": len(entries), "entries": entries}, indent=2), encoding="utf-8")
    print(f"Updated {CATALOG.name} with {len(entries)} image records")


def validate(path: Path, expected: tuple[int, int] | None = None, frame_size: tuple[int, int] | None = None) -> dict:
    path = safe_under(path, STAGING)
    with Image.open(path) as im:
        rgba = im.convert("RGBA")
        counts = Counter(rgba.getchannel("A").tobytes())
        colors = len(rgba.convert("RGB").getcolors(maxcolors=rgba.width * rgba.height) or [])
        report = {"path": str(path.relative_to(ROOT)), "format": im.format, "mode": im.mode, "dimensions": list(im.size), "unique_rgb": colors, "alpha": {"fully_transparent": counts[0], "partial": sum(v for k, v in counts.items() if 0 < k < 255), "opaque": counts[255]}, "animated_frames": getattr(im, "n_frames", 1), "checks": {"png": im.format == "PNG", "expected_dimensions": expected is None or list(expected) == list(im.size), "has_alpha_channel": "A" in im.getbands()}}
        report["checks"]["empty"] = report["alpha"]["opaque"] + report["alpha"]["partial"] == 0
        report["checks"]["partial_alpha_present"] = report["alpha"]["partial"] > 0
        report["checks"]["duplicate_frames"] = False
        report["checks"]["frame_geometry_valid"] = True
        report["checks"]["no_empty_frames"] = True
        report["frame_count"] = getattr(im, "n_frames", 1)
        if frame_size:
            fw, fh = frame_size
            report["checks"]["frame_geometry_valid"] = fw > 0 and fh > 0 and im.width % fw == 0 and im.height % fh == 0
            if report["checks"]["frame_geometry_valid"]:
                frame_hashes = []
                empty_frames = []
                for y in range(0, im.height, fh):
                    for x in range(0, im.width, fw):
                        frame = im.crop((x, y, x + fw, y + fh)).convert("RGBA")
                        frame_hashes.append(hashlib.sha256(frame.tobytes()).hexdigest())
                        empty_frames.append(frame.getchannel("A").getbbox() is None)
                report["frame_count"] = len(frame_hashes)
                report["checks"]["duplicate_frames"] = len(frame_hashes) != len(set(frame_hashes))
                report["checks"]["no_empty_frames"] = not any(empty_frames)
        if getattr(im, "n_frames", 1) > 1:
            signatures = [hashlib.sha256(frame.convert("RGBA").tobytes()).hexdigest() for frame in ImageSequence.Iterator(im)]
            report["checks"]["duplicate_frames"] = len(signatures) != len(set(signatures))
            report["frame_count"] = len(signatures)
    report["passed_technical_checks"] = all(report["checks"][k] for k in ("png", "expected_dimensions", "frame_geometry_valid", "no_empty_frames")) and not report["checks"]["empty"]
    report["review_flags"] = [key for key in ("partial_alpha_present", "duplicate_frames") if report["checks"][key]]
    report["style_qa"] = "not_assessed: automated file checks do not establish visual consistency"
    report_path = ensure_new_file(path.with_name(path.stem + "__qa.json"))
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


def compare(reference: Path, candidate: Path, output: Path) -> None:
    reference = safe_under(reference, REFERENCES)
    candidate = safe_under(candidate, STAGING)
    output = ensure_new_file(safe_under(output, STAGING))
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
    path = safe_under(path, STAGING); output = ensure_new_file(safe_under(output, STAGING))
    with Image.open(path) as im:
        frames = [frame.convert("RGBA") for frame in ImageSequence.Iterator(im)]
        if len(frames) == 1:
            raise ValueError("Preview requires an animated GIF or a horizontally sliced strip via --frame-size")
        w = max(x.width for x in frames); h = max(x.height for x in frames)
        frames = [x.resize((w*4, h*4), Image.Resampling.NEAREST) for x in frames]
        frames[0].save(output, save_all=True, append_images=frames[1:], duration=duration, loop=0, disposal=2)
    print(f"Wrote animation preview: {output}")


def slice_preview(path: Path, frame_size: tuple[int, int], output: Path, duration: int = 100) -> None:
    path = safe_under(path, STAGING); output = ensure_new_file(safe_under(output, STAGING))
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
    output = ensure_new_file(safe_under(output, STAGING))
    sheet = Image.new("RGBA", (384 * len(images), 250), (54, 70, 48, 255)); draw = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(images):
        sheet.alpha_composite(im, (i*384, 0)); draw.text((i*384+8, 222), name, fill="white")
    output.parent.mkdir(parents=True, exist_ok=True); sheet.save(output); print(f"Wrote scene strip: {output}")


def plan(request: str) -> dict:
    text = request.lower().replace("-", " ")
    aliases = {"bosses": ("boss", "miniboss"), "enemies": ("enemy", "enemies", "monster"), "characters": ("character", "player", "hero"), "animations": ("animation", "animate", "walk", "run", "attack", "idle"), "terrain": ("terrain", "ground", "grass", "water"), "tilesets": ("tile", "tileset", "autotile"), "buildings": ("building", "house", "town", "village"), "vegetation": ("forest", "tree", "plant", "flower"), "environmental objects": ("rock", "prop", "object", "environment"), "scene": ("scene", "stage", "level")}
    requested = {category for category, terms in aliases.items() if any(re.search(rf"\b{re.escape(term)}\b", text) for term in terms)}
    primary_roles = requested & {"bosses", "enemies", "characters"}
    scored = []
    for entry in catalog():
        entry_categories = set(x.lower() for x in entry.get("category", []))
        if primary_roles and not (entry_categories & primary_roles): continue
        overlap = len(entry_categories & requested)
        if overlap:
            scored.append((overlap, entry))
    scored.sort(key=lambda x: (-x[0], x[1]["path"]))
    return {"request": request, "requested_categories": sorted(requested), "selected_references": [item[1]["path"] for item in scored[:6]], "provider": "PixelLab adapter available; credentials required", "generated": False}


def load_entity_palette_file(path: Path) -> tuple[dict, str]:
    candidate = path if path.is_absolute() else ROOT / path
    checked = safe_under(candidate, STAGING / "palettes")
    data = json.loads(checked.read_text(encoding="utf-8"))
    entity = data.get("entity")
    if not isinstance(entity, str) or not entity.strip():
        raise ValueError(f"Palette file must identify exactly one entity in its 'entity' field: {checked}")
    filename_entity = re.sub(r"[^a-z0-9]+", "-", checked.stem.lower()).strip("-")
    declared_entity = re.sub(r"[^a-z0-9]+", "-", entity.lower()).strip("-")
    if filename_entity != declared_entity:
        raise ValueError(f"Palette filename must match its entity ({entity}); expected {declared_entity}.json: {checked}")
    colors = data.get("colors")
    if not isinstance(colors, list) or not 2 <= len(colors) <= 256 or any(not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color) for color in colors):
        raise ValueError(f"Palette file must contain 2-256 six-digit hex colors: {checked}")
    target = {"entity": entity, "name": data.get("name", f"{entity} reference palette"), "colors": colors, "extraction": data.get("extraction", "User-defined entity palette")}
    if "max_colors" in data:
        target["max_colors"] = data["max_colors"]
    return target, checked.relative_to(ROOT).as_posix()


def generate_asset(prompt: str, size: tuple[int, int], refs: list[Path], boxes: list[str], slug: str, palette_file: Path, seed: int | None, style: str | None, output_count: int = 1) -> list[Path]:
    from providers.pixellab import generate as provider_generate
    normalized = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")
    if not normalized: raise ValueError("Session slug must contain letters or digits")
    checked_refs = [safe_under(p, REFERENCES) for p in refs]
    if boxes and len(boxes) != len(refs): raise ValueError("Provide one --ref-box for each --ref; use 'none' when a crop is not needed")
    parsed_boxes = []
    for value in boxes:
        if value.lower() == "none": parsed_boxes.append(None)
        else:
            try: parsed_boxes.append(tuple(int(x) for x in value.split(",")))
            except ValueError as exc: raise ValueError("Crop format is x,y,width,height") from exc
            if len(parsed_boxes[-1]) != 4: raise ValueError("Crop format is x,y,width,height")
    target_palette, palette_source = load_entity_palette_file(palette_file)
    from datetime import datetime
    session = STAGING / "generation" / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}_{normalized}"
    return provider_generate(prompt=prompt, size=size, references=checked_refs, out_dir=session, target_palette=target_palette, palette_source=palette_source, seed=seed, style_description=style, reference_boxes=parsed_boxes or None, requested_outputs=output_count)


def generate_single_asset(prompt: str, size: tuple[int, int], reference: Path, slug: str, palette_file: Path, reference_box: str | None = None) -> Path:
    from providers.pixellab import generate_single_pro_flash
    normalized = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")
    if not normalized: raise ValueError("Session slug must contain letters or digits")
    candidate = reference if reference.is_absolute() else ROOT / reference
    try:
        checked_ref = safe_under(candidate, REFERENCES)
    except ValueError:
        checked_ref = safe_under(candidate, STAGING)
    parsed_box = None
    if reference_box and reference_box.lower() != "none":
        try:
            parsed_box = tuple(int(x) for x in reference_box.split(","))
        except ValueError as exc:
            raise ValueError("Crop format is x,y,width,height") from exc
        if len(parsed_box) != 4:
            raise ValueError("Crop format is x,y,width,height")
    target_palette, palette_source = load_entity_palette_file(palette_file)
    from datetime import datetime
    session = STAGING / "generation" / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}_{normalized}"
    return generate_single_pro_flash(prompt=prompt, size=size, reference=checked_ref, out_dir=session, target_palette=target_palette, palette_source=palette_source, reference_box=parsed_box)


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
    v = sub.add_parser("validate", help="Run deterministic staging image checks"); v.add_argument("image", type=Path); v.add_argument("--size", nargs=2, type=int); v.add_argument("--frame-size", nargs=2, type=int, help="Optional horizontal/vertical frame cell dimensions")
    c = sub.add_parser("compare", help="Create reference/candidate comparison PNG"); c.add_argument("reference", type=Path); c.add_argument("candidate", type=Path); c.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("preview", help="Make enlarged GIF preview of frame grid"); p.add_argument("image", type=Path); p.add_argument("--frame-size", nargs=2, type=int, required=True); p.add_argument("--out", type=Path, required=True); p.add_argument("--duration", type=int, default=100)
    s = sub.add_parser("scene", help="Compose staged assets side-by-side for scale/color review"); s.add_argument("images", nargs="+", type=Path); s.add_argument("--out", type=Path, required=True)
    pl = sub.add_parser("plan", help="Find matching references; does not generate artwork"); pl.add_argument("request")
    g = sub.add_parser("generate", help="Generate raw PixelLab output in a new Staging session"); g.add_argument("--prompt", required=True); g.add_argument("--size", nargs=2, type=int, required=True); g.add_argument("--ref", action="append", required=True, type=Path, help="Relevant path inside References; repeat up to four times"); g.add_argument("--ref-box", action="append", default=[], help="Optional corresponding crop as x,y,width,height, or none; repeat once per --ref"); g.add_argument("--palette-file", required=True, type=Path, help="Entity palette JSON inside Staging/palettes"); g.add_argument("--slug", required=True); g.add_argument("--seed", type=int); g.add_argument("--count", type=int, default=1, help="Requested number of images; abort before the provider request if the endpoint's fixed batch count differs"); g.add_argument("--style", help="Additional style direction; do not impose a restricted palette")
    one = sub.add_parser("generate-single", help="Generate exactly one PixelLab Pro Flash image in a new Staging session"); one.add_argument("--prompt", required=True); one.add_argument("--size", nargs=2, type=int, required=True); one.add_argument("--ref", required=True, type=Path, help="One style reference inside References or Staging"); one.add_argument("--ref-box", help="Optional crop as x,y,width,height, or none; crop must fit within PixelLab's canvas and 512px limits"); one.add_argument("--palette-file", required=True, type=Path, help="Entity palette JSON inside Staging/palettes"); one.add_argument("--slug", required=True)
    a = sub.add_parser("approve", help="Explicitly copy one staged PNG to Final without overwrite"); a.add_argument("image", type=Path); a.add_argument("--name", required=True)
    args = parser.parse_args()
    try:
        if args.command == "inspect": inspect_references()
        elif args.command == "validate":
            result = validate(args.image, tuple(args.size) if args.size else None, tuple(args.frame_size) if args.frame_size else None)
            if not result["passed_technical_checks"]: raise SystemExit(1)
        elif args.command == "compare": compare(args.reference, args.candidate, args.out)
        elif args.command == "preview": slice_preview(args.image, tuple(args.frame_size), args.out, args.duration)
        elif args.command == "scene": scene(args.images, args.out)
        elif args.command == "plan": print(json.dumps(plan(args.request), indent=2))
        elif args.command == "generate":
            for output in generate_asset(args.prompt, tuple(args.size), args.ref, args.ref_box, args.slug, args.palette_file, args.seed, args.style, args.count): print(output)
        elif args.command == "generate-single": print(generate_single_asset(args.prompt, tuple(args.size), args.ref, args.slug, args.palette_file, args.ref_box))
        elif args.command == "approve": approve(args.image, args.name)
    except SystemExit:
        raise
    except (ValueError, FileExistsError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
