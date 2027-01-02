# Game Art Bible

**Discovery baseline:** 2026-12-26  
**Source of truth:** the read-only `References/` directory.  
**Status:** observed from the eight files currently present; several Unity and animation details remain unverified because this workspace contains no Unity project.

## Art direction in one sentence

Continue this game's own richly shaded, high-detail pixel rendering: compact, readable silhouettes rendered with many deliberate color clusters, varied tinted contours, and dense material texture. “SNES-style” is context, not a substitute style target. Match the closest reference asset category and scene before inventing a new convention.

## Evidence and confidence

The catalog records file properties and categories. Evidence is uneven: there are two character animation strips, three environment or town sheets, one boss strip, and one gameplay screenshot. There are no clearly identifiable item, weapon, effect, or standalone NPC reference files in this snapshot. A category with no direct example is **unverified**, not permission to infer a generic look.

The original prompt describes a top-down 3/4 RPG. The images support a raised, oblique view of environmental objects and a gameplay scene with ground-plane characters, but the exact camera projection, sprite pivots, sorting logic, tile grid, and Unity import settings cannot be established without the project.

## Perspective, composition, and scale

- The town and forest sheets show roofs and upper surfaces together with visible front or side faces. Keep new architecture and large props consistent with that oblique, game-readable presentation; do not flatten them into pure map symbols or shift to isometric diamonds without a matching source.
- The Monsieur Maim stage is the authoritative scene-level relationship sample: small player, much larger boss, dense ground texture, large rock boundaries, vegetation, and dark ground openings coexist in a 384 × 216 view.
- Preserve recognizable silhouettes and clear ground contact. The stage suggests feet/contact points matter, but exact pivots and shadow rules are unverified.
- Asset canvas sizes are category-specific. A 768 × 105 boss strip appears to hold four 192 × 105 frames; a 1068 × 82 run strip appears to hold twelve 89 × 82 frames; a 162 × 34 strip appears to hold six 27 × 34 frames; and a 708 × 34 attack strip appears to hold twelve 59 × 34 frames. Treat these as visual layout hypotheses until exact alpha-cell analysis or project metadata confirms them.
- No universal tile size is established. The environment sheets are composite atlases with varied asset sizes, not evidence that every item occupies a single uniform tile.

## Pixel rendering and detail

- Use hard-edged pixel placement and deliberate clusters. The character strips show dense internal color changes and small highlight/shadow clusters; environment art uses still denser, material-specific texture.
- Do not flatten the art into a tiny palette. Measured unique RGB counts range from 71 in the boss strip to 62,227 in the night/burning town sheet, with 13,121 in the JPEG screenshot. These are per-file counts, not palette targets; compositing, antialiasing, and JPEG compression affect them.
- The PNG character strips have binary alpha (no partial-alpha pixels). Environment PNG sheets contain some partially transparent pixels. Preserve the measured source behavior for the closest category and inspect edges before treating those soft pixels as deliberate antialiasing.
- No global nearest-neighbor or resize policy is proven by the source files. Never resize originals. For new artwork, use the requested/native category canvas and avoid resampling unless explicitly requested.
- Texture complexity varies strongly by material. Match local reference density; do not “improve” a relatively simple character with extra rendering or simplify detailed foliage and stone into broad flat fills.

## Contours, color, and shading

- Contours are colored and material-aware in the supplied artwork; black is not a universal outline color. The boss has dark blue/purple contour regions, while environment edges often use deep greens, browns, or cool shadows.
- Use variable contour thickness where the source silhouette, overlap, or shadow calls for it. Internal boundaries and highlights define form; do not apply a uniform one-pixel black stroke to every asset.
- The scene and sheets show broad, distinct families: olive/yellow greens and warm earth for the forest floor; deep brown, ochre, gray, and cool blue-violet for stone; bright and dark greens for foliage; blue/cyan highlights and purple shadow colors in the boss; and warm straw, wood, and cloth ramps in town assets.
- Use `palette.json` as a measured reference of frequent opaque RGB values, not a strict indexed palette. High-detail assets may need asset-specific colors and ramps. The dominant values in a full sheet can reflect transparency padding or a particular asset and must not be imposed indiscriminately.
- Light direction and exact ramp ordering vary by asset and are not fully established. Follow the corresponding source image, preserve its highlight/shadow relationships, and avoid adding smooth gradients.
- The screenshot is JPEG, so its many near-colors include compression artifacts. Do not treat its raw pixel colors as a clean palette.

## Environmental art specification

- **Grass/ground:** the stage uses a busy olive, yellow-green, and brown ground field with small contrasting tufts and flowers. Texture is fine and distributed; it must not obscure characters or pits.
- **Dirt/paths:** warm ochre and brown clusters occur in the forest and town assets. Exact standalone dirt tile rules are not proven.
- **Rock/cliffs:** layered dark-brown and cool gray-blue masses use irregular silhouettes, crevices, and high-contrast facets. The stage's boundary rocks frame the playable ground.
- **Water/shore:** water and shoreline are visible in the stage screenshot, but JPEG prevents reliable edge/palette extraction. No tile connection grid is confirmed.
- **Trees/foliage:** forest atlas includes rounded canopies, trunks, roots, shrubs, flowers, and varied vegetation. Canopies have substantial color variation and layered texture; match an actual atlas example for new species.
- **Buildings:** town sheets show multiple roof, wall, doorway, shopfront, and night/burning variants. Keep roof planes and front faces readable and preserve their warm material ramps. The night/burning sheet is a distinct lighting/state profile; do not mix it into a daylight asset without a request.
- **Pits/openings:** stage has dark, nearly circular ground openings with irregular rims and local highlights. Their contrast is high enough to read as hazards/openings against textured ground.
- **Layering:** sheets present separate pieces and composite structures, but Unity ordering is unknown. Scene layering must be confirmed in-project; visual overlap alone is not proof of Y-sorting.

