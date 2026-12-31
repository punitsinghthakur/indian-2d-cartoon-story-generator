# Changelog

## V0.6.16 — Front-dialogue staging and diverse reusable cast
- New TXT plans opt into shared front-facing stationary dialogue; new JSON can use `settings.dialogueStaging: "front"`. Full-body wide shots, slight group arc, actual-speaker talk gating and listener gaze; supported three-quarter rigs retained. Walks, posture, doors and hand-prop choreography are not restaged.
- 15 approved data-only wardrobe looks with distinct clothing, accessories, and skin/hair palettes (82 ready character IDs, 35 standardized). Planner discovers approved looks automatically; warns if exhausted. These looks reuse existing base rigs, not new body/face geometry.
- Ramu story cast refreshed consistently; 25 dialogue scenes restaged, all 51 scenes/96 lines retained, unchanged Hindi voice plan and pacing. Local 12.13s actual Hindi audio before/after preview, all 25 restaged scene frames and 15-look contact sheet visually reviewed.
- 103 targeted tests PASS, 50 previous JSON preflights match, all 67 prior character IDs ready and 116 old idle/talk sample frames pixel-identical. Full CI and full-story final render pending.

## V0.6.15 — Data-driven background landmark review
- Compose hash-pinned original transparent landmark art over an existing real
  AI background draft; reusable layout JSON, controlled pixel boxes and walk
  path. No new model inference or paid API.
- First candidate has a red mailbox and bilingual post-office sign, actual
  6-second walking preview and planned manifest. Draft only; visual review first, then a separate durable pilot plate. The composed
  draft workflow never auto-approves assets.
- Separate GitHub artifact-to-preview workflow; exact source and sprite hashes,
  visible-region checks, fail closed on unavailable source. New tests and
  complete previous-version hash audit pass locally; GitHub CI passes all
  460 tests and all 34 steps, including actual Hindi 1080p render.
- Pilot story `ek-chitthi-ka-safar.json` (speech-led timing, action-only minimums): two newly registered JSON
  wardrobe looks, durable new post-office plate, walking, two-way dialogue,
  letter grip and handoff, front-view reaction. No new animation or voice engine.
- Pilot voice-pacing follow-up: remove unnecessary scene floors; preserve natural
  pauses, walking and handoff timing. Voice settings and engine unchanged elsewhere.
- Structured JSON visual briefs for new postman and sorting-room image drafts:
  validated prompt composition, isolated GitHub CPU benchmark, no auto-rig
  claim or automatic registry mutation.

- Directed new Ramu folktale: 51 scenes and 96 lines, four reviewed original CPU
  AI backgrounds, reusable cast, new static firewood and approved grain-sack
  and land-document grip data. Speech-led pacing and action-only scene floors.

## V0.6.14 — GitHub-only background draft automation
- Data-driven background requests; skip approved IDs, reject collisions, exact
  fingerprint cache with image/report integrity checks and no re-inference on hits.
- New rural Indian post-office request, 16:9 crop and isolated 6s existing-rig
  walking preview with frame/preflight artifacts. Production registry untouched.
- Local offline tests and diagnostic fixture preview pass; actual new AI image
  and cross-run cache restore await GitHub Actions. Manual visual approval required.

## V0.6.13 — CPU asset-generation prototype (experimental)
- Separate pinned OpenVINO INT8 LCM benchmark and branch-triggered Actions job;
  one character and two environment drafts, four inference steps, cache,
  timing, peak process RSS and downloadable report. No paid inference API.
- Offline tests cover case validation, output isolation, draft status and
  failed image checks. No change to approved assets, rig, voice or renderer.
- Actual model inference, visual review, license assessment and production
  asset/rig integration remain pending.

## V0.6.12 — A stationary observer in automatic interaction shots
- Explicit two-person Hindi narration: one verified walker and one distinct
  standardized front-idle observer. Measured positions for daytime forest,
  village and school-ground profiles. Wide camera, original mover path and
  targeted occlusion retained.
- Conservative fallback for unknown observers, unsupported layouts, dialogue,
  custom placement, or conflicting actions; no arbitrary multi-actor paths.
- New sample `scripts/auto-scene-observer.txt` and planner/raster tests. Old
  character motion, voice settings and existing one-actor profiles unchanged.

## V0.6.11 — Expanded automatic scene interaction coverage
- Six more measured background/action combinations: night forest and riverbank
  tree passage; village day, village night, market and school playground
  stop/turn/return. Nine combinations total, using the same pose library,
  depth masks and path renderer.
- For a verified interaction with an explicit/current forest location, a
  generic night cue alone no longer relocates the shot to the village.
  An explicit new location still wins.
- Geometry is stored in shared profiles, including right-to-left tree passage
  on the riverbank. No per-story/character animation code or new art/API.
- Sample `scripts/auto-scene-coverage.txt`; coverage, rig compatibility,
  masking, night-location and return-state regression tests.
- Scope is unchanged: a single clear grounded mover, verified geometry and
  distinct narration-only shots. Other doors/objects, arbitrary painted
  background analysis and group paths still need review.

## V0.6.10 — Automatic scene interactions from Hindi TXT
- Reuse the verified forest tree mask, grounded road turn and veranda entry
  from V0.6.8–9. Explicit single-actor narration builds the original
  `walk_path`, `occluders`, `doorway`, camera and SFX schema automatically.
