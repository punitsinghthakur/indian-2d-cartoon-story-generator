# GitHub Actions background requests (V0.6.14)

Add a JSON file here using the same schema as
[bg_village_post_office.json](bg_village_post_office.json). No local model,
GPU, API token or paid inference service is needed. Every request contains:

- `id`: unique background ID starting with `bg_`, equal to the filename stem.
- `description`: short description, optionally in Hindi.
- `prompt`: English 2D environment description; specify an unobstructed
  foreground, suitable camera angle, and no actors/text.
- `seed`: an integer for the model's random generator.

Push new/changed request JSON or model settings to the working feature branch.
The **AI Background Drafts** workflow
plans missing requests, skips already-ready registered backgrounds, and
rejects collisions with aliases or unapproved/invalid entries. At most 12
requests are allowed in a run; two jobs may execute in parallel. This is
a standalone job, not part of normal video rendering.

The pinned OpenVINO INT8 model generates a 768×448 RGB image using four steps.
An exact request/model/runtime fingerprint addresses each independent
draft cache. On an exact GitHub cache hit, no OpenVINO install, model
download or inference occurs. The job validates the cached image and report
hashes, then exports a non-distorted 768×432 center crop. A miss generates
a new draft. The immediate reuse check exercises cache-only mode.
GitHub cache scope/eviction can cause a miss on another branch or later run;
the Actions artifact is retained for 14 days, not permanent asset storage.

The workflow produces:

- raw image, 16:9 background, benchmark and draft/review JSON;
- a 6-second silent walking preview using the existing farmer, plus three
  sampled frames and preflight report;
- draft metadata and exact image/report hashes.

The preview uses a temporary isolated copy of the existing project and a
temporary registry entry solely for strict render preflight. Its ground
line (y=.90) and path are diagnostic defaults, not measured geometry of the
new art. No production asset, registry, voice or renderer is changed.
Review the real draft for style, unwanted objects, visible ground, perspective,
crop and actor placement. Reject unsuitable art. Do not treat generated
backgrounds as approved simply because the workflow passes.

For durable reuse across branches, commit only an explicitly reviewed,
license-checked background and its manifest entry via the existing registry
approval process in a later reviewed step. This version does **not** auto-approve
or automatically mutate the repository. The request JSON is the input;
unknown story IDs do not silently invoke AI during normal rendering.

For a usable draft with a missing landmark, see [background landmark review](../background_layouts/README.md). This independent workflow can reuse the exact prior artifact without another inference.
