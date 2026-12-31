# V0.6.13 — experimental CPU asset generation

This is a separate benchmark, not a production asset provider. It does not
modify the renderer, character registry, movement library or voice pipeline.

- Model: [OpenVINO LCM DreamShaper v7 INT8](https://huggingface.co/OpenVINO/LCM_Dreamshaper_v7-int8-ov), pinned revision in benchmark.py; approximately 2.29 GB.
- Backend: [OpenVINO GenAI](https://docs.openvino.ai/2025/api/genai_api/_autosummary/openvino_genai.html), CPU only, no inference API/token or PyTorch.
- Model card declares MIT, but the [DreamShaper v7 upstream model](https://huggingface.co/Lykon/dreamshaper-7) is CreativeML OpenRAIL-M. Review upstream terms before accepting assets for commercial use or redistributing weights.
- Test cases: one 512×512 character and two 768×448 environments, four
  inference steps, fixed prompts and seeds. Seeds are not a guarantee of
  identical outputs across devices or library versions.
- Pushes to the prototype branch that change benchmark files run the
  independent 30-minute GitHub Actions job. The normal render workflow
  may also run its usual regression checks independently.
- Model files are cached under ignored `models/hf/hub/`; draft images and
  benchmark JSON are uploaded under the job's artifact. No model weights or
  generated files belong in Git.
- The first run has model download/cache resolution, runtime initialization,
  per-image inference duration and Linux process peak RSS measurements.
  Compare a later cached run to evaluate warm-cache performance. Peak RSS is
  the process high-water mark, not whole-runner memory or instantaneous RAM.
- Installation and actual inference must be verified on the runner.

## Local CPU benchmark (optional)

From repository root, in a separate Python 3.11 environment:

```sh
python -m pip install -r tools/asset_generation/requirements.txt
python -m unittest discover -s tests -p test_asset_prototype.py
python -m tools.asset_generation.benchmark --run-name first-cpu-test
python -m tools.asset_generation.benchmark --offline --run-name cached-cpu-test
```

Output: `output/asset-prototype/<run-name>/`. A run name cannot be reused.
Use `--cases path/to/cases.json` for a bounded alternative data-driven test.

## Decision gate

1. Confirm completion within runner memory, disk and time limits. Inspect
   benchmark report and actual timing, including download and cached run.
2. Review images for clean outlines, full-body anatomy, clear margins and
   consistent art style; background needs usable walkable ground, depth,
   no unwanted figures/text and an appropriate widescreen crop.
3. Reject unsuitable drafts. The simple size/nonblank check is not visual QA.
4. Only after review and licensing assessment consider background import
   and explicit geometry/occlusion metadata. A character draft is NOT a rig:
   part separation, front/side views, pivots and poses must pass the existing
   standardized character QA before approval. No automated approval in this
   version. No production fallback is selected until benchmark results.
