# Game Art Director and Asset Workflow

This workspace is the source-aware staging area for extending the game artwork. Start with [GameArtBible.md](GameArtBible.md); it records the observed visual rules and the limits of the current evidence. No artwork was generated as part of discovery.

## Current workspace

- `References/`: original art; read-only.
- `Staging/`: contact sheet and all future generated/processed work.
- `Final/`: approved assets only.
- `reference-browser/index.html`: open this file in a browser for a filterable visual catalog.
- `reference_catalog.json`, `palette.json`, `asset_dimensions.json`, `art_spec.json`, `naming_conventions.json`: machine-readable reference baseline.
- `gameart.py`: initial local CLI for reference inventory, technical staging validation, visual comparison, frame previews, scene strips, reference planning, and explicit approval copy.

The browser embeds the initial measured inventory. After adding references, refresh the static browser/catalog alongside `reference_catalog.json`; `python gameart.py inspect` writes a fresh `reference_catalog.latest.json` inventory.

## Setup

Python 3.10+ is recommended. Image tools use Pillow:

```powershell
python -m pip install -r requirements.txt
```

Network access prevented installing Pillow in the current environment. The contact sheet and measured baseline were produced with Windows .NET image decoding; the Python CLI has not been run here. Install dependencies in an environment with package access before using it.

## CLI examples

```powershell
python gameart.py inspect
python gameart.py plan "new forest enemy"
python gameart.py validate Staging/enemies/session/enemy.png --size 59 34
python gameart.py compare References/Soldier_attack_r.png Staging/enemies/session/enemy.png --out Staging/enemies/session/compare.png
python gameart.py preview Staging/enemies/session/walk.png --frame-size 59 34 --out Staging/enemies/session/walk-preview.gif
python gameart.py scene Staging/enemies/session/enemy.png Staging/environment/session/tree.png --out Staging/session-scene.png
```

All image outputs go to `Staging/`. The paths for candidate images and comparison output are guarded to stay inside Staging; reference paths for comparisons must stay inside References. Frame dimensions must be supplied from a verified slice plan; the tool will not infer frame cells.

### Approval

Only use this after reviewing the exact staging file and deciding to approve it:

```powershell
python gameart.py approve Staging/enemies/session/enemy.png --name ForestEnemy_v01.png
```

This copies a PNG to Final and refuses to overwrite an existing destination. The command is an explicit user action; generation and QA never promote assets.

## Agent roles and workflow

The intended roles are kept modular rather than implemented as an orchestration framework:

1. **Art Director** reads the Bible, classifies a request, selects same-category references, and records uncertain constraints.
2. **Asset Artist** invokes a configured provider, saves immutable raw output and request metadata under a new Staging session, and creates processed variants separately.
3. **QA** runs deterministic file/dimension/alpha checks and prepares side-by-side and scene previews. Human review remains necessary for style, silhouette, palette relationships, animation consistency, and scene readability.

`plan` currently provides simple catalog matching only; it does not author a final prompt, invoke a model, or claim generation. Provider integration is not configured. No Unity project was found, so no Unity importer or scene/animation modification is included.

## Provider investigation: PixelLab

PixelLab documents both a REST API and an MCP server. Its API docs list text/reference image generation, persistent multidirectional characters, image editing/inpainting, character animation, and connectable tilesets. The MCP page describes more than 120 tools, including characters, animation, tilesets, maps, UI, and pixel editing. See [PixelLab API docs](https://api.pixellab.ai/v2/docs), [MCP integration](https://www.pixellab.ai/mcp), and [ways to use PixelLab](https://www.pixellab.ai/docs/ways-to-use-pixellab).

This establishes published capabilities only. It does not demonstrate that the provider reproduces this project's more detailed source style. PixelLab requires an account token/credits, and none is available in this workspace. No MCP server is attached to this session and no API request has been made. Therefore the workflow does not expose a fake “generate” command or claim an end-to-end generation test.

When configured, keep the provider behind an adapter with a stable `generate(request, references, output_dir)` contract. Store `PIXELLAB_API_KEY` in the environment or a local ignored secret store, never in source. Preserve the provider job ID, exact endpoint/tool, prompt, dimensions/settings, reference filenames, raw response, and output hashes in a per-session `request.json`. Start with a small reference-conditioned trial and evaluate against the most relevant original; do not silently reduce resolution or palette to satisfy a model limit. The official API docs should be checked at implementation time because endpoints, models, and requirements can change.

## Validation limits

- Automated checks can confirm dimensions, image type, alpha, empty output, repeated frames, and palette statistics. A color-count difference alone is not a rejection; source art itself has high complexity and JPEG values are compressed.
- The current CLI is a foundation, not a complete semantic or independent visual QA agent. It cannot prove pixel-cluster style, anatomy, world scale, frame coherence, or Unity rendering compatibility.
- The reference catalog's apparent frame cell dimensions are visual estimates. Verify them against Unity or source animation metadata before slicing production assets.
- Keep raw provider output. Never overwrite References, and never overwrite a file in Final.

## Unity status

No Unity project structure (`Assets/`, `Packages/`, `ProjectSettings/`) exists in this workspace. Unity version, PPU, import filters/compression/mipmaps, sprite pivots, sorting and Y-sorting, animation conventions, Tilemap, and RuleTile setup remain unknown. Inspect the actual project before implementing an importer; do not infer standard Unity settings.

## Discovery assets

`Staging/reference-contact-sheet.png` is a visual overview generated from all eight available reference images. It is a derivative contact sheet; originals remain untouched.