- Shared measured background profiles; door latch endpoint derived from the
  selected rig's hand geometry. A compatible wardrobe look needs no new code.
- Conservative cue detection (Unicode normalization, completed motion, single
  clear subject); warn and keep normal acting for unverified backgrounds,
  unresolved groups, repeated/negated requests, prop/posture conflicts or an
  incompatible rig. No changes to authored JSON movement.
- Optional `minimum_duration` prevents fast narration from truncating an
  auto-paced action shot, without affecting earlier scenes.
- Original three-scene Hindi TXT example `scripts/auto-scene-interaction.txt`;
  tests in `tests/test_auto_scene_interactions.py`.
- Scope: measured backgrounds only, eight grounded walkers, one interaction
  per narration-only scene; entry interior is a separate shot. No arbitrary
  background analysis, multi-person path planning or word-level synchronization.

## V0.6.2 — Story coverage: every painted place, missing places, rain clouds
- Hindi words for the 17 painted backgrounds the planner could not reach: barn (`खलिहान`), hut (`झोपड़ी`), modern house, living room and kitchen (`बंगला`, `सोफ़े`, `किचन`), children's room, school playground, royal garden, temple sanctum (`मंदिर के अंदर`), Jagannath temple, Ganga ghat, heaven (`स्वर्गलोक`), haunted haveli hall, foggy forest, cursed banyan, haunted well, village path (`रास्ते में`). Every approved background now has words.
- Place rules can be phrases as well as single words; the first matching rule wins and both nukta spellings match.
- `missing_locations` in `hindi_roles.json`: places that have only a planned background (station, police station, court, office, bus stop, cow shed, garden, dhaba, library, bridge, waterfall, mountains, cave, desert, lake, sea, cremation ground, graveyard, basement, ruins, terrace, bedroom, bathroom, battlefield, prison, underworld, space, moon, highway). The planner names them in a warning instead of silently keeping the old place.
- Rain from the planner is now `environment` rain (`rain` 0.6, `wind` 0.3, `overcast` 0.8): rain in two depths, dimmer light and a grey sky. `बारिश शुरू`, `बरसात होने लगी` and `पानी बरसने लगा` also start rain; `बादल छा`/`बादल घिर` give clouds without rain.
- New `environment.overcast` (0–1): blue sky and white clouds in the upper part of the painted background turn rain-cloud grey; trees, roofs, people and props keep their colours. The darkened plate is made once per scene. Scenes without it render exactly as before.
- New outdoor places for weather and the chair rooms `bg_modern_house_living` and `bg_bedroom_kids`.
- Story `scripts/badal-wala-din.txt` (barn, clouds on the path, rain on the farm, a hut); tests `tests/test_story_coverage.py`. Two older rain tests expect the new rain.
- Limits: places are found only from listed words; a painted bed in a background (the hut) is not used as a seat, so the planner's charpai stands beside it; the sky is found by colour, so a pale blue wall high in a picture also turns grey.

## V0.6.1b — Three new bases from existing art, nine new characters
- New standard bases, cut from existing project art with `tools/convert_to_standard.py` (no new painting), rigged, checked and approved like the first two:
  - `char_std_man` (kurta-dhoti, from `char_father_village`): legs, so it also runs;
  - `char_std_woman` (sari, from `char_teacher_female`);
  - `char_std_girl` (ghagra-choli with two braids, from `char_kid_girl`).
  Each walks, talks, sits and sleeps (side view), and holds, picks up and hands over props. Each has a `wardrobe.json`.
- Nine looks:
  - man base: `char_kisan`, `char_dukandar`, `char_pujari`, `char_dada`;
  - woman base: `char_maa`, `char_sabziwali`, `char_chachi`;
  - girl base: `char_girl_b`, `char_girl_c`.
- Hindi planner: `किसान`, `दुकानदार`/`सेठ`, `पुजारी`/`पंडित`, `दादा`/`नाना`, `माँ`/`बहू` and the new words `चाची`/`बुआ`/`मौसी` and `सब्ज़ीवाली` choose these looks. `पिता`/`पापा`/`बाबा`/`चाचा` choose the man base, `शिक्षिका`/`मैडम` the woman base, `लड़की`/`बेटी`/`बच्ची` the girl base. `छात्रा` keeps the school-uniform girl. A second named man, mother or girl gets the next look (`alternates`).
- New head extra `beard`: from the sideburns round the jaw, a little below the chin, open over the lips, with an outline and hair strokes. Made for the man base.
- Wardrobe rules:
  - `rows` limits a material to canvas rows (a gamcha above the waist, the dhoti in the kurta slits below it);
  - clothes and hair now also recolour the talking mouth sprites (`mouth_*` in `parts`). Before, a look showed the base's collar colour, and the moustache stayed dark, whenever the character spoke. This also fixes the V0.6.1a looks, which were refreshed;
  - `min_width: 1` on hair removes the speckled fringe along outlines when hair turns white.
