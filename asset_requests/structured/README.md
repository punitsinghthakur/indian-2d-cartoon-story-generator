# Structured visual briefs (GitHub CPU draft review)

Add a JSON list of one or more draft requests (up to six total across the
directory), following `post-office-pilot.json`. Each request specifies unique
ID, character/background kind, image dimensions, seed and all seven visual
fields: subject, style, composition, details, palette, lighting, constraints.
The compiler validates and combines them in a stable order into the existing
OpenVINO LCM benchmark prompt format. JSON is input guidance, not a semantic
guarantee. The pinned model, four steps, and dimensions are CPU-bounded.

GitHub Actions **Structured AI Asset Review** runs the model and exports
the compiled prompts, PNGs, and performance report. Do not confuse new draft
character art with a rig: the current model cannot automatically turn a single
image into the approved multi-view layered rig. Actual animated pilot
characters are new JSON-designed wardrobe looks reusing existing tested bases.
A failed or unsuitable AI draft never changes the production registry.

The post-office pilot uses the previously generated real draft from
GitHub run 52901428913, composited with the new hash-pinned landmark layout.
The durable registered PNG is independent of the prior Actions artifact's
retention. The original layout remains a separate draft review workflow.

## Model provenance

The pinned OpenVINO [model card](https://huggingface.co/OpenVINO/LCM_Dreamshaper_v7-int8-ov/tree/340a03e5488f36f7f222e6efa29819850ad7e4be)
and upstream [LCM card](https://huggingface.co/SimianLuo/LCM_Dreamshaper_v7)
declare MIT; [DreamShaper 7](https://huggingface.co/Lykon/dreamshaper-7) declares
CreativeML Open RAIL-M. Respect all upstream use restrictions; do not assume
converted model metadata cancels those terms. Only original, benign story
art is requested. No model weights are committed, and no third-party
characters or artwork are requested.
