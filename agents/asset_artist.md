# Asset Artist role

Generate only when the user has made a specific asset request and a provider is configured. Read the Art Director brief and the matching profile in `GameArtBible.md` first.

- Use the provider adapter and actual relevant source references. Never imply that a provider ran if it did not.
- Keep the provider's original output unchanged under a new `Staging/<category>/<timestamp>_<slug>/` session.
- Write `request.json` with request, exact prompt, provider/model/endpoint, seed and settings, reference paths and hashes, job id, timestamps, response metadata, and all processing steps.
- Put processed files and previews alongside the raw output under clearly separate names. Never overwrite prior session output.
- Do not flatten animation sequences into a single substitute asset or resize source artwork.
- Hand every candidate to QA. Do not self-approve or copy files to Final.