- `tools/convert_to_standard.py`: a view-level `repair` (fill leftovers from the art's own pixels: `v`, `left`, `right`, `above`, `below`, or copy from another layer) and a part-level `drop` (clear one cloth colour). Earlier guides give the same parts as before.
- Seats from the planner fit the sitter's legs. A chair or charpai to sit on used to be three quarters of the character's height, so an adult with legs sat with the feet hanging in the air (first seen with `char_dada`). The planner now makes the seat 0.9 of the highest one on which the seated feet, or a long garment's hem, still reach the ground (`skeleton_rig.max_grounded_seat`, the same test the seated pose uses). A bed to sleep on keeps its size. Story JSON seats do not change.
- Story `scripts/nayi-fasal.txt` (five scenes, nine of the new characters); tests `tests/test_new_bases.py`. Planner tests now expect the new characters. Tests that check an old character's limits name it explicitly: the fallback test gives `दादा` the old artwork, which has no gesture; the sitting test gives `माँ` the village mother, which has no seat rig; the fear test gives `मुनिया` the painted three-quarter girl.
- Limits:
  - the sari and ghagra bases do not run (the planner keeps their default acting and says so);
  - the beard is for the man base only;
  - white hair on the woman base leaves one darker eyebrow;
  - the man's side dhoti has a straight back edge;
  - small repair smudges on the woman's back and the girl's waist show only when an arm moves.

## V0.6.1a — New characters by changing clothes
- A *look* is a new character made from a standard base (`char_std_grandmother`, `char_std_kid_boy`). It keeps the base's joints, every action, sitting and sleeping, held props, faces and lip sync. It changes clothes, hair and skin colours, can add a print (`dots`, `buti`, `stripes`, `checks`), and draws head extras: `glasses`, `bindi`, `tilak`, `moustache`, `topi`, `pagdi`. A look needs a registry entry only (`base`, `look`), no rigging and no code (`cartoon/skeleton/looks.py`).
- Each base names its materials once, as colour ranges, in `wardrobe.json`. A sari border is told apart from the necklace by its width, irises are spared from hair colour, and the shading of folds and shadows is kept.
- `tools/character_look.py`:
  - `masks <base>`: a material map of the base;
  - `add <id> --base --look --description`: checks the look, draws the preview and a review sheet, and writes the registry entry and the voice;
  - `refresh <id>`: re-approves a look after its base changed.
- The registry pins the base's rig and wardrobe hashes. Preflight reports a changed base and says what to run.
- New characters: `char_nani` (light sari, red border, white hair), `char_padosan_amma` (green sari with buti), `char_kid_boy_b` (striped shirt), `char_kid_boy_c` (green shirt, glasses).
- Hindi planner: `नानी` chooses `char_nani` and `पड़ोसन` chooses `char_padosan_amma`. A second or third named person of the same role gets the next look (`alternates` in `hindi_roles.json`), so two boys are no longer twins.
- Story `scripts/nani-ka-ghar.txt`; tests `tests/test_character_looks.py`.
- Limits: the body shape, face and kind of garment stay the base's. Looks of one base standing together have similar faces.

## V0.6.0 — Production-ready release: a new Hindi story from text to MP4
- New story [`scripts/mele-ka-din.txt`](scripts/mele-ka-din.txt), 6 scenes: courtyard, well, fair, temple in the rain, night. Written as plain Hindi text and planned and rendered with no code for the story. The first run found four general gaps, fixed in the engine (not for this story), and the story was then run again with its words unchanged:
  - weather (`बारिश होने लगी`) works in every outdoor place, listed in `hindi_roles.json` (`outdoor`), not only six;
  - a greeting after a name (`दादी, प्रणाम!`) is a namaste;
  - food comes into the hand when eating starts or when it is served, not at the start of the scene;
  - a feeling the narration names (`मुनिया रो रही थी`) stays on that character's face until the narration names another, with their own lines shown on top.
- An authored `scared` face still needs the front or side view (preflight, unchanged). A narrated fear therefore does not stay on a painted three-quarter character; their own scared lines still show it.
- README quick start: Hindi text → plan → MP4 (locally or with GitHub Actions).
- Tests `tests/test_release_v060.py`.
- Known limits: the village mother has no namaste; the rain does not darken the sky; a hand-over between two characters is not planned.

## V0.5.9 — Gaps closed before V0.6.0
- Faces: every village human and the legacy `woman`, `elder` and `farmer_walk` show `happy`, `angry`, `sad`, `scared` and `surprised` and look at the speaker (`cartoon/rigs/face_emotions.py`). Only the eye and mouth area changes, and `neutral` is the untouched painting. Turnaround views move only the brows: the brow is separated from the eye by shape, not by colour.
- Script planner: narration triggers 12 actions plus sit, sleep and stand. Each clause has its own subject, and pronouns continue the previous subject. Auxiliary verbs, nukta spellings and false gives (`जवाब दिया`) are handled. Standardized characters get hand props, and a chair or charpai under them when they sit or sleep.
- Hand props held for part of a scene: `held_props` items take `from`/`until` line cues. Preflight checks the free-hand rules wherever a window or beat starts. The planner uses this to hand over a served thali and to put a glass down before sleeping.
- Emotion words: more cues, stems, nukta normalisation and negation (`घबराओ मत` stays neutral). A bare `क्या?!` is surprised.
- Delivery: fear trembles (a slow vibrato and a loudness tremor) and surprise starts high and falls. Both are deterministic.
- Camera: a held close-up slides or zooms until no neighbour is cut at the frame edge (`camera.clear_neighbours`).
- Checked: the ducking of music and effects end to end with recorded speech (music −12.4 dB and effects −4.4 dB under speech, recovered in the gaps). Every old golden frame, pose hash and preflight result is unchanged.
- Showcase `scripts/pre-release-showcase.txt`; tests `tests/test_pre_release_gaps.py`.
- Not included: shadows on sloped ground, faces for spirits (neutral by design), more characters converted to the standard format, a planned hand-over between two characters (the server mimes; the thali appears in the eater's hand).

## V0.5.2b — Pick up, put down and hand over props (standardized characters)
- `prop_tracks` now work for standardized characters (`cartoon/skeleton/prop_handoff.py`), side view: a prop rests on the floor or a table (`ground`: bottom centre) or is held by one named character and hand. It keeps the size it had in its first owner's hand, also in a smaller character's hand.
- Pick up / put down: in a `pick` beat the hand goes to the prop's grip point by IK; the bend follows the grip height, characters with legs crouch as far as needed (hips stay above the knees), a sari bends but never crouches. Hand-over: both characters `give` and the prop changes hands at a point between them, chosen from their shoulder distance and arm lengths. The arm blends from the held position to the grip, so nothing jumps at a change.
- Preflight checks every change on the rendered poses (gap under max(3, .009 × frame height) px) and says what to fix: where to stand (`x`, or the `end_x` of the walk that brings the character there), where to put the prop, a table instead of the floor for a sari, which way to face, the beat window for the change, plus format errors (no grip, `height`, two ground states, a hand change within one character, `walk_path` owners, front view).
- Reaching low: the thigh bends out of the pelvis and rigid thigh/shin pieces close the knee, so wide shorts no longer open a see-through gap in a deep crouch (only in these new poses: every V0.5.1/V0.5.2a pose is unchanged).
- Village `prop_tracks` (V0.4.x) unchanged; a track nobody owns yet belongs to the standardized model when the whole cast is standardized.
- Showcase `scripts/prop-handoff-showcase.json` (thali from a table, thali to Mohan, glass to seated Mohan, bag from the floor, bucket put down); tests `PropHandoff` in `tests/test_skeleton_rig.py`.
- Not included: moving a prop between two hands of one character, props that turn in the hand, hand-overs in the front view.

## Code layout (between V0.5.2a and V0.5.2b)
- The 61 Python modules that sat together at the project root now live in the `cartoon` package (`rigs`, `views`, `skeleton`, `story`, `voice`, `scene`, `catalog`) and the 16 QA gates in `qa/`. Data folders stay where they were; data paths come from `cartoon/paths.py`.
- Commands: `python render.py ...` works as before; gates run as `python -m qa.<gate>`; other module commands as `python -m cartoon.<folder>.<module>` (see README "Code layout"). CI, tests, tools and docs updated.
- No behaviour change: every golden frame, pose hash and preflight result matches the previous commit.

## V0.5.2a — Hand props (standardized characters)
- Standardized characters hold props with `held_props` (`hand`: `lead`, `other`, `both`) in the side and front views, standing or seated. The hand finds the prop's grip point by itself; depth is per grip: fingers close over a glass, a bucket hangs behind the fist, a plate held by the far hand passes in front of the body.
- Grip data, not code (`prop_grip.py`, `assets/props/grips.json`, hash-pinned to the art): `tools/grip_prop.py estimate|approve|check` finds the grip point from the picture, poses every approved character with the prop and checks that it stays in sight, touches the hand and leaves the body whole.
- New actions `drink` (the glass rim goes to the lips, the glass tips) and `phone` (the speaker at the ear), side view; `cook` stirs with `prop_ladle`, `eat` from `prop_food_thali` in the other hand, `serve` it with both hands. Rig generator `auto_rig/3` adds the `hold` capability; both test characters re-rigged and re-approved, every V0.5.1 pose unchanged.
- New code-drawn props (`tools/make_props.py`): `prop_mobile_phone` (now approved), `prop_steel_glass`, `prop_kadhai`, `prop_ladle`. Approved grips: glass, phone, ladle, thali, bucket, lantern, books bag.
- Preflight explains a prop without a grip, `drink`/`phone` without the right prop, a movement that needs a free hand, two props in one hand and a prop while sleeping.
- Showcase `scripts/prop-interaction-showcase.json`; tests in `tests/test_skeleton_rig.py`; `skeleton_rig_qa.py` checks props on the real and synthetic characters.
- Not included: picking up, putting down and handing over props (V0.5.2b), props in the back view, `prop_tracks` for standardized characters.

## V0.5.1 — Reusable Action Library (standardized characters)
- One shared library for every standardized character, with no character code: `run` (characters with legs), `namaste`, `point`, `give`, `serve`, `cook`, `eat`, `pick`, plus postures `sit` and `sleep` with eased transitions (sit down, lie down, get up). Rig generator `auto_rig/2` records which views each movement and posture supports (`action_views`, `postures`).
- Hands reach targets by IK (palms meet for namaste, the hand goes to the mouth while the mouth chews), the wrist can turn, the spine bends when leaning, and a raised front arm keeps its shoulder covered. Posed hand positions are recorded for V0.5.2 props.
- Sitting on `prop_chair` and `prop_charpai` and sleeping on the charpai (`seating.py`): the hip rests on the seat, feet stand or hang, a sari bends into a lap and drapes to the floor. Preflight explains wrong facing, wrong view, missing seat, a bed too short, and a character away from the seat (with the right `x`, `y`).
- `tools/rig_character.py`: review sheet shows the new movements and postures; a rig made again with a newer generator replaces its own registry entry. `char_std_kid_boy` and `char_std_grandmother` re-rigged and re-approved; their V0.5.0 movements are unchanged.
- Showcase `scripts/action-library-showcase.json`; new tests in `tests/test_skeleton_rig.py`; `skeleton_rig_qa.py` covers the library.
- Not included: sitting in the front view, floor sitting, `eat` in the front view, objects in the hands (V0.5.2).

## V0.5.0 — Universal Auto Rig Generator (standardized layered characters)
- New format `standard_character/1` (`standard_character.py`, `docs/STANDARD_CHARACTER_FORMAT.md`): one transparent PNG per body part on a shared canvas, side + front views (back optional), body types `legs` and `long_garment`, mouth/eye sprites and accessories.
- `auto_rig.py` infers every joint from part overlaps and limb caps, plus ground line, body height, proportions, stride, layer order and capabilities, with no character names in code. Broken drawings get specific messages.
- One shared movement library (`skeleton_motion.py`) and renderer (`skeleton_rig.py`, registry renderer `skeleton_rig`): idle, walk (side IK, front/back projected), talk, gesture, nod, lip-sync visemes, blinking, scared face, speech head motion, automatic view from `walk_path`. Parts and rigs are hash-pinned.
- `tools/rig_character.py rig|approve`: draft rig, pose QA on every view and movement, review pictures, approval into `assetRegistry.json` and the character's voice into `channel.config.json` (`characterVoices`).
- Two test characters cut from existing project art (`tools/convert_to_standard.py`): `char_std_kid_boy` (legs), `char_std_grandmother` (sari). Existing characters, renderers and stories unchanged.
- Showcase `scripts/standard-rig-showcase.json`, tests `tests/test_skeleton_rig.py`, CI gate `skeleton_rig_qa.py`.
- Not included: automatic rigging of a single flat image, sit/hold/give/namaste, back views of the two test characters.

## V0.4.23 — Automated character packs
- Offline `onboard`: three-view extraction or separate PNGs, silhouette-based template ranking, bounded eye/lip landmark matching, QA reports and mirrored pose previews.
- Approved custom packs become reusable templates. JSON-only `adjust` repeats checks; approved IDs cannot be overwritten. Explicit visual approval remains mandatory.
- Optional pack voice style and generated story actor snippet. Existing renderer and original assets unchanged. No paid inference.

## V0.4.22 — Distinct character voices
- Ten voice styles derived from the two native Hindi speakers (`voice_styles.py`), assigned per character in `channel.config.json` and overridable per story or actor. Narration and recorded audio are unchanged. Existing stories now sound different when rendered again.
## V0.4.21 — Long stories
- Full-length story `kuen-wali-dulhan.json` (39 scenes).
- Fix memory exhaustion during long narration: batched synthesis processes with a resumable cache (`voice_batch.py`).
- Draw frames on all CPU cores with identical output (`--workers`); GitHub job limit raised to 150 minutes.
## V0.4.20 — Horror cast, night locations, sound and data-only characters
- Eight horror characters built as looks on existing measured rigs (`horror_cast.py`): chudail, bridal chudail, female and male ghost, shadow entity, mysterious old woman, dark tantrik, ojha baba. They reuse project artwork; no new painting. Spirits drift, waver, appear and vanish.
- Six night/horror backgrounds converted from project paintings by `tools/make_night_backgrounds.py`. `lighting: night` also dims ordinary people and props to match.
- Blinking and a `scared` expression for all front/side turnaround faces (`view_eyes.py`).
- Ten original procedural sounds and a scene `sfx` track, quieter under speech (`sfx.py`). `narration.wav` stays voice-only.
- `tools/add_character.py`: new looks from JSON, and new front/side/back characters from one sheet with estimated points, review pictures, checks and approval. No Python edits needed (`character_packs.py`).
- Fix horizontal cloth stripes behind the swinging arm in side views, and a vertical seam in scrolling fog.
- New story `purani-haveli-ka-raaz.json`. Previous V0.4.19: `b9161fc`.
## V0.4.19 — Multi-view talking and Hindi lip sync
- All six village characters can speak in front and side views, standing or walking on a free `walk_path`; rear views speak with head motion only. No props, beats, gestures or expressions in these views yet.
- New `lipsync.py`: Devanagari text to mouth shapes (closed प/ब/म, open आ, spread ई, rounded ऊ/ओ, others), schwa deletion, placed over measured voiced audio with punctuation matched to real pauses. Text-guided, not a forced phoneme aligner.
- New `view_faces.py`: per-face measured mouths, same-sprite skin repair, jaw drop, teeth/tongue, moustache kept in front, profile lip silhouette rebuilt. Outside speech the painted face is pixel-identical.
- Speech activity now carries the line text (`pacing.py`, `reuse_preview.py`). Three-quarter rigs, art, voices and pacing are unchanged.
- Fix the V0.4.18 turnaround gate: extraction is compared by decoded pixels, since PNG bytes differ between zlib builds.
- Six-scene Hindi showcase, regression tests and CI quality gate. Previous V0.4.18: `d3db2a3c7e0ccf79ffa2f7f560a1ad1acac3d052`.
## V0.4.18 — All six village character turnarounds
- Add original front, side and rear art for the girl, father, grandmother, vegetable seller and teacher; retain each source sheet and pin sprite hashes. Existing 128 asset IDs unchanged.
- Add source-specific profile shoulder and footwear motion, articulated visible legs for the girl/father/seller, concealed sari-leg motion, projected front/rear mesh, and character-specific path clock. Previous boy and three-quarter actions retained.
- Add 15-scene silent automatic-direction preview, extraction reproduction, pose/depth tests and CI QA. Neutral idle/free walk only; multi-view speech, props and additional cast remain unfinished.
## V0.4.17 — First real character turnaround
- Add separate front, true right profile and back painted sources for char_kid_boy; preserve previous art, default actions and rigs. Registered profile art hashes and reusable sheet extraction.
- Profile has independent two-bone legs, shoes and shoulder arms, same-art hidden limb reconstruction and preserved far/near occlusion. Front/back use projected stance/swing mesh. Automatic path-heading view selection with discrete direction cuts, explicit preflight capability, neutral idle/free walk only.
- Four-scene bidirectional/depth/turning preview, actual-pixel stance and pose QA, regression tests and CI quality gate. Other five village turnarounds and new-view dialogue/props remain unfinished.
## V0.4.16 — Natural village walking
- Measured source-specific gait for the six village portraits: distance-linked stance, lifted swing, independent knee-region arc (where visible), pelvis weight transfer, and source-matched foot positions. Keep existing shoulder layering, original art, and legacy nonwalk/held motion.
- Add natural_gait path quality gate, painted footwear tracking, mirrored-pose and distance-clock regressions, paired silent showcase, CI quality gate. The rig is still a single-view mesh, not a full side-view IK skeleton. Prior V0.4.15 remains separate.
## V0.4.15 — Village full-shoulder free walking
- Six source-specific sleeve/shoulder layers, true shoulder FK with opposing limb phase, preserved far/near depth. Original held-prop and other acting poses remain cuff-driven; lower-body mesh unchanged.
- Added independent painted-joint/occlusion/mirror QA, quality gate and repeatable paired village walking preview. No new raster art, voice changes or paid API. Prior local V0.4.14 retained separately.
## V0.4.14 — Village character depth registration
- Register camera-far and near sides individually for all six legacy separated-forearm village portraits. Composite far forearm behind the full torso/garment/legs and near forearm in front; preserve camera depth when mirrored. Walking, acting and grip sockets use the same layered pose.
- Add village actual-pixel and mirrored regression gates and opt-in depth_layered walk quality preflight. Cuff/forearm motion and prop geometry remain unchanged; continuous-mesh and static sprites still need their own measured depth rigs. Previous V0.4.13: `cb011529117d6d29e41a65b6500b415f2aee06bf`. Add a reproducible, silent two-direction walking showcase for all nine depth-verified characters.
## V0.4.13 — Anatomical arm depth and occlusion
- Compose the camera-far arm behind the complete character body, including torso, waist, pelvis and both legs; the near arm stays in front. The original source-space depth is preserved when facing is mirrored. Applies to the measured teen boy, modern father and farmer; no change to legacy rigs or voice.
- Add actual rendered RGB depth regressions, including lower-body overlap, visible far-arm pixels, near-arm precedence and mirrored sprites. Previous V0.4.12: `ed3382c426a659d6d56a3c7431c14cd84ca89203`.
## V0.4.12 — True shoulder-driven arm swing
- Corrected modern teen and father cuff pivots: original shoulder/sleeve, elbow and wrist all move with opposing leg phase. Restore covered torso/thigh margins; use same-character tapered far sleeve for hidden art; preserve neutral source.
- Farmer walk uses shoulder-first FK while retaining non-walk actions and attachment tests. Added explicit full_shoulder preflight quality selection and quantitative elbow-travel plus rendered joint-alpha checks. Other actors retain their prior rigs, not automatically upgraded.
- Close framed visual sample and original Hindi story; no asset count or voice/timing changes. Previous V0.4.11: `72b8d469e32d718ac009ac78043e5f92a815a437`.
## V0.4.11 — Articulated walking and perspective paths
- Teen boy and modern father: source-pinned walking rig with independent two-bone knees/ankles and arm swing, reconstructed only the narrow occluded trouser margin, flat stance shoes, checked attachment coverage. Idle/walk only.
- Curved x/y/height walk paths with distance/scale-driven cadence and stopping; available to verified human walking rigs. Correct legacy village counter-swing and calibrate farmer cadence. Depth motion is a projected 2D approximation, not automatic multi-view art or exact pixel foot lock.
- Five-scene visual showcase, narrated Hindi walking story, regression and rendered pose/trajectory QA gates. Catalog stays 128/402. Voice/pacing unchanged. Previous V0.4.10: `57499d875f0bc635dddb8db9318559469ac94fe9`.
## V0.4.10 — Urban family and vehicle travel
- 20 new original, reviewed hash-pinned assets: eight urban environments, six idle-only modern family characters and six side-view vehicles. Catalog coverage 128/402.
- Normalized scene-fraction travel with eased position, travel-direction facing, constant ground baseline and protected, distance-driven wheel-hub disks for sedan/SUV/bus/truck and rear auto-rickshaw hub. Motorcycle translation only; no independent driver/rider animation, collision or turning.
- Ten-scene visual showcase, narrated Hindi city story, vehicle source-pixel and travel QA gate, and strict non-overwriting importer. Indic-TTS and prior pacing unchanged. Previous stable V0.4.9: `76ac7c7fdf2060bd87a8d81bdf13e859bb9708f3`.
## V0.4.9 — Living rural environments and localized effects
- Four new reviewed, hash-pinned original environment plates: panchayat, harvest yard, village primary school exterior, rural kitchen. No previous raster or voice settings changed.
- Implement 13 previously planned deterministic visual effects with optional localized regions, behind/front layer order and smoothly timed activation. All 18 atmosphere IDs ready; camera shake/glitch use edge-safe full-frame transforms. No physical fluid simulation.
- Opt-in natural dialogue emphasis and listener nods use existing continuous profiles, preserve authors' explicit motion and actual audio timing. Add seven-scene visual showcase, original Hindi dialogue sample and independent visual/timing QA gate.
- Catalog coverage: 108/402; previous stable V0.4.8: `acfc8eac422dcc12ec9f810d7167dd876570fbae`.
## V0.4.8 — Royal acting and ritual flame animation
- Six independently measured, hash-pinned royalty and sage profiles support bounded idle, walk, nod, gesture and audio-amplitude mouth motion using the continuous silhouette mesh; no untested grip, seated or run capabilities. Queen, prince and princess support happy/concerned expressions. Long robes use modest hem sway, not separated foot IK.
- Clay diya and puja thali upper flames sway within the registered art. The wick, base and lower plate remain unchanged; the three devotional icons remain fixed.
- Five-scene visual showcase and original fictional Hindi dialogue story; automatic Indic-TTS and previous voice pacing unchanged. New royal rig + protected lamp QA gate. All 91 approved IDs retained; no new art. Previous V0.4.7: `88fc979cd5de3e8ebff0b631ba620e4e55271b42`.
## V0.4.7 — Mythology, royalty and devotional asset expansion
- Install 32 distinct reviewed original 2D files: 8 environments, 18 characters/devotional figures, 6 ritual props. Add six missing domain-specific catalog IDs; coverage is 91/402, versus 59/396.
- Source-sheet and reviewed raster hashes, strict non-overwriting sheet importer, fixed Jagannath/Balabhadra/Subhadra icons and original orientation protection for all 12 devotional figures. New characters are idle-only; no false grip/acting claims.
- Ten-scene visual showcase and original fictional Hindi devotional story, with unchanged Indic-TTS defaults and old rigs. Prior release: `476638019c21c5df3e1f1e436b91f953c611246b`.
## V0.4.6 — School/temple character acting and wildlife motion
- Six original V0.4.5 characters receive individually measured continuous two-arm/leg/head mesh profiles, bounded walking, nod/gesture/talk, amplitude-linked mouth motion and selected expressions. No garment cutout holes or unmeasured grip/pose claims.
- Five wildlife sprites receive bounded measured gait; the seated rabbit receives a stationary hop and ear twitch. Original artwork and audio settings are unchanged.
- New source-pixel pose QA gate, capability/preflight and speech routing regressions, five-scene showcase and a native Hindi dialogue sample. Catalog remains 59/396; previous version: `ea8d34592c5e74acc8df2dd147b03d4ad59eb32b`.
## V0.4.5 — School, forest and temple expansion
- 22 original approved raster files (4 backgrounds, 6 humans, 6 wildlife sprites, 6 props); actual catalog coverage rises from 37 to 59/396. New actors have breathing only; no unmeasured articulation or dialogue.
- Reviewed-art hash pinning and staging importer that refuses replacing installed or approved assets. Existing rigs and source art are unchanged.
- Five-scene visual showcase and new Hindi story, with unchanged Indic-TTS settings; previous version preserved at `6a572ec48c585f1bf2bb971ea4b4ec08e7a3b6ad`.
## V0.4.4 — Postures and single-owner prop lifecycle
- All six village rigs support bounded bend/pick/give poses, with arms inheriting transformed cuff roots while retaining source bone lengths. Father and boy also support a bounded seated pose on authored furniture; other seated poses remain blocked. Grandmother and teacher have measured short sari-hem walk cycles.
- Dynamic well-bucket track can remain grounded, attach to a named hand, transfer between two actors in give poses, then return to ground. One owner at a time, no duplicate bucket, schema checks and actual painted palm/ground contact gates before TTS and after pacing.
- Boy, girl and teacher support happy/concerned expression overlays beside neutral, while moustache/glasses profiles remain unchanged.
- New visual and Hindi dialogue samples, contact QA across four 16:9 resolutions and five scene durations; exact old-audio comparison example. Native Indic-TTS and pacing settings unchanged.
- Existing artwork retained; 37/396 catalog IDs ready. Previous V0.4.3: `ae37cffe1c555062a993012934313fd241e4a65d`.
## V0.4.3 — Two-arm acting, held props and domestic animal gait
- Six existing village people now have independent measured source-left and source-right cuff/elbow/wrist profiles; garment reconstruction is limited to small newly uncovered strips. Both roots and both bone lengths must pass QA.
- A registered well bucket can be attached to either or both hands with a measured palm/handle socket, mirrored with the character and kept upright while walking. Unsupported props, duplicate hands and invalid sizes are blocked. No ground pickup/release yet.
- Dog, cat, goat, sheep, buffalo and donkey now support bounded idle/walk gait with diagonal stance/swing, artwork hashes and mesh/alpha checks. No new artwork or paid API.
- New silent interaction showcase, Hindi water dialogue story, and exact-audio-reuse example; auto Indic-TTS and voice timing remain unchanged. CI runs independent human and domestic animal gates.
- Previous V0.4.2 preserved: `8f253473a75218c0f28215b69fdef3e4d6d1a08b`.
## V0.4.2 — Village character acting profiles
- Six measured original-art single-view cuff/mesh rigs: all six idle/talk/gesture/nod; boy, girl, village father and vegetable vendor also have bounded alternating walk cycles.
- Per-art SHA-256 and dimensions pinning, actual alpha cuff attachment, connected-silhouette checks, foldover prevention, deterministic source foot registration, mirrored anchor, speech-linked mouth and automatic gender routing.
- Run separate village rig QA in CI alongside unchanged farmer gate. New motion showcase, Hindi dialogue sample, and same-voice narrated example. The 22 V0.4.1 assets, existing voice defaults and older stories remain unchanged.
- Previous milestone: `3a27e631fba01716ef2e0ff4cf27171f99acd02a`.
## V0.4.1 — Village/family asset pack, phase 1
- 22 usable original raster assets: 4 backgrounds, 6 people, 6 domestic animals, 6 props. 37/396 IDs ready; 359 planned.
- Safe anchored whole-sprite breathing for new idle characters/animals; explicit preflight blocks unsupported articulated action/dialogue. No changes to the existing shoulder rig or voice.
- Technical sheet extraction with clipping/alpha checks and explicit review, all-assets sample script, and same-narration village example.
- Preserve prior V0.4.0 commit `7e863d371263404ed5ca2110bed253b523e64f21`.
## V0.4.0 — Asset management foundation
- Full 360-ID supplied master registry plus 36 project extensions (396 total): 10 original visual IDs and 5 procedural effects ready; 381 planned entries explicitly tracked.
- Dynamic canonical/legacy resolver, approved raster loading, path/decoding/alpha checks, static cutouts/prop/overlay rendering and manual review approval command.
- Story preflight before TTS, missing asset production prompts (including valid unknown IDs needing registration), capabilities checks and GitHub diagnostic artifact on blocked render.
- Time-of-day, weather, theme and five deterministic 2D effects; previous artwork, narration, scripts and rig gate preserved.
- 48 local tests passed; actual new full-HD 27.9-second environment demo reuses the approved audio. Previous stable V0.3.1: 7677025977420657826af265ce1010073d8e4c5c.
## V0.3.1 — Farmer shoulder/elbow attachment patch
- Both shoulder roots now inherit the exact torso transform. Replace incomplete sleeve joints with clean color-matched rounded sleeves; retain original forearm/hand art and shared elbow pivots.
- Runtime checks reject insufficient painted joint overlap rather than exporting a broken pose.
- Mandatory CI quality gate sweeps 252 pose combinations and 504 arm chains, including source-resolution joint contact and disconnected pixel detection.
- 31 local unit tests passed; quality sweep measured zero shoulder-coordinate/bone-length error, minimum shoulder disk overlap 100%, elbow disk overlap 89%, and arm alpha connectivity 100% across sampled poses.
- Original backgrounds, other character art and Indic-TTS voice configuration unchanged. Previous V0.3.0 preserved: 5c396c9988f5512a52160a389e37ed5010f0f9f9.
## V0.3.0 — Articulated 2D character acting
- Layered original-art farmer arms/legs/head, two-bone IK, forward triangular skinning, distance-based walk phase, and calf/cow locomotion chains.
- Independent head, blinking, mouth cues and women's forearm gesture; previous idle animal/bird mesh preserved.
- Speech-relative acting beats choreograph reaching the calf, reuniting it with its mother and conversational reactions.
- Exact approved-audio reuse CLI; all Indic-TTS and pacing defaults unchanged.
- 26 local tests passed; V0.2.0 commit preserved: 1b19e6d38c0e4aee3b975644c0c36e56a85571d2.
## V0.2.0 — Pacing and animation improvements
- Trim prolonged internal and leading/trailing silence while preserving short natural pauses; actual audio determines scene duration and actions.
- Default 0.24s inter-line gap, 0.23s cap on detected prolonged pauses, optional fixed timing.
- Continuous mesh walk/arm/head motion, corrected gesture anchor, wing articulation, audio-envelope mouth cues and eased camera.
- 18 local tests including timing, speech cue, and animation-phase tests; 16s silent smoke preview passed.
- V0.1.2 prior snapshot: 0965ac3ccb9913aab4c5875da33e8906f7846d15.
## V0.1.2 — Sanatan automatic voice settings
- Port latest fix branch Indic-TTS defaults, central narrator/character gender configuration, story/scene/line overrides and automatic character speakers.
- Native speaker lookup, Hindi punctuation handling, release checksum validation; resolved voice-plan.json in artifact.
- Old V0.1.1 snapshot: d79cad561332f748772a8584a606cf3be8396665.
## V0.1.1 — Indic-TTS voice
- Default Hindi voice backend: official AI4Bharat Indic-TTS v1 Hindi FastPitch/HiFi-GAN.
- CPU checkpoint preparation, cached GitHub Actions setup, male/female speech, recorded audio override, deliberate eSpeak fallback and silent mode.
- Separate narration WAV, bounded speed correction and seven local unit tests.
- Actual checkpoint inference and voice quality require GitHub Actions verification.
## V0.1.0
- Original 2D art, JSON scene renderer, preliminary eSpeak voice, 60-second MP4.
- Immutable prior code snapshot: fd3740bf47c43b5d0730a429be3d39ea1f8928cb.
