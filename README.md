# Game Art Director and Asset Workflow

Start with [GameArtBible.md](GameArtBible.md). It records the observed art style and marks facts that remain unverified. Original images in `References/` are read-only. Generated and processed assets belong in `Staging/`. `Final/` is reserved for explicitly approved assets.

## Files

- `reference-browser/index.html`: filterable visual catalog with thumbnails and measured metadata.
- `reference_catalog.json`, `palette.json`, `asset_dimensions.json`, `art_spec.json`, `naming_conventions.json`: machine-readable baseline.
- `Staging/reference-contact-sheet.png`: overview of the eight discovered references.
- `gameart.py`: image inventory, staging QA, comparison, animation preview, scene preview, reference plan, provider generation, and explicit approval CLI.
- `agents/`: durable Art Director, Asset Artist, and independent QA role instructions.
- `providers/pixellab.py`: credential-gated PixelLab REST adapter.

## Setup

Python 3.10+ and Pillow are required:

```powershell
python -m pip install -r requirements.txt
```

Pillow 12.3 was available and the test suite passed in the current workspace.

## CLI

```powershell
python gameart.py inspect
python gameart.py plan "new forest enemy"
python gameart.py validate Staging/enemies/session/enemy.png --size 59 34
python gameart.py validate Staging/enemies/session/walk.png --frame-size 59 34
python gameart.py compare References/Soldier_attack_r.png Staging/enemies/session/enemy.png --out Staging/enemies/session/compare.png
python gameart.py preview Staging/enemies/session/walk.png --frame-size 59 34 --out Staging/enemies/session/walk-preview.gif
python gameart.py scene Staging/enemies/session/enemy.png Staging/environment/session/tree.png --out Staging/session-scene.png
python -m unittest discover -s tests -v
```

`inspect` refreshes the machine-readable reference catalog and preserves the manual category/layout notes for known assets. The catalog and HTML browser both need a manual category update when new references are added.

All generated image outputs and reports stay in Staging. Frame geometry is only checked when the user supplies a frame size; the tool does not assume a universal slice grid. Partial alpha and repeated frames are reported for review rather than treated as universal failures.

### Explicit approval

After reviewing a specific staged PNG, the user may copy it to Final with:

```powershell
python gameart.py approve Staging/enemies/session/enemy.png --name ForestEnemy_v01.png
```

The command refuses to replace an existing destination. Generation and QA do not invoke it automatically.

## PixelLab provider

PixelLab publishes a REST API and MCP server with character, image, animation, editing, and tileset tools. The REST adapter uses the documented `generate-image-v2` endpoint, reference images, asynchronous job polling, and raw PNG response storage. See the [PixelLab API schema](https://api.pixellab.ai/v2/openapi.json), [MCP page](https://www.pixellab.ai/mcp), and [integration guide](https://www.pixellab.ai/docs/ways-to-use-pixellab).

Published features do not prove style fidelity for this game. No live provider request has been made because an account token is not configured. A mocked end-to-end test exercises submit, poll, output saving, and provenance recording. A live reference-conditioned test and human style review are still needed.

Set the token in the environment, not in source:

```powershell
$env:PIXELLAB_API_KEY = '<your token>'
```

Example (this invokes a paid provider request):

```powershell
python gameart.py generate --prompt 'A bog bird boss lifting its wings, with a readable compact silhouette and richly clustered feather shading.' --size 192 105 --ref References/Bog-bird_lift.png --ref-box 0,0,192,105 --slug bog-bird-lift-test --seed 17
```

The command requires an explicit prompt, dimensions, reference, and slug. PixelLab style references are limited to 512 pixels per side; use an explicit `--ref-box x,y,width,height` crop for a larger sheet, as above. It does not resize the source and records crop coordinates, source hashes, provider/job, prompt/settings, response metadata, and output hashes in `request.json`. It writes only to a new `Staging/generation/<timestamp>_<slug>/` folder. If credentials are missing, it fails before contacting the provider.

## QA limits

Automated checks establish file facts such as dimensions, PNG format, alpha counts, empty frames, and duplicate frames. They cannot decide whether a sprite matches the game’s silhouettes, anatomy, color relationships, detail density, shading, or scene readability. Side-by-side and scene previews support review but do not auto-approve. Use `agents/asset_qa.md` for the visual review checklist.

## Unity status

No `Assets/`, `Packages/`, or `ProjectSettings/` directory was found in this workspace. Unity version, PPU, filtering/compression/mipmaps, pivots, sorting, animation setup, Tilemap, and RuleTile conventions remain unknown. Inspect the actual Unity project before adding an importer or changing any Unity assets.
