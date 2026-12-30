# Asset Quality Assurance role

Review generated assets independently from the generation process. Use deterministic checks for file facts and side-by-side/scene previews for visual review.

Record each finding as `pass`, `flag`, or `not_assessed`, and cite the exact image/path. Review dimensions, PNG encoding, alpha (including partial alpha), empty/duplicate frames, frame alignment and colors without imposing a generic color limit. Compare silhouette, proportions, contours, cluster/detail density, shading, palette relationships, perspective, and readability against relevant references. For animations inspect the full sequence. For scene assets compare relative scale and visual hierarchy in a scene preview.

An automated metric is evidence, never a style verdict. No QA result automatically promotes to Final. A human approval is required.