## Character and asset profiles

| Profile | Direct evidence | Observed conventions | Unknowns |
|---|---|---|---|
| Player / hero | `Rolan_horizontal_running-animation_NEW.png`, gameplay screenshot | Small richly colored humanoid; six apparent horizontal run frames; bright warm hair and clothing against cooler dark lower clothing | Other directions, idle/attack sheets, native canvas, timing, pivot |
| NPC | None clearly identified | No direct specification | Silhouette, scale, palette, directions, animation |
| Regular enemy | `Soldier_attack_r.png` | Small armored humanoid; twelve apparent right-facing attack frames; compact 59 × 34 apparent frame | Other actions/directions, timing, pivot |
| Mortimer | `Mortimer-Sprite.png` | Canonical design reference for Mortimer's face, armor, shape, and colors; his saved reusable palette is `Staging/palettes/mortimer.json` | Dimensions and animation layout of future requested assets |
| Boss | `Bog-bird_lift.png`, `Maim_run_d.png`, gameplay screenshot | Large distinct silhouettes; rich color ramps; organic boss in four apparent 192 × 105 frames; Maim strip appears twelve frames; scale can exceed player substantially | Exact frame sequence/timing, hitbox, pivot, directions |
| Terrain / tilesets | Forest and town sheets; stage screenshot | Composite sheets, detailed varied ground/edge/rock/vegetation pieces; no universal tile size established | Grid size, autotile topology, Unity Tilemap/RuleTile setup |
| Buildings / structures | Both town sheets | Multi-piece/composite buildings and shop structures, visible roof and front surfaces; day/night/burning variants | Exact modular snapping grid and sorting |
| Vegetation | Forest sheet | Multiple tree, shrub, flower, and grass forms; distinct silhouettes and dense foliage texture | Individual source dimensions/PPU, animation |
| Environmental objects | Forest/town sheets and screenshot | Rocks, roots, openings, fences and decorative props; material-aware contours and scene-scale variation | Exact category naming and pivots |
| Weapons / equipment / items | No clear reference in current inventory | Unverified | All rendering conventions and dimensions |
| Effects / particles | No clear reference in current inventory | Unverified | Palette, animation, transparency, timing |

## Animation rules

- Use a related character asset as the primary reference; keep identity, clothing, equipment, proportions, colors, contours, and ground contact stable across frames.
- Apparent strip layouts are recorded in `asset_dimensions.json` as hypotheses. Do not slice by those values automatically without user/project confirmation.
- The four supplied strips differ in frame width and height. There is no universal character frame size.
- Frame order and timing cannot be recovered reliably from filenames alone. No timing convention is specified.
- Keep raw strips, processed frames, and previews in separate session folders under `Staging/`. Inspect the sequence as a whole for alignment and visual flicker.

## Transparency and export

- Three of four character strips have fully transparent and fully opaque pixels only; no partial alpha was measured in them.
- All three environment PNG sheets include both full transparency and a small number of partial-alpha pixels. Preserve them unless edge inspection proves they are artifacts.
- The JPEG gameplay screenshot has no alpha channel and is a scene reference, not a sprite-export example.
- New deliverables should be clean PNGs unless the requested asset is explicitly a flattened scene preview. Retain actual alpha where the matching source category uses it; inspect fully transparent, partial, and opaque pixel counts.
- No naming standard is evidenced. `naming_conventions.json` proposes a reversible staging convention and labels it as a proposal, not an established game convention.

## Permanent generation rules

1. References are read-only. Final is protected; never replace an approved file without explicit authorization. Generate, process, and report only in Staging.
2. Match the closest original category and, where applicable, use several compatible references. Do not substitute generic Zelda/SNES art.
3. Preserve the high-detail pixel rendering, hard-edged clusters, rich color relationships, material-specific contours, and local shading. Do not impose a palette limit or generic outline.
4. Do not simplify or upscale/downscale existing artwork to accommodate a provider. If provider limits cannot match the reference detail or dimensions, report the limitation.
5. Preserve dimensions and frame alignment when known. Mark unknown dimensions and layouts as unknown; never silently infer a production slice.
6. Do not claim a provider call, QA pass, or Unity import happened unless it actually did. Keep provider integration configurable and credentials outside source files.
7. Technical checks are deterministic where possible. Visual QA must include side-by-side references and scene context; a score alone cannot approve an asset.
8. Nothing is promoted to `Final/` automatically. Present each result for explicit user approval.

## Unity integration status

No `Assets/`, `Packages/`, or `ProjectSettings/` directory was found in this workspace. Unity version, PPU, texture filtering/compression, mipmaps, slicing, pivots, sorting layers, Y-sorting, animation clip setup, Tilemap, and Rule Tiles are **unknown**. Do not create or change Unity import assets until the actual project is available and inspected.

## Open questions for later discovery

- Are the apparent strip divisions the exact Unity slice rectangles, and what are their pivots/timings?
- What grid sizes and adjacency rules are used in the environment sheets?
- Which assets correspond to NPC, inventory, weapon, effect, and interactive-object categories?
- What are the Unity import and render-order conventions?
- Can the selected image provider match the unusually detailed 192 × 105 boss frames and the project's own contours? This requires an authorized provider configuration and a small, explicitly requested generation trial; no artwork was generated during discovery.
