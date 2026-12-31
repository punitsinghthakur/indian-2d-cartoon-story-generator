# Background landmark review (V0.6.15)

For a generated background that has good geometry but misses an important
location detail, reuse its exact source rather than running inference again.
Add a new JSON layout (see `bg_village_post_office_composed.json`) and original,
transparent RGBA PNGs in `landmarks/`. Each layout declares:

- A new unique `bg_...` ID and description; the original draft is never replaced.
- The original draft request ID, Actions run ID, exact same-repository artifact
  name, request fingerprint and SHA-256 of its 768×432 crop.
- Each landmark's ID, PNG filename, content SHA-256, purpose and pixel box
  `[x,y,width,height]` on the 768×432 canvas. Keep the sprite aspect ratio and
  place it clear of the walk ground line; boxes may not overlap.
- The preview walker path: normalized from/to x, ground y and character height.
  Choose these after visually examining the source. This is not AI geometry
  detection or semantic verification.

Push to the current feature branch. **AI Background Landmark Review** validates
requests, skips ready IDs, and rejects collisions. It downloads the exact
source Actions artifact (read-only Actions permission), verifies the original
request, raw image/report and exact crop, and alpha-composites the supplied
layers. The source must still exist: 14-day artifact retention means this
workflow fails closed if expired, not by silently generating a different image.
The layer checks bound size, require alpha and visible pixel changes, and
preserve the plate outside the authored boxes.

The job does NOT install OpenVINO, download a model or call an inference/API
service. It produces a new draft plate, planned registry candidate, review
JSON and 6-second silent farmer-walking preview (72 frames, with 3 sampled
frames), rendered via a discarded sandbox copy. The approved production
registry/assets and rig/voice/render code are untouched.

Visual review still determines whether the landmark is in character, readable,
perspective-correct and suitable for the intended scene. The field
`production_approved` is always false, and passing tests is not approval.
For durable reuse, the reviewed PNG and manifest must be explicitly approved
and committed in a later version; normal rendering never auto-imports a draft.
Future layers and layouts use the same JSON/PNG format, no new Python code.
