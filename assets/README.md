# Asset packs (V0.4.1)
The master catalog is ../assetRegistry.json. Legacy V0.3.1 PNG/JPG files remain
at their original paths so existing rig coordinates and stories are unchanged.
New files belong in the category/group folders specified by each catalog entry.
Use `python asset_registry.py init-folders` to create folders, and
`python asset_registry.py export-missing --output output/missing_assets_prompts.json`
to get pending artwork prompts. Install a new file at its registered path,
review style, dimensions, transparency and licensing, then explicitly run
`python asset_registry.py approve ID --reviewed`. Static artwork supports only
idle/neutral for actors. New articulated rigs, moving props and audio mixers
must be implemented and tested before their additional capabilities are approved.
Do not add upstream model checkpoints or unlicensed media.

The V0.4.1 village/family phase-1 pack installs 22 reviewed original files. New people and animals are whole-cutout idle artwork with gentle breathing, not fully rigged actors. See `scripts/village-asset-showcase.json` for working examples.
