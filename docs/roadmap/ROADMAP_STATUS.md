# Roadmap की प्रगति: V0.4.23 से V0.6.16

अंतिम update: 2026-12-31

पूरा roadmap, मंज़ूर बदलाव, नियम और हर version का तरीका [CARTOON_ROADMAP_PROMPT.md](CARTOON_ROADMAP_PROMPT.md) में है। उसका "अभी का काम" वाला हिस्सा V0.5.0 की शुरुआत के समय का है। अब आगे क्या करना है, यह इसी file से तय होगा।

## V0.6.16 — Front-facing group dialogue and cast diversity (2026-12-31)

- User approved: front-facing full-body conversations, identifiable speaker, distinct cast and 12–15 new looks. Local branch `feature/v0.6.16-dialogue-cast-diversity` based on V0.6.15's verified tree (`6396f06`); main unchanged.
- `cartoon/story/dialogue_staging.py`: opt-in JSON, default for new TXT. Eligible 2–6 stationary talkers/listeners share a wide shot; standardized rigs front, supported continuous legacy rigs three-quarter, slight arc/spacing. Existing conversation direction follows measured speaker; inactive talk gestures gated. Leave walks, seating, props/hand-offs, entrances and unsupported scenes as authored. Previous explicit JSON without setting unaffected.
- 15 curated wardrobe JSON requests + registered previews and voice data. Ready library 67 → 82, standardized 20 → 35, static remains 16. Reusable cosmetics/wardrobe only, not 15 newly painted base faces/bodies. New approved looks discovered by auto-cast after curated alternatives; exhaustion warning retained. Next larger asset-library upgrade: more truly independent facial shapes/body proportions via layered original art, existing auto-rig onboarding and QA; do not claim arbitrary flat-image rigging yet.
- Ramu story: stable new Mohan, Gopal and sarpanch identities, 25 scenes automatically restaged. Same 51 scenes, 96 lines and same Indic-TTS voice plan (all line character, gender, style, variant, speaker and text fields identical). Pacing unchanged. Full preflight pass. Scene 49 rendered locally with the exact Hindi audio from V0.6.15 CI, 1280×720 at 24 fps, ~12.13s; actual prior CI vs updated split-screen 1920×540. Four new frame samples, before/after, all 25 restaged scene frames and all 15 wardrobe thumbnails reviewed. Art still shares base proportions, to be expanded in a later version.
- Local 103 targeted tests pass (5 staging, 24 planner, 10 conversation, 10 wardrobe, 2 Ramu, 9 coverage, 17 asset registry, 12 cast, 14 camera). 50 previous authored JSON preflight reports match exactly. All 67 previous approved character registry entries unchanged and ready; 116 idle/talk sample frames were compared with prior choreography and matched pixel-for-pixel; 15 new ready entries. Sample outputs under `output/v0616`; completed sample only, not full regenerated video. Full GitHub suite, all-motion QA gates and 51-scene Hindi render pending explicit push authorization.

## V0.6.15 — Data-driven background landmark review (2026-12-31)

- User के "Kro work" से अगला version मंज़ूर। V0.6.14 के `bc730dd` से local branch `feature/v0.6.15-background-landmarks`। Main untouched; commit/push अभी नहीं।
- पहले वास्तविक GitHub AI draft ([run 52901428913](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52901428913/artifacts/18302474986)) की exact SHA-verified plate पर दो नए original transparent PNG landmark layers: red mailbox और bilingual डाकघर / POST OFFICE sign। नया ID `bg_village_post_office_composed`, original request/plate और approved art untouched। कोई नई inference नहीं। Placement और walk geometry JSON में author की हुई हैं, AI auto-placement नहीं।
- Layout schema checks source run/name/fingerprint, raw/report/crop hash, sprite hash/size/alpha/aspect, non-overlapping bounded boxes, walking ground-line clearance, visible pixel changes, unchanged pixels outside boxes। Existing renderer से disposable sandbox preview। `AI Background Landmark Review` workflow exact prior artifact download (read-only Actions access), layout validation, compose + strict preview, PNG/MP4/QA/planned manifest upload; no model install or download. Original inference workflow अब request JSON/model changes पर चलता है, shared preview edits पर नहीं। Source artifact 14 दिन बाद expire हो सकता है; fails closed, automatic fallback inference नहीं।
- 10 new + 10 original draft tests pass; V0.6.14 regression audit exact match: 80 character/animal frames, 108 rig poses, 289 scene frames, 49 JSON preflights, 14 TXT plans/warnings, 0 errors। Production assets/registry/rig/voice/render code unchanged।
- Real AI base की composed plate + existing farmer का 6s 768×432 12fps 72-frame silent walking preview `output/background-layouts/bg_village_post_office_composed/preview.mp4`; तीन frames और plate देखे। Sign/postbox clear, character crosses ground; painted base और flat landmark/rig style थोड़ी अलग है। Human visual/geometry approval, license review, durable import और actual GitHub V0.6.15 workflow verification बाकी। V0.6.14 regular CI [52901428787](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52901428787) success verified।
- User ने Hybrid (AI art + JSON control) मंज़ूर किया और final testing, नई story व GitHub push explicitly कहा। उसी version branch पर pilot acceptance: अलग durable `bg_village_post_office_pilot` approved registry plate (same verified PNG; original draft ID untouched), JSON wardrobe looks `char_postman_hari`/ `char_nirmala` existing tested bases से, letter envelope grip 40 poses और visual review। `scripts/ek-chitthi-ka-safar.json` और text source: 48s, six scenes, 4 assets, zero preflight errors; walking, dialogue, envelope handoff, front view. JSON story is the directed acceptance input; TXT is the story source, not a promise of identical planning. Local preview silent, actual Hindi audio on GitHub.
- New `asset_requests/structured/post-office-pilot.json`: structured subject/style/composition/detail/palette/lighting/constraints -> deterministic prompt, fixed seed, CPU benchmark. New character art and mail sorting room generation run on independent GitHub workflow, remain drafts. Wardrobe characters are not rigged from those draft AI images. Model provenance documented in structured README (OpenVINO/LCM MIT metadata, upstream DreamShaper CreativeML Open RAIL-M). No paid API or model weights in repo.
- Final pilot local render `output/v0615/ek-chitthi-ka-safar-final.mp4` 48s/576 frames, inspected story frames and retained envelope in closing scene; neutral expressions (standard rig supports neutral/scared), no native Hindi audio locally. 10+10 layout/draft, 4 compiler, 6 benchmark, 10 character-look and 1 pilot test pass. Pilot regression exact baseline subset: old 49 preflights, 14 TXT plans, 289 frames, 80 asset frames, 108 pose hashes unchanged; total 50 preflights/15 TXT/295 frames/82 assets/120 poses/0 errors. New story assets and grip only; existing voice engine untouched.
- GitHub commit `3488ab9` pushed on feature branch. [Landmark workflow 52928928079](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52928928079) PASS: exact source cross-run download, 6s/72 frames, candidate SHA `2807252c629f4514efd04e07e1dc4157a5b33de12496a8615d6ed31a92bda62b` byte-identical to durable approved pilot background; frame visually checked. [Structured AI workflow 52928928151](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52928928151) PASS execution: CPU 37.017s total, 5.791s character, 7.825s background inference, peak 9044.9 MiB RSS. Both new art drafts reviewed and rejected for production: postman is painterly/realistic with nonwhite backdrop, sorting room lacks clear postal identifiers and flat cartoon style. Keep the verified JSON wardrobe and composed plate for pilot. No general auto-rig claim.
- [First complete CI 52928927957](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52928927957): 457/458 unit tests pass; one failure because approved post-office background not named in Hindi rules. Added explicit post-office Hindi place, outdoor and postman role data plus TXT regression; directed story narration adjusted consistently to exercise correct pilot selection on the retry. Retry [52929789275](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52929789275), commit `f797d23`: 459/459 unit tests and all quality gates PASS; actual Indic-TTS render failed because the generated first narration clip exceeded the fixed 3.7-second slot (raw ~4.54s). Pilot JSON now uses existing `timing:auto` with every authored scene as `minimum_duration` (48s minimum total), so measured speech is neither truncated nor artificially sped up and choreography does not shrink. New synthetic overrun regression exercises all six scenes, no overlap/clipping, unchanged walk/beat data and post-pacing prop contact even for a stretched scene; 2 pilot and 5 pacing tests plus preflight PASS locally. Hindi CI retry [52937395862](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52937395862), commit `45824b3`: 460 tests and all 34 workflow steps PASS. Actual Indic-TTS render downloaded and SHA-verified against the artifact digest: 48.367s, 1920×1080, 30fps, 1451 frames, nine speech lines, all fit without overlap; first scene auto-extended to 4.367s. Rendered prop-contact gap 0.101px (limit 4.86px), PASS. Ten scene frames inspected, audio stream present and measured; perceptual Hindi voice/lip-sync review remains for user. [Final video artifact](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52937395862/artifacts/18319448156). User explicitly authorized this branch commit/push. Main untouched.

- User QA feedback: long silent pauses between paragraphs/scenes. Measured successful CI voice-plan cross-scene gaps 0.39/2.98/4.66/5.07/5.05s; cause was copying every authored duration to minimum_duration. Same V0.6.15 branch: remove floors from speech-only scenes, keep 6.4s walking and 3.3s handoff floors, story-local lead/tail 0.22/0.28s, dialogue gap 0.24s unchanged. Reused all nine actual Indic-TTS speech segments from the verified CI narration (no new synthesis, speed/pitch change, or truncation) through existing measured pacing/renderer. Preview 32.067s, 1280×720, 30fps; ordinary cut gaps 0.516–0.528s, visible handoff exception 1.374s. Handoff after narration, contact QA 0.101px vs 4.86px; nine frames reviewed; 3 pilot and 5 pacing tests PASS. Future JSON authoring guide/prompt now reserve minimum_duration only for visible action. Older speech engine and animation logic unchanged. New GitHub render and commit/push pending user approval; original CI video preserved.

- Pause follow-up regression: 82 character/animal asset frames and 120 rig poses byte-identical, all 50 preflights unchanged, 295 sampled frames/15 TXT plans with differences restricted to the new pilot only (prior pilot baseline predates its CI revision), 0 errors. User submitted a raw Ramu folktale and explicitly approved push on same feature branch for AI backgrounds and pause correction. Four independent missing asset requests (flooded harvest, secret forest market, grain shop, moneylender courtyard); use existing tested character rigs. Review real AI plates before durable import; final story JSON after review.

- Ramu folktale user script: [AI Background Drafts run 52946979999](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52946979999), commit `d453ae0`, all seven jobs PASS, four new original CPU-generated plates imported after hash verification and visual review. Flooded field (art: muddy crop rows with partly sunny sky; dynamic rain/overcast), forest market (tighter stage crop), grocery storefront and lender courtyard. Drafts painterly rather than flat vectors; used measured scene placements. 31 ready assets, 51 directed scenes/96 dialogue lines, stable approved cast, original static wood bundle and independently reviewed grain-sack and land-document grips (40 poses each). Minor continuity repair: two rupees earned later from wood sale, multiple small grain bags, market name clarified; core plot preserved. New JSON pacing .22 lead/.28 tail/.24 dialogue gap, action-only minima, no voice-engine change. TXT retained as editable source. 51 authored scene frames reviewed; 30s silent 768×432 12fps preview rendered and eight video frames inspected. All 50 previous JSON preflights, 295 scene frames, 15 TXT plans, 82 character/animal frames and 120 rig poses match the pause-review baseline; new location data leaves old TXT hash unchanged, zero audit errors. Targeted 2 story + 9 coverage + 3 pilot + 5 pacing tests pass. Actual full Hindi 1080p render pending GitHub; main untouched.

- Ramu final GitHub [run 52949270688](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52949270688), commit `6396f06`: 463/463 tests PASS; all applicable workflow steps including rig/lip-sync gates, Indic-TTS and actual rendering PASS (optional Kokoro skipped). Artifact 18325757141 downloaded and ZIP SHA-256 verified. MP4 498.867s, 1920×1080 at 30fps, H.264/AAC, 14,966 frames and 70,245,421 bytes. 51 scenes/96 speech lines, no out-of-bounds speech; the 50 scene-cut gaps measured 0.500–0.531s, dialogue slots 0.24s. Narration silence detection at -40dB found no pauses ≥0.7s. Thirteen sampled final frames inspected. Pacing-correction run 52946979902 also PASS. Perceptual Hindi voice acceptance and full-frame-by-frame motion review remain; no engine edits or new push.

## V0.6.14 — GitHub-only background draft automation (2026-12-31)

- **Cross-run cache acceptance PASS** commit `17c87f4`, [run 52902553459](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52902553459)। दोनों request keys restored; OpenVINO install/model cache/inference skip, exact image/report hash checks और cache-only reuse pass। दोनों 6s previews, production unchanged gate और artifacts pass ([original](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52902553459/artifacts/18302814332), [alternate](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52902553459/artifacts/18304700227))। Optimized FFmpeg setup successful। AI prompt adherence अभी अपर्याप्त (दोनों नए images लेकिन डाकघर की विशिष्ट पहचान नहीं); semantic/geometry/production approval लंबित। [Regular render CI 52901428787](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52901428787) regression tests पास, अन्य gates अभी चल रही हैं।

- Alternate draft [run 52901958528](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52901958528), [artifact](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52901958528/artifacts/18304486074) सफल। Model warm resolution 0.440s, load 9.174s, image 22.079s, total 31.825s, peak RSS 8661.5 MiB। 6s/72 frame preview के तीन frames देखे: walk ठीक, अधिक रंगीन arched building लेकिन विशिष्ट red postbox फिर नहीं आया। दोनों draft ही; कोई permanent asset approval नहीं। Original cross-run cache job runner dependency install पर असामान्य देर; preinstalled FFmpeg/ffprobe reuse और pip timeout bounded करके दो cached requests दोबारा test करेंगे।

- **First GitHub draft run PASS:** commit `c5d6218`, [run 52901428913](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52901428913), [artifact](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52901428913/artifacts/18302474986)। नया 768×448 AI image 21.485s, download/resolution 14.737s, load 8.970s, total 45.356s, peak RSS 9044.9 MiB (~8.83 GiB)। 768×432 crop, cache save, immediate reuse verify, 6s / 72 frames preview और source unchanged gate सभी pass। Actual image तथा 3 rendered frames देखे। Ground पर farmer चलता है, लेकिन art muted/painted है और लाल postbox गायब है: generic house exterior जैसा, इसलिए post-office semantic/style approval नहीं। दूसरी request `bg_village_post_office_alt` स्पष्ट landmark और अलग seed के साथ draft है। उसके साथ original unchanged request की GitHub cross-run cache restore जाँचेंगे। Production assets untouched।

- User ने अगले version और बिल्कुल नए background के test की मंजूरी दी। V0.6.13 के verified `0576ea8` से नई branch `feature/v0.6.14-background-automation` बनी। Main unchanged।
- नया concept `bg_village_post_office` (ग्रामीण डाकघर, लाल डाक पेटी); पुरानी registry और scripts में यह ID/concept नहीं मिला। `asset_requests/backgrounds/bg_village_post_office.json` से data-driven prompt/seed; भविष्य में अन्य request JSON डालें, नया Python code आवश्यक नहीं।
- स्वतंत्र `AI Background Drafts` GitHub Actions workflow: approved background skip, collision fail, request+model+runtime fingerprint cache, cache hit पर model install/download/inference skip। Exact raw + report hashes verify, 768×448 से 768×432 crop, 6s farmer walking preview, PNG/MP4/preflight/review artifacts। Model पहले verified OpenVINO LCM INT8 CPU वाला ही। Immediate cache-only reuse verify; वास्तविक cross-run cache restore बाकी। GitHub caches branch-scoped/evictable, 14-day artifacts; permanent asset के लिए review और explicit approval/commit अलग चरण।
- Production में registry/asset/animation/voice कोई परिवर्तन नहीं। Isolated temporary project में preview-only manifest entry बनाकर existing renderer से preflight/preview। Ground y=.90 और path diagnostic हैं, image-specific geometry/human review pending। Unknown story ID normal render में कभी AI को call नहीं करता।
- 10 नए + 6 पुराने prototype offline tests पास। V0.6.13 audit से **exact match:** 80 ready character/animal frames, 108 rig poses, 289 scene frames, 49 JSON preflight, 14 TXT plans/warnings, 0 errors। Workflow YAML parsed।
- Diagnostic fixture (AI image नहीं) पर वास्तविक renderer का 6s 768×432 12fps walking preview `output/v0614/fixture-final/outputs/bg_village_post_office/preview.mp4`; 3 frames देखे, किसान left से right जमीन पर चला। Actual नया AI image, measured performance, GitHub preview और warm cache run अभी pending। User ने "Ha" से V0.6.14 की isolated branch commit/push और वास्तविक GitHub benchmark की अनुमति दी।

## V0.6.13 — CPU asset generation prototype (2026-12-31)

- [पहला GitHub benchmark run](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52899477894) में 27 HF files डाउनलोड हुईं, dependencies install और offline tests पास, पर OpenVINO 2025.4.1 के साथ GenAI 2025.4.0.0 की shared-library ABI mismatch से inference शुरू नहीं हुआ। 2025.4.0 runtime और 2025.4.0.0 tokenizer/GenAI exact pins तथा pre-download import smoke check लगाकर उसी branch पर retry।

- User की मंजूरी से V0.6.12 के verified remote commit `5c9223a` से branch `feature/v0.6.13-cpu-asset-prototype` बनाई। V0.6.12 [CI run 52758923106](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52758923106) सफल: regression, सभी 17 QA gates, Indic-TTS और render artifact upload।
- Separate OpenVINO GenAI CPU benchmark: `OpenVINO/LCM_Dreamshaper_v7-int8-ov` (~2.29 GB, pinned revision), 4 steps, 1 character + 2 backgrounds. `tools/asset_generation/cases.json` में prompts/seeds; dedicated Actions workflow, model cache, per-image inference time, pipeline load time और peak process RSS report।
- सभी outputs drafts हैं: registry या renderer में auto-import नहीं। Existing assets, movement, voice, render code और main unchanged। Model card MIT, upstream DreamShaper CreativeML OpenRAIL-M; production use से पहले terms review।
- छह offline prototype unit tests पास (mock images, वास्तविक model inference नहीं)। 30s silent regression preview `output/v0613/observer-regression.mp4` (640×360, 12 fps, 360 frames), 9 frames `output/v0613/observer-review.jpg` में देखे। Regression: 49 JSON preflight, 12 पुराने TXT plans/warnings, 289 scene frame hashes, सभी 80 ready character/animal frames और 108 rig pose hashes V0.6.11 baseline के बराबर; 2 नए TXT समेत 14 plans, 0 audit errors।
- **CPU benchmark PASS:** commit `be5f06a`, [run 52899751189](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52899751189), [3 PNG + benchmark.json artifact](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52899751189/artifacts/18303343073)। 4 logical CPUs; 15.544s model resolution/download, 9.230s pipeline load, farmer 512×512 17.266s, courtyard 768×448 20.947s, forest 768×448 20.673s; total 83.974s, peak process RSS 9027.1 MiB (~8.82 GiB)। Model cache save पास; warm-cache benchmark अभी नहीं किया। 8 GB PC के लिए भारी, standard Linux runner पर सफल।
- तीनों images खुद देखीं: forest और courtyard उपयोगी painted background drafts हैं, लेकिन existing bright cartoon style, ground geometry/widescreen crop और courtyard के कुएँ को review करना है। Farmer full-body है पर dark background, stylized anatomy, overlapping clothes/limbs और अलग front/side parts नहीं हैं; auto-rig के लिए अभी reject, production registry में कोई asset नहीं जोड़ा।
- User ने "Ha kro" से V0.6.13 की isolated branch commit/push और benchmark की अनुमति दी। Main तथा पुराने versions unchanged। Full render/regression CI [run 52899751131](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52899751131) अभी चल रही है।

## V0.6.12 — automatic scene interactions with a stationary observer (2026-12-30)

- V0.6.11 commit `e6a5fd2` की [CI run 52749692752](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52749692752) सफल: regression, सभी 17 quality gates, Hindi Indic-TTS model, 60s Full HD render और upload पास। उपयोगकर्ता ने video मंज़ूर किया और "Ok kro" से अगला version मंज़ूर किया। अलग local branch `feature/v0.6.12-multi-actor-interaction` बनी। Local QA के बाद उपयोगकर्ता ने "Kro" कहकर केवल V0.6.12 के commit/push को मंजूरी दी। Main और अन्य versions untouched; CI verification बाकी।
- तीन measured daytime layouts: forest tree passage तथा village/school-ground turn-return। स्पष्ट हिंदी narration में एक grounded mover और दूसरा अलग standard front-idle पात्र "जबकि माँ वहीं खड़ी रही" जैसे शब्दों से plan होता है। Observer की अलग measured position, wide shot और केवल mover पर tree mask। पुराने single-actor profiles/rig/voice unchanged। दूसरे backgrounds, कई movers, dialogue, अनजान observer, custom height और conflicting actions में review warning। Observer की gaze tracking नहीं है।
- `scripts/auto-scene-observer.txt`: 3 scenes, zero warnings, preflight pass। Local silent preview `output/v0612/observer.mp4`: 30s, 832×468, 24fps, 720 frames; 15 frames `output/v0612/review.jpg` में देखे। Forest mask से mover छिपा और निकला, observer दिखाई दिया; village में walk-return, school में run-return।
- 70 targeted tests (5 observer + 17 interaction + 24 story + 24 planner) पास; 49 JSON preflights, 13 पुरानी TXT plans/warnings, 289 scene frames, सभी 80 ready character/animal frames और 108 standardized pose hashes V0.6.11 baseline से समान। Audit errors 0। सभी 8 grounded walker assets पर observer layout preflight पास। पूरी CI suite और वास्तविक Hindi Indic-TTS preview बाकी।

## V0.6.11 — automatic scene interaction coverage (2026-12-30)

- उपयोगकर्ता के "Kro" से V0.6.11 का plan मंज़ूर। नई local branch `feature/v0.6.11-scene-interaction-coverage` V0.6.10 के verified commit `9a90430` से बनी। Main untouched. 2026-12-30 को उपयोगकर्ता ने इस version के लिए स्पष्ट रूप से "Push it" कहकर assistant को एक बार commit/push की अनुमति दी। नियमित Git workflow में आगे कोई commit/push बिना नई अनुमति नहीं।
- तीन से नौ measured background/action profiles: रात के जंगल व नदी किनारे पेड़ की आड़, दिन/रात के गाँव, बाज़ार और स्कूल के मैदान में रुककर चल/दौड़कर लौटना। पुरानी तीन profiles व shared rig/pose renderer unchanged। नदी किनारे right-to-left mask और रास्ता, बाकी measured ground paths data file में हैं। रात के जंगल में "रात में" अकेले गाँव की location नहीं बनाता; स्पष्ट दूसरी जगह फिर भी प्राथमिक है।
- `scripts/auto-scene-coverage.txt` के छह नए scenes में कोई plan warning नहीं। V0.6.10 TXT का plan और warnings पहले जैसे। नई script या compatible existing walker के लिए नया animation code नहीं। नई painting पर geometry/mask एक बार measure और review करना है; अलग दरवाज़े, arbitrary image, कई actors और word-level timing अभी supported नहीं।
- Targeted tests: 80 + 40 पास (17 automatic interaction tests पहले समूह में शामिल)। आठ grounded rigs पर 6 नए scene profiles preflight और return-state जाँच। V0.6.10 baseline से 49 JSON preflights, 11 पुरानी TXT plans/warnings (और V0.6.10 sample का अलग plan compare), 289 sampled scene frames, सभी 80 ready characters/animals और 108 standardized pose hashes बिल्कुल समान; audit errors 0।
- `output/v0611/coverage.mp4`: 60 सेकंड, 832×468, 24 fps, 1440 frames; छह दृश्यों के 42 extracted frames `output/v0611/video-scene-1.jpg` से `video-scene-6.jpg` तक देखे। पेड़ की सही आड़/फिर दिखाई देना, जमीन पर walk/run और stationary turn/return दिखे। स्थानीय वीडियो मूक है; असली हिंदी Indic-TTS और पूरा CI उपयोगकर्ता के push के बाद बाकी।

## V0.6.10 — हिंदी TXT से automatic scene interaction (2026-12-30)

- उपयोगकर्ता ने V0.6.10 के plan को मंज़ूरी दी। लोकल branch `feature/v0.6.10-auto-scene-interaction` का आधार `feature/v0.6.9-background-interaction` का commit `e4d5422` है। Main को नहीं छुआ; implementation और local QA चरण में कोई commit/push नहीं किया गया।
- तीन interactions अब clear single-actor Hindi narration से बनते हैं: जंगल की तस्वीर में पेड़ के पीछे से निकलना, पगडंडी पर रुककर मुड़ना और चलकर/दौड़कर लौटना, घर के बरामदे में कुंडी तक चलना, दरवाज़ा खोलना और अंदर जाना। दरवाज़े की आवाज़ भी plan होती है। `cartoon/story/scene_interaction_profiles.json` में painted-space geometry, `scene_interactions.py` में shared planning; हाथ की कुंडी तक की जगह rig से निकाली जाती है। आठों grounded पात्र/looks पर preflight जाँचा।
- एक ही scene में कई actions/पात्र, गलत या बिना verified profile वाला background, अधूरी/नकारात्मक/अस्पष्ट narration, incompatible rig या prop/posture conflicts पर review warning आती है; default acting सुरक्षित रहती है। केवल तीन measured backgrounds। दूसरे घर के दरवाज़े की geometry, अन्य कलाकारों की चाल, समूह का interaction, बंद करना और अंदर के कमरे का shot अपने आप नहीं बनते। Word-level timing नहीं है। कोई नई 3D या API dependency नहीं।
- `minimum_duration` से auto pacing छोटे voice clip के कारण path को अत्यधिक तेज़ नहीं करती; tree 8, turn 11, door 9 सेकंड। लंबे dialogue पर scene बढ़ सकता है; fixed pacing और पुरानी stories का behavior अपरिवर्तित।
- [नई TXT](../../scripts/auto-scene-interaction.txt) से 3 scenes अपने आप plan हुए, zero warnings और preflight पास। Visual-only स्थानीय render `output/v0610/auto-scene-interaction.mp4`: 28.083 सेकंड, 832×468, 24 fps, 674 frames। `output/v0610/scene1-review.jpg` से `scene3-review.jpg` तक 18 frames देखे: पेड़ की आड़ और फिर दिखना, stationary turn/दिशा/वापसी, latch reach/open/entry और चौखट के पीछे disappearance। Delivered preview में उसी engine SFX को 23.69s से mix किया; video stream का SHA-256 raw render के समान। स्थानीय Indic-TTS उपलब्ध नहीं; वास्तविक हिंदी आवाज़ का render और सुनकर approval बाकी।
- जाँच: 14 नए tests और 119 संबंधित regression tests पास (final code)। V0.6.9 reference से 49 पुरानी JSON preflights, 11 TXT plans + warnings, 289 sampled scene frames, सभी 80 ready पात्र/पशु frames और 108 standardized rig poses pixel/hash-identical। कोई audit error नहीं। पूरा CI और 1080p Indic-TTS final render उपयोगकर्ता के push के बाद बाकी।
- उपयोगकर्ता की एक बार मिली अनुमति से isolated branch का commit `9a90430` push हुआ। [GitHub Actions run 52718115682](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52718115682) 2026-12-30 को पूरा success: regression tests, rig gates, Hindi model preparation, render और artifact upload पास। Generated CI video की अंतिम visual/audio review अभी बाकी है। भविष्य में सामान्य commit/push नियम यथावत।

## V0.6.9 पेड़ और दरवाज़े के साथ एनीमेशन (2026-12-30)

- मूल प्रोजेक्ट की `feature/v0.6.9-background-interaction` ब्रांच V0.6.8 के `ccbfa0a` से बनी। [कहानी का JSON](../../scripts/interaction-entry.json) और [AI प्रॉम्प्ट](../STORY_PROMPT_HI.md) देखें।
- `occluders` की सीमा से केवल चुने हुए पात्र और उनकी परछाईं छिपती हैं। दूसरी तस्वीर के लिए सीमा अलग से तय करनी होती है। `doorway` अभी 16:9 के `bg_pakka_house_veranda` और बाईं तरफ जाते grounded पात्र के लिए है। कुंडी पर हाथ, पल्ले का खुलना और चौखट के पीछे से अंदर जाना एक ही शॉट में हैं। अंदर का कमरा अलग शॉट है। TXT से ये निर्देश अपने आप नहीं बनते।
- लोकल `output/v069/home.mp4` 22 सेकंड, 832×468, 24 fps और 528 फ़्रेम। मूक रेंडर में उसी JSON के अनुसार इंजन की दरवाज़े की आवाज़ 12.59 सेकंड पर जोड़ी। `output/v069/frames.jpg` में 16 फ्रेम देखे। 29 लक्षित टेस्ट पास। पिछले संस्करण से 80 उपलब्ध पात्र व पशु, 48 पुरानी JSON के preflight, 190 फ्रेम और 18 रिग के 108 पोज़ मेल खाते हैं। उस समय पूरी टेस्ट सूट और CI बाकी थीं; बाद में `e4d5422` के [CI run 52703309923](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52703309923) में regression tests, quality gates, Indic-TTS render और artifact upload पास हुए।

## V0.6.8 रुकना, मुड़ना और लौटना (2026-12-29)

- V0.6.7 के `1cb9f61` से बनी `feature/v0.6.8-turning` का कमिट `9a2bcae` GitHub पर है। [पहली CI जाँच](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52550751735) में 400 में से एक टेस्ट फेल हुआ। रिग में पात्रों के नाम की जगह अब पैरों की बनावट, साइड में चाल व दौड़ और सामने व साइड की स्थिर पोज़ जाँची जाती हैं। फेल हुआ टेस्ट और चाल व मोड़ के दस टेस्ट लोकल पास हुए। सुधार का कमिट `ccbfa0a` पुश हो गया और [नई CI जाँच](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52552060077) पास हुई।
- JSON में grounded साइड चाल के आठ रूपों को `walk_path.turn` से रोककर उसी रास्ते पर वापस चला या दौड़ा सकते हैं। पहले सिर, फिर शरीर दिशा बदलता है। सामने और साइड की पोज़ अलग हैं। अभी बीच की तिरछी ड्रॉइंग और TXT से अपने आप मोड़ चुनना बाकी है।
- मूल प्रोजेक्ट के `output/v068/turning.mp4` में 30 सेकंड के मूक सैंपल के 720 फ़्रेम हैं। किसान का लौटना, बच्चे की दौड़ और बच्चे के इशारे पर आदमी का मुड़ना दिखता है। 15 फ़्रेम और आठ रूपों के 24 पोज़ देखे। 48 लक्षित टेस्ट पास। 80 उपलब्ध पात्र व पशु, 47 पुरानी JSON के preflight, 186 पुराने फ़्रेम और 18 रिग के 108 पोज़ पिछले संदर्भ से मिले। पूरी टेस्ट सूट और CI नहीं चले।

## V0.6.7 समूह का कैमरा और चाल (2026-12-29)

- अलग लोकल worktree में `feature/v0.6.7-walk-preview` ब्रांच बनाई। उस समय V0.6.6 की ब्रांच का HEAD `93fb7fb` था। उसके बिना कमिट वाले बदलाव मूल फ़ोल्डर में सुरक्षित हैं। अंतिम संस्करण तैयार करते समय V0.6.6 के उपयोगकर्ता कमिट को आधार बनाना है।
- `scripts/walk-preview.json` में आदमी और बच्चे की साइड चाल के लिए वैकल्पिक `walk_quality` को `grounded` रखा है। चलने की दूरी से कदम, घुटने, बाज़ू, सिर और धड़ की गति तय होती है। कैमरा पैन इसी कहानी में तय है। सामने दिखाने के लिए कट है। लगातार घूमना और बाकी पात्रों पर नई चाल बाकी हैं।
- 30 सेकंड का मूक नमूना 768×432 पर 24 fps में बना। 720 फ्रेम में से 15 देखे। मूल प्रोजेक्ट में `output/v067/walk-preview.mp4` और छह सेकंड का `output/v067/compare.mp4` देखें। तुलना में पुरानी चाल बाईं ओर है।
- चार चाल टेस्ट और 42 रिग टेस्ट पास। 80 तैयार पात्र व पशु, 45 पुरानी कहानियों के preflight, 178 फ्रेम और 18 रिग के 108 पोज़ पुराने संदर्भ से मिले। पूर्ण टेस्ट और CI बाकी हैं। आगे उसी बनावट के छह और रूपों में चाल जाँची।

- V0.6.7 में आठ रूपों पर साइड चाल उपलब्ध है। पगडंडी पर बिना रुकावट चलने वाले ऐसे पात्रों को TXT प्लानर अपने आप यह चाल देता है। कपड़ों में पैर छुपे हों तो पुरानी चाल रहती है।
- दो या अधिक पात्रों के लिए TXT से पूरे सीन में वाइड शॉट मिलता है। साधारण बातचीत में किनारे वाले मानक पात्र अंदर देखते हैं। रसोई और चलने वाले समूह भी वाइड रहते हैं। 47 लक्षित टेस्ट पास। V0.6.6 से 46 JSON के preflight, 182 फ़्रेम, 80 उपलब्ध पात्र और पशु, 18 रिग के 108 पोज़ मेल खाते हैं।

- मूल प्रोजेक्ट में `output/v067/group/group.mp4` के 28.33 सेकंड, 680 फ़्रेम और ऑडियो जाँचे। पुराने कैश से छह हिंदी क्लिप लिए। नौ फ़्रेम में बाज़ार के दोनों और पंचायत के चारों लोग एक साथ दिखे। रसोई की जाँच स्थिर फ़्रेम पर हुई।

## नई chat में काम कैसे जारी रखें

नई chat इसी project folder में खोलें और यह संदेश भेजें:

```
docs/roadmap/CARTOON_ROADMAP_PROMPT.md और docs/roadmap/ROADMAP_STATUS.md पढ़ो।
Roadmap के नियम और हर version का तरीका वैसे ही मानो। ROADMAP_STATUS.md में
जो अगला कदम लिखा है, वहीं से काम आगे बढ़ाओ। मुझसे हिंदी में बात करो।
```

हर version पूरा होने पर इस file की तालिका और "अगला कदम" update करें।

## Versions की स्थिति

| Version | काम | स्थिति |
|---|---|---|
| V0.5.0 | Universal Auto Rig Generator | काम और testing पूरी। Branch `feature/v0.5.0-auto-rig` पर commits `fc32e9c` और `456718e` (line ending fix) हैं। दोनों GitHub पर push हो चुके हैं। GitHub Actions run `51288760112` पूरी तरह pass हुआ (2026-12-23)। अंतिम report दी जा चुकी है। आपका फ़ैसला: `main` में merge **नहीं** होगा। Branch जैसी है वैसी रहेगी। |
| V0.5.1 | Reusable Action Library | पूरा। Branch `feature/v0.5.1-action-library` पर आपका commit `e8aaf95`, push हो चुका, GitHub Actions run `51577992622` pass (2026-12-24)। विवरण नीचे "V0.5.1: प्रगति" में है। |
| V0.5.2 | Prop Interaction | दो हिस्सों में। **V0.5.2a** (पकड़ना, depth, सामान वाली actions): पूरा, आपके commits `7820714`, `e31ac3a` (push हो चुके)। **Code layout सुधार:** पूरा, आपके commits `4ccb37f`, `0105d85` (branch `refactor/code-layout`, push हो चुके, CI pass)। **V0.5.2b** (उठाना, रखना, देना): पूरा। Branch `feature/v0.5.2b-prop-handoff` (`0105d85` से) पर आपका commit `0252b21`, push हो चुका, GitHub Actions run `51731849785` pass। **V0.5.2 पूरा।** विवरण नीचे "V0.5.2b: प्रगति" में। |
| V0.5.3 | Facial Animation Engine | उपयोगकर्ता ने `feature/v0.5.3-facial` पर `2a334d0` push किया। [CI run 52071569450](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52071569450) पास। |
| V0.5.4 | Background & Environment Engine | उपयोगकर्ता ने `feature/v0.5.4-environment` पर `0bbc1fb` push किया। [CI run 52073724102](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52073724102) पास। |
| V0.5.4b | Advanced Voice Engine | `feature/v0.5.4b-advanced-voice` को `0bbc1fb` से बनाया। उपयोगकर्ता ने वॉइस सैंपल मंज़ूर किए। सुधार `1dec761` के साथ [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52106042385)। V0.5.4b पूरा। |
| V0.5.5 | Multi-character Interaction | `feature/v0.5.5-interaction` पर `ce88922` पुश हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52114056561)। |
| V0.5.5a | Story cast and automatic acting | `ce88922` से `feature/v0.5.5a-story-cast` बनाई। कमिट `6567cda` पुश हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52122772837)। V0.5.5a पूरा। |
| V0.5.6 | Camera & Scene Direction | `feature/v0.5.6-camera` पर `8791ec1` पुश हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52224282501)। V0.5.6 पूरा। |
| V0.5.7 | Automatic Script-to-Animation | `feature/v0.5.7-script-to-animation` पर `a11958b` पुश हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52228996114)। V0.5.7 पूरा। |
| V0.5.8 | Testing & Performance | `feature/v0.5.8-performance` पर `c490b39` पुश हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52234998025)। V0.5.8 पूरा। |
| V0.5.9 | Pre-release gap fixes | आपका अनुरोध (2026-12-28): "वर्जन 0.6 के पहले उन सारी कमियों को तुम कंप्लीट करके ठीक कर दो... फिक्स ब्रांच, जहाँ पर तुम सारे कमियां जो है उनको सब एक बार में फिक्स करके डाल दो"। Branch `fix/v0.5.9-pre-release-gaps` (`c490b39` से)। आपका commit `e3f5e12` push हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52251560707)। V0.5.9 पूरा। विवरण नीचे "V0.5.9: प्रगति" में। |
| V0.6.0 | Production-ready Release | Plan मंज़ूर (2026-12-28): कहानी Claude लिखेगा, आपके push के बाद GitHub Actions render भी Claude चलाएगा। Branch `release/v0.6.0` (`e3f5e12` से)। नई कहानी `scripts/mele-ka-din.txt`। आपका commit `d08adfd` push हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52266387584) (default कहानी का Indic-TTS render सहित)। आपके चलाए [workflow run 52272764858](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52272764858) में `mele-ka-din.txt` का Indic-TTS render पास हुआ: 1920×1080, 30 fps, 65 सेकंड, आवाज़ सहित। Frames जाँचे। आपकी सुनकर मंज़ूरी बाकी। विवरण नीचे "V0.6.0: प्रगति" में। |
| V0.6.1a | पोशाक बदलकर नए पात्र: look system (Roadmap के बाद का काम) | Plan मंज़ूर (2026-12-28), आपके शब्द: "V0.6.1a शुरू करो"। Branch `feature/v0.6.1-character-looks` (`1304624` से)। काम और local जाँच पूरी (2026-12-28)। आपका commit `e22c39d` push हुआ, [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52294332796)। विवरण नीचे "V0.6.1a: प्रगति" में। |
| V0.6.1b | मौजूदा art से 3 नए base और 9 नए पात्र | आपके शब्द: "V0.6.1b शुरू करो"। Branch `feature/v0.6.1b-new-bases` (`e22c39d` से)। Commit `6c9fbf7` push, CI run `52315575954` पास। विवरण नीचे "V0.6.1b: प्रगति" में। |
| V0.6.2 | कहानी कवरेज: हर बनी जगह के Hindi शब्द, बिना art वाली जगह पर चेतावनी, बारिश में गहरा आसमान | `feature/v0.6.2-story-coverage` पर `dfaa2de` पुश हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52322988449)। V0.6.2 पूरा। |
| V0.6.3 | संवाद की फ्रेमिंग और झोपड़ी की चारपाई | `feature/v0.6.3-scene-framing` पर `b0948bd` पुश हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52475944680)। |
| V0.6.4 | कहानी के अनुसार पात्र और आवाज़ें | `feature/v0.6.4-auto-cast` पर `4389e09` पुश हुआ। [CI पास](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52479644647)। इसके बाद उपयोगकर्ता ने पिशाच की TXT `3ac56e2` में जोड़ी। |
| V0.6.5 | हिंदी पैराग्राफ से संवाद, पात्र, जगह और एक्शन | `feature/v0.6.5-script-understanding` पर लोकल कमिट `93fb7fb`। |
| V0.6.6 | पुश की कहानी का रेंडर और सीन का निर्देशन | पुश हुआ। |
| V0.6.7 | समूह का कैमरा और चाल | `1cb9f61` पुश हुआ। |
| V0.6.8 | मुड़कर लौटना | `ccbfa0a` की CI पास। |
| V0.6.9 | पेड़ और दरवाज़े के साथ एनीमेशन | `e4d5422` push, CI run `52703309923` पास। |
| V0.6.10 | TXT से automatic scene interaction | `9a90430` push, [CI run 52718115682](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52718115682) पास। |
| V0.6.11 | Automatic interaction coverage: 6 नए profiles | `e6a5fd2` push, CI run `52749692752` pass, user approval मिला। |
| V0.6.12 | Stationary observer in automatic interactions | Push `5c9223a`, CI run `52758923106` सफल। |
| V0.6.13 | CPU asset generation prototype | CPU benchmark pass (3 drafts, 84s, 8.82 GiB peak); visual review complete, production integration pending; regular CI running. |
| V0.6.14 | GitHub-only background draft automation | 2 actual novel AI drafts + walking previews + cross-run cache hit verified; production visual approval pending; regular render CI running. |
| V0.6.15 | Data-driven background landmark review | Hybrid pilot story, durable post-office plate, two new wardrobe looks, letter grip and structured draft input; local regression and all three GitHub workflows verified, 460 tests pass; actual Hindi video rendered. |

## अगला कदम

**V0.6.16:** Implemented locally and sample checked. Next: review the front-facing comparison, commit/push the version branch only when explicitly authorized, then verify GitHub full regression and Ramu render. Next independent character-library prototype should add distinct face/body base rigs rather than only wardrobe variants. Older versions and main stay untouched.

**समूह के सीन में कैमरा (उपयोगकर्ता की प्राथमिकता)** — दो या अधिक लोग बातचीत या साथ काम करें तो सभी पूरे सीन में एक ही वाइड शॉट में दिखें। वक्ता बदलने पर ज़ूम या कट न हो। चेहरे, हाथ और साझा काम दिखें। JSON प्रॉम्प्ट में नियम जोड़ दिया है। TXT प्लानर में अब दो या अधिक पात्रों का सीन वाइड रहता है। पहले से लिखे JSON के कैमरा निर्देश सुरक्षित हैं।

0. **V0.6.6** की branch V0.6.5 के `93fb7fb` से बनी। पहली प्राथमिकता कहानी से मेल खाते सीन, चाल और एक्शन हैं। साधारण 2D चित्र ठीक हैं। पात्रों के चेहरे और संवाद की गति बनाए रखें। उपयोगकर्ता commit और push करेंगे।
1. V0.5.0 `main` में merge नहीं होगा। यह आपका फ़ैसला है (2026-12-23)। `main` को न छुएँ।
2. V0.5.2a और code layout सुधार पूरे और push हो चुके।
3. V0.5.3 का plan मंज़ूर है। Branch `feature/v0.5.3-facial` को `feature/v0.5.2b-prop-handoff` के `0252b21` से बनाया गया। एक बार version मंज़ूर होने पर local जाँच और report तक काम चलेगा। Commit और push उपयोगकर्ता करेंगे।
   - V0.5.2 के लिए दी गई `.claude/settings.local.json` की खुली मंजूरी (`"Bash"`, `"PowerShell"`, `"Edit(./**)"`) हटा दी गई (2026-12-27)।
   - काम किसी दूसरे AI tool (जैसे Codex) में भी जारी हो सकता है: नियम `AGENTS.md` में हैं (वही जो `CLAUDE.md` में), स्थिति यही file। Codex cloud को सिर्फ़ push हुआ code दिखता है, इसलिए नई docs पहले commit/push करें।
4. V0.5.3 और V0.5.4 के CI runs पास। Push पर default story `purani-haveli-ka-raaz.json` चलती है। असली Indic-TTS के साथ `facial-showcase.json` और `environment-showcase.json` के अलग renders बाकी हैं।
5. उपयोगकर्ता की प्राथमिकता सहज बोलचाल वाली हिंदी है। किसी खास क्षेत्रीय उच्चारण की शर्त नहीं है। V0.5.9 पूरा (`e3f5e12`, CI पास)। उपयोगकर्ता की अनुमति से वैकल्पिक: GitHub Actions पर `scripts/pre-release-showcase.txt` का असली Indic-TTS render और Kokoro वाला चरण। V0.6.0 का commit `d08adfd` push हुआ, CI पास। Claude का `gh workflow run` HTTP 403 ("Must have admin rights") से रुका, इसलिए render उपयोगकर्ता ने चलाया: run `52272764858` पास, "मेले का दिन" का Indic-TTS video artifact `indian-cartoon-preview` में। Roadmap (V0.4.23 → V0.6.0) पूरा। आपके फ़ैसले से `main` में merge नहीं होगा। आगे का काम आपकी नई मंज़ूरी से।
6. वैकल्पिक: GitHub Actions पर showcase `standard-rig-showcase.json` को असली Indic-TTS आवाज़ के साथ render करना।
   - यह "Run workflow" से होगा।
   - Branch `feature/v0.5.0-auto-rig` और story `standard-rig-showcase.json` चुननी होगी।

## V0.6.6: लोकल जाँच पूरी (2026-12-29)

- [पिछले पुश](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52492812246) पर पुरानी हवेली की कहानी चली थी। अब पुश में बदली TXT और JSON फ़ाइलें एक बार चुनकर वही सूची preflight और रेंडर में इस्तेमाल होती है। एक ही कहानी की दोनों फ़ाइलें साथ बदलें तो JSON को प्राथमिकता। नई ब्रांच के पहले पुश पर सबसे ऊपर वाले कमिट का बदलाव लिया जाता है। हाथ से Run workflow अभी भी उपलब्ध है।
- उपयोगकर्ता के `output/indian-cartoon-preview (2)` की वीडियो, मूल स्क्रिप्ट और आवाज़ रिपोर्ट देखीं। 23 मिनट के रेफ़रेंस वीडियो से दूर से आते पात्र, पूरे शरीर वाले शॉट और रात में जगह दिखाने का तरीका देखा। उसका चित्र या ऑडियो कहानी में नहीं लगाया।
- `scripts/गाँव में पिशाच का साया.json` में 19 सीन, 10 बैकग्राउंड और पुराने रेंडर की 75 पंक्तियाँ हैं। बाज़ार, आँगन, बरगद, पंचायत, मंदिर, पगडंडी, अँधेरा जंगल और सूना कुआँ। पिशाच के लिए लाल आँखों वाला `char_shadow_entity`, तैरना, दिखाई देना और धुएँ में गायब होना। साथ की TXT में शीर्षक और साये की भूमिका सुधारी। JSON निर्देशन के लिए `docs/STORY_PROMPT_HI.md` देखें।
- TXT के लिए रात और सुबह, यात्रा में एक साथ कई पात्रों का चलना, गाँव की पगडंडी पर दूरी के साथ कद बदलना, और “ज़ोर से चिल्लाया” में नकली श्रोता हटाना। सटीक रास्ते, साये की एंट्री और दीयों की जगह इस कहानी के JSON में तय हैं।

- लोकल वीडियो `output/v066/pishach.mp4` में पहले रेंडर के 75 कैश किए गए हिंदी क्लिप इस्तेमाल हुए। FFprobe में 768×432, 24 fps, 5963 फ्रेम और ऑडियो सहित 248.46 सेकंड मिले। `output/v066/frames.jpg` के 24 फ्रेम और चाल के चार अतिरिक्त फ्रेम देखे। पगडंडी पर तीन लोग पास आते हैं। मंदिर पर साया ओझल होता है।
- 95 लक्षित टेस्ट पास। सभी 21 ज़रूरी एसेट उपलब्ध। 80 तैयार पात्रों और पशुओं की जाँच हुई। पिछले संस्करण की 45 स्क्रिप्ट के preflight, 178 पुराने फ्रेम और 18 रिग की 108 मुद्राएँ अपरिवर्तित। पूरी टेस्ट सूट और GitHub पर नया workflow अभी बाकी हैं।
- नई कहानी के लिए AI से सीधे JSON बनवाकर preflight और मुख्य फ्रेम जाँचें। TXT से शुरुआती ड्राफ्ट बनता है। दोनों में उपलब्ध चित्रों और एक्शन की सीमा है।

## V0.6.5: प्रगति (2026-12-29)

- बिना सीन हेडिंग या संवाद लेबल वाले हिंदी पैराग्राफ से दो कहानियाँ बनाईं। संवाद के आगे या पीछे वक्ता, सुनने वाले का नाम, छोटे सीधे संवाद और कुछ सर्वनाम पहचाने जाते हैं। अप्रत्यक्ष संवाद नैरेशन में रहता है। अनिश्चित वक्ता की चेतावनी मिलती है। लंबे वाक्यों, कई संभावित वक्ताओं और अपरिचित शब्दों की जाँच अभी ज़रूरी है।
- अब सफ़र में गंतव्य की जगह चुनी जाती है। पिछले सीन के एक पात्र या जोड़ी को अगले सीन में “वह” या “दोनों” से आगे ले जा सकते हैं। “पानी नहीं पिया” पर पीने का एक्शन नहीं लगता। “चल पड़े” पहचानने से पुराने TXT में `badal-wala-din` के दूसरे सीन में जोड़ी का क्रम पिछले सीन जैसा रहता है और दोनों चलते हैं। `nani-ka-ghar` के तीसरे सीन में चिंटू चलता है।
- लोकल Kokoro वीडियो 1280×720, 24 fps और ऑडियो सहित बने। `output/v065/pehli-boond.mp4` में पायल और दादी खेत से गाँव लौटती हैं (544 फ्रेम, 22.67 सेकंड)। `output/v065/thanda-paani.mp4` में रोहन और माँ हैं (290 फ्रेम, 12.08 सेकंड)। `output/qa/v065/check.png`, `paani.png` और `drink.png` देखे। रोहन पानी पीते समय गिलास मुँह तक उठाता है। गिलास सीन शुरू होने से ही हाथ में है।
- 85 लक्षित टेस्ट पास। 10 TXT कहानियों का preflight पास। V0.6.4 से तुलना में 80 तैयार पात्रों और जानवरों के फ्रेम, 45 JSON कहानियों के preflight और 178 golden frames समान हैं। पूरी unittest suite और Indic-TTS रेंडर लोकल पर नहीं चलाए।

## V0.6.4: प्रगति (2026-12-29)

- नाम वाले हिंदी संवाद, कुछ पारिवारिक रिश्ते, परिचय और बोलने वाले के वाक्य से पूरी कहानी के लिए एक बार पात्र चुने जाते हैं। लिखी हुई भूमिकाओं और cast फ़ाइल को प्राथमिकता है। अनुमान और उपलब्ध लुक की कमी `.plan.json` में दिखती है। संकेत न मिलने पर क्रम से पुरुष या महिला का अस्थायी लुक लगता है। नाम के साथ भूमिका लिखकर बदलें।
- मौजूदा art से पोशाक और लुक चुने जाते हैं। कुछ चेहरे एक जैसे हैं। नया चेहरा बनाने या मनमाने गद्य से हर नाम पहचानने की सुविधा नहीं है।
- नई TXT कहानी में `settings.autoVoices` चालू है। रिकॉर्डिंग, कथावाचक और तय voice profiles सुरक्षित हैं। Kokoro की हिंदी आवाज़ें और एक जैसी आवाज़ व शैली दोहराने पर हल्का pitch बदलाव उपलब्ध है। पुराने JSON में यह विकल्प अपने आप चालू नहीं होता।
- नमूना `scripts/chabi-ka-raaz.txt` से `output/v064/chabi-ka-raaz.mp4` बना। लोकल Kokoro, 1280×720, 24 fps, 337 फ्रेम, 14.04 सेकंड। चार नामों को चार लुक और चार आवाज़ें मिलीं। तीनों सीन के फ्रेम `output/qa/v064/check.png` और आवाज़ रिपोर्ट `output/qa/v064/voice.json` जाँची।

- 90 लक्षित टेस्ट और आठ TXT कहानियों के preflight पास। V0.6.3 के 80 तैयार पात्रों और जानवरों के फ्रेम, 45 JSON कहानियों के preflight और 178 golden frames समान। सभी 18 रिग के 108 नमूना पोज़ पुरानी जाँच में मिले। पूरी पोज़ जाँच और पूरी unittest suite दोबारा नहीं चलाई। Indic-TTS का voice plan और FFmpeg का pitch बदलाव जाँचा, असली Indic-TTS रेंडर बाकी है।

## V0.6.3: प्रगति (2026-12-29)

- नई TXT कहानियों के संवाद में `camera.cuts` चालू है। कई पात्र हों तो कैमरा सीधे वक्ता पर जाता है और छोटे विराम में शॉट बनाए रखता है। साफ़ फ्रेम न मिले तो वाइड शॉट रहता है। पुराने JSON में बिना इस विकल्प के ज़ूम पहले जैसा है।
- `bg_hut_interior` में `prop_charpai` हो तो कमरे का बायाँ हिस्सा दिखता है। इससे पृष्ठभूमि में बनी चारपाई फ्रेम से बाहर रहती है। मूल चित्र और बैठने की जगह नहीं बदली। यह बदलाव इसी कमरे और चारपाई तक सीमित है।
- 50 लक्षित टेस्ट पास। `dfaa2de` से तुलना में 80 तैयार पात्रों और जानवरों के फ्रेम, 45 कहानियों के preflight, 178 golden frames, 2,954 पोज़ और सामान पकड़ने वाले 1,314 पोज़ समान। पूरी unittest suite और CI नहीं चलाए।
- लोकल Kokoro से `scripts/badal-wala-din.txt` का `output/v063/badal-wala-din.mp4` बना। 1280×720, 24 fps, 1,019 फ्रेम, 42.46 सेकंड, ऑडियो सहित। चारों सीन के फ्रेम देखे (`output/qa/v063/early.png`, `output/qa/v063/check.png`)। इस बार Indic-TTS की जाँच नहीं हुई।

## V0.6.2: प्रगति (2026-12-28)

- **Plan** (V0.6.1 plan में प्रस्तावित, आपके शब्द "V0.6.2 शुरू करो"):
  - हर बनी जगह के Hindi शब्द;
  - जिन जगहों की तस्वीर नहीं बनी, उनके नाम पर चेतावनी;
  - बारिश में आसमान गहरा।
- **जगहें:**
  - 38 approved backgrounds में से 17 तक planner नहीं पहुँचता था। अब हर एक के शब्द हैं। उदाहरण: खलिहान, झोपड़ी, किचन, बंगला, सोफ़े (living room), बच्चों के कमरे, खेल का मैदान, महल के बगीचे, मंदिर के अंदर, जगन्नाथ पुरी, गंगा के किनारे, स्वर्गलोक, हवेली के अंदर, डरावने जंगल, शापित बरगद, भूतिया कुआँ, रास्ते में।
  - जगह अब शब्द-समूह (phrase) से भी पहचानी जाती है। पहला मिलता नियम जीतता है, इसलिए "मंदिर के अंदर" "मंदिर" से पहले आता है। नुक़्ता वाले दोनों रूप चलते हैं।
  - अकेले "रास्ता" या "मैदान" जैसे आम शब्द जानबूझकर नहीं जोड़े, ताकि "रास्ता दिखाया" जैसी बात पर scene न बदले।
- **बिना art वाली जगहें:** `hindi_roles.json` में नई सूची `missing_locations` (स्टेशन, थाना, अदालत, दफ़्तर, बस अड्डा, गौशाला, बगीचा, ढाबा, पुस्तकालय, पुल, झरना, पहाड़, गुफा, रेगिस्तान, झील, समुद्र, श्मशान, कब्रिस्तान, तहखाना, खंडहर, छत, शयनकक्ष, बाथरूम, युद्ध का मैदान, जेल, पाताल, अंतरिक्ष, चाँद, हाईवे)। ऐसी जगह आने पर planner चेतावनी देता है, जैसे: "No background yet for 'पहाड़' (bg_mountain_peak is planned), keeping the scene's place"। पहले वह चुपचाप पुरानी जगह रखता था।
- **बारिश और बादल:**
  - V0.5.4 वाली `environment.rain` पहले से रोशनी घटाती थी, पर आसमान नीला ही रहता था। नया `environment.overcast` (0–1) तस्वीर के ऊपरी हिस्से का नीला आसमान और सफ़ेद बादल धूसर करता है। पेड़, छत, पात्र और सामान अपने रंग में रहते हैं।
  - 8 बाहरी backgrounds पर तस्वीर देखकर जाँचा। Scene में `overcast` न हो तो render पहले जैसा ही है, और golden frames वही रहे।
  - Planner की बारिश अब `{"rain": .6, "wind": .3, "overcast": .8}` है। तीन मात्राएँ आज़माकर यह चुनी: आसमान गहरा, बूँदें साफ़, पात्र के रंग बचे रहें।
  - नए संकेत: "बारिश शुरू", "बरसात होने लगी", "पानी बरसने लगा"। "बादल छा"/"बादल घिर" पर बिना बारिश के बादल (`overcast` .7)। कोहरा और बर्फ़ पहले जैसे।
- **बाकी:** मौसम के लिए नई बाहरी जगहें जुड़ीं। कुर्सी वाले कमरों में living room और बच्चों का कमरा जुड़े।
- **Tests:**
  - नए `tests/test_story_coverage.py` (8): हर approved background के शब्द, 20 वाक्यों पर जगह की पहचान (NFD नुक़्ता समेत), बिना art वाली जगह की चेतावनी, बारिश/बादल/कोहरा, आसमान का mask, overcast से सिर्फ़ आसमान गहरा, validation।
  - बारिश वाले 2 पुराने tests नई बारिश के हिसाब से बदले।
  - `scripts/` की छहों कहानियों की जगहें और चेतावनियाँ बदलाव से पहले और बाद में एक जैसी रहीं। बारिश वाले 3 scenes अब नई बारिश लेते हैं।
- **Regression** (c490b39 से तुलना): V0.5.1 के 210 poses, 146 prop poses, 178 golden frames, 45 कहानियों का preflight: सब IDENTICAL। पूरा suite: 359 tests, 358 pass। सिर्फ़ पुराना local fail `test_small_resampled_eye_refinement` (Pillow/numpy versions, CI पर pass)।
- **नमूना video:** नई कहानी `scripts/badal-wala-din.txt` (खलिहान, रास्ते में बादल, खेत में बारिश, झोपड़ी में दादी चारपाई पर)। बिना चेतावनी plan हुई। Local SAPI timing आवाज़ से `output/v062/badal-wala-din-local.mp4` (1280×720, 36.9 s)। 12 frames देखे: दोनों नई जगहें सही, बादलों में आसमान धूसर, बारिश में गहरा आसमान और साफ़ बूँदें, दादी के पैर ज़मीन पर।
- **सीमाएँ:**
  - जगह सिर्फ़ सूची के शब्दों से पहचानी जाती है।
  - Background में बनी चारपाई (झोपड़ी) बैठने के लिए इस्तेमाल नहीं होती, इसलिए planner की चारपाई उसके पास अलग दिखती है।
  - आसमान रंग से पहचाना जाता है, इसलिए तस्वीर में ऊपर की हल्की नीली दीवार भी धूसर हो सकती है।

## V0.6.1b: प्रगति (2026-12-28)

- **नए base** (मौजूदा art से `tools/convert_to_standard.py`, नई painting नहीं; rig, QA, review तस्वीरें देखकर approve):
  - `char_std_man` (कुर्ता-धोती, `char_father_village` से): पैर वाला, दौड़ भी सकता है। QA 173 poses, समस्या 0।
  - `char_std_woman` (साड़ी, `char_teacher_female` से): QA 157 poses।
  - `char_std_girl` (घाघरा-चोली, दो चोटियाँ, `char_kid_girl` से): QA 157 poses।
  - तीनों बैठते-सोते हैं (side view) और सामान पकड़ते हैं। हर base की `wardrobe.json` बनी।
  - Cutting guides: `tools/standard_conversions/char_std_{man,woman,girl}.json`। Tool में नए विकल्प: view-level `repair` और part-level `drop`।
- **9 looks:** `char_kisan`, `char_dukandar`, `char_pujari`, `char_dada` (आदमी); `char_maa`, `char_sabziwali`, `char_chachi` (औरत); `char_girl_b`, `char_girl_c` (लड़की)।
- **दाढ़ी (`beard`):** कनपटी से जबड़े तक, ठुड्डी के थोड़ा नीचे तक, होंठ के पास खुली, outline और बालों की लकीरों के साथ। आदमी के base के लिए बनी है।
- **कमियाँ जो इस दौरान मिलीं और ठीक हुईं:**
  - बोलते समय mouth sprites में कॉलर का पुराना रंग दिखता था और मूँछ नहीं बदलती थी। अब कपड़े और बालों के rules में `mouth_*` है, और होंठ/दाँत बचाने के लिए `rows` लगी है। V0.6.1a के 4 looks भी refresh हुए।
  - सफ़ेद बालों में outline के साथ बिंदु बनते थे। अब hair rule में `min_width: 1` है।
  - Wardrobe में नया `rows` विकल्प: गमछा कमर के ऊपर और धोती कुर्ते की चीर में।
- **Planner:** किसान, दुकानदार/सेठ, पुजारी/पंडित, दादा/नाना और माँ/बहू अब नए looks पर जाते हैं। नए शब्द: चाची/बुआ/मौसी, सब्ज़ीवाली। पिता/पापा/बाबा/चाचा → आदमी base, शिक्षिका/मैडम → औरत base, लड़की/बेटी/बच्ची → लड़की base। छात्रा पहले की तरह school वाली लड़की। `scripts/` की छहों `.txt` कहानियाँ (नई सीटों के साथ भी) preflight में render के लिए तैयार; `pre-release-showcase` की पुरानी चेतावनी "no location cue" बनी है।
- **कुर्सी पर बैठना (planner):** नमूना video में दादा कुर्सी पर बैठे तो पैर हवा में लटके थे। कारण V0.5.9 से चला आ रहा है: planner कुर्सी/चारपाई को पात्र की ऊँचाई का 3/4 बनाता था, और cartoon के पैर छोटे हैं। आदमी के पैर सिर्फ़ .172 ऊँचाई तक की सीट पर ज़मीन छूते हैं, बच्चे के .209 और दादी (साड़ी) के .221 तक। अब बैठने वाली सीट इस सीमा की 0.9 बनती है (`skeleton_rig.max_grounded_seat`, वही जाँच जो बैठने का pose करता है)। सोने वाली चारपाई और story JSON की सीटें नहीं बदलीं। कुर्सी अब पहले से छोटी दिखती है, पर पैर ज़मीन पर टिके रहते हैं।
- **Tests:**
  - `tests/test_new_bases.py`: 12 पास, जिनमें सीट के 2 नए tests।
  - `tests/test_script_planner.py` के 3 tests नए पात्रों के हिसाब से बदले।
  - माँ और लड़की अब नए bases पर जाती हैं, इसलिए 3 पुराने tests में पुराना पात्र साफ़ लिखा गया, ताकि वे वही जाँचें जो पहले जाँचते थे: village माँ (बैठ नहीं सकती), painted लड़की (तीन-चौथाई चेहरे पर डर नहीं)। "मेले का दिन" की namaste वाली चेतावनी अब नहीं आती, क्योंकि `char_maa` namaste कर सकती है।
- **Regression** (c490b39 से तुलना): V0.5.1 के 210 poses, 146 prop poses, 178 golden frames, 45 कहानियों का preflight: सब IDENTICAL। पूरा suite: 349 tests। पहले चलाने पर 4 fail हुए: पुराना local fail `test_small_resampled_eye_refinement`, और ऊपर वाले 3 tests। उन्हें ठीक करके planner, सीट, looks, skeleton rig और render performance की test files फिर चलाईं; सब पास।
- **नमूना video:** `output/v061b/nayi-fasal-local.mp4` (local SAPI आवाज़ से timing, 1280×720, 62.8 s)। Frames देखे: हर पात्र के सही कपड़े, close-ups, परोसना, पीना, चारपाई पर सोना। सीट सुधार के बाद खेत (चारपाई पर थाली के साथ) और मंदिर (कुर्सी) के scenes दोबारा render किए (`output/v061b/seats.mp4`): दोनों में पैर ज़मीन पर हैं।
- **नई कहानी:** `scripts/nayi-fasal.txt` (5 scenes, 9 नए पात्र: बैठकर खाना, देना, प्रणाम, कुर्सी पर बैठना, परोसना, पीना, चारपाई पर सोना)।
- **सीमाएँ:** साड़ी और घाघरे वाले base दौड़ते नहीं; दाढ़ी सिर्फ़ आदमी के base पर ठीक दिखती है; औरत के base पर सफ़ेद बाल करने पर एक भौंह गहरी रहती है; आदमी की धोती का पिछला किनारा side view में सीधा है; पैरों के हिसाब से बनी कुर्सी पात्र के मुकाबले छोटी दिखती है।

## V0.6.1a: प्रगति (2026-12-28)

- **बना:**
  - `cartoon/skeleton/looks.py`: base की material पहचान और रंग बदलना, छपाई, सिर की चीज़ें (चश्मा, बिंदी, तिलक, मूँछ, टोपी, पगड़ी)।
  - Base के लिए `wardrobe.json`: `char_std_grandmother` (साड़ी, बॉर्डर, गहने, बाल, त्वचा) और `char_std_kid_boy` (कमीज़, निक्कर, बाल, त्वचा)।
  - `skeleton_rig.install_look`: look को base का rig मिलता है, सिर्फ़ part images बदलती हैं। Look के सिर के चारों ओर टोपी या पगड़ी के लिए जगह (`head_pad`)।
  - Registry: look entry में `base`, `look`, base का `rig_sha256` और `wardrobe_sha256`। Base बदलने पर preflight `refresh` बताता है।
  - `tools/character_look.py`: `masks`, `add`, `refresh`, `preview`।
  - नए पात्र: `char_nani`, `char_padosan_amma`, `char_kid_boy_b`, `char_kid_boy_c` (preview `assets/character_looks/`)।
  - Hindi planner: `नानी`, `पड़ोसन` शब्द। एक ही भूमिका के दूसरे और तीसरे नामित पात्र को अगला look (`alternates`)।
  - कहानी `scripts/nani-ka-ghar.txt`, tests `tests/test_character_looks.py` (10)।
- **जाँच:**
  - 10 नए tests पास।
  - Material map और चारों looks की review sheets देखीं (`output/qa/looks/`)।
  - सिर की चीज़ों की test sheet देखी। टोपी और पगड़ी का आकार दो बार सुधारा।
  - "नानी का घर" का local SAPI timing आवाज़ से render (`output/qa/v061/nani-timing.mp4`, 1920×1080, 36.7 s)। Frames देखे: हर पात्र का अपना look, बैठना, दौड़ना, परोसना और थाली के साथ खाना सही।
  - c490b39 से तुलना: V0.5.1 के 210 poses, 146 prop poses, 178 golden frames, 45 कहानियों का preflight: सब IDENTICAL।
  - पूरा suite: 339 tests, 338 pass। सिर्फ़ पुराना local fail `test_small_resampled_eye_refinement` (Pillow/numpy versions, CI पर pass)।
  - `qa.skeleton_rig_qa` local पर नहीं चलाया: base rigs नहीं बदले और looks इस audit में शामिल नहीं होते। यह gate GitHub Actions पर push के बाद चलेगा।
- **सीमाएँ:** शरीर, चेहरा और कपड़े का प्रकार base जैसे रहते हैं। एक base के दो looks साथ हों तो चेहरे मिलते-जुलते दिखते हैं। दाढ़ी अभी नहीं है; यह V0.6.1b में आदमी के base के साथ आएगी।

## V0.6.1 plan (2026-12-28 को मंज़ूर)

आपका लक्ष्य, आपके शब्दों में: "2-3 पात्र जो है जिसके अंदर तुमने सारी चीज़ें कर ली है, क्या उन्हीं पात्र को अपन मॉडिफाई करके जैसे उनका साड़ी चेंज करके दूसरी साड़ी पहनाना... हर अलग-अलग पात्र को अलग-अलग तरीके से पूरा ट्रेन करना, ये तो बहुत लेंदी काम हो जाएगा।"

- **V0.6.1a, look system (2 मौजूदा standard पात्रों पर: `char_std_grandmother`, `char_std_kid_boy`):**
  - नया पात्र = base + look, सिर्फ़ JSON से। कंकाल, हरकतें, बैठना-सोना, सामान, भाव और lip sync base से आते हैं।
  - कपड़ों का रंग हिस्सेवार (साड़ी, ब्लाउज़, कुर्ता, पैंट), बाल और त्वचा का रंग।
  - साड़ी पर बॉर्डर और छपाई।
  - ऊपर से जोड़ी चीज़ें: चश्मा, पगड़ी, टोपी, मूँछ, दाढ़ी, बिंदी, गहने। ये सिर के साथ हिलती हैं।
  - हिंदी कहानी में नाम (जैसे "नानी") से look वाला पात्र चुना जाए।
  - नमूने: नानी, पड़ोसन दादी, दूसरा लड़का।
- **V0.6.1b:** मौजूदा art से 3 नए base: आदमी (`char_father_village`), जवान औरत (`char_teacher_female`), लड़की (`char_kid_girl`)। फिर उनसे लगभग 10 पात्र।
- **सीमाएँ:** शरीर और चेहरा base जैसा रहेगा। कपड़े का प्रकार नहीं बदलेगा (साड़ी से सलवार नहीं)। एक ही base के दो पात्र साथ हों तो चेहरे मिलते-जुलते दिखेंगे।
- **बाद में (V0.6.2, "कहानी कवरेज"):** 17 बनी हुई जगहें हिंदी शब्दों से जोड़ना, अनजान जगह पर चेतावनी, बारिश में आसमान गहरा।
- **छोड़ दी गईं (आपका फ़ैसला):** नमस्ते की art की कमी, पालथी, front/back view में सामान, एक हाथ से दूसरे हाथ, फ़ोन पर बाँह का चेहरे के आगे आना, थाली का सीधा दिखना, साड़ी वाली दादी का ज़मीन से उठाना। आपके शब्द: "इनसे ज़रूरी नहीं है कि इनका कोई काम हो अपनी स्टोरी में, उसको इग्नोर किया जा सकता है।"

## V0.6.0: प्रगति (2026-12-28)

- **लक्ष्य:** एक नई हिंदी कहानी, बिना नया code लिखे, script से MP4 तक।
- **कहानी:** [`scripts/mele-ka-din.txt`](../../scripts/mele-ka-din.txt) "मेले का दिन", 6 scenes:
  - आँगन: दादी कुर्सी पर बैठी हैं, बिट्टू दौड़कर आता है और प्रणाम करता है, दादी पैसे देती हैं;
  - कुआँ: पापा, बिट्टू पानी पीता है और सिर हिलाता है;
  - मेला: दुकानदार, बिट्टू जलेबी खाता है, Munia रोती है;
  - मंदिर: बारिश, माँ मिलती है;
  - रात: दादी चारपाई पर, बिट्टू सो जाता है।
- **पहली बार बिना code:** कहानी plan हुई और MP4 बना (65.9 सेकंड)। Frames में 4 कमियाँ मिलीं:
  - मंदिर में बारिश नहीं आई;
  - "दादी, प्रणाम!" पर namaste नहीं हुआ;
  - थाली जलेबी खरीदने से पहले हाथ में थी;
  - "मुनिया रो रही थी" पर भी वह मुस्कुरा रही थी।
- **फ़ैसला:** आपने कहा "सब ठीक करो"। Engine में आम नियम की तरह ठीक किया, इस कहानी के लिए कोई खास code नहीं:
  - बाहर वाली जगहों की सूची `hindi_roles.json` (`outdoor`) में;
  - पहले तीन शब्दों में अभिवादन हो तो namaste;
  - खाना खाने की line से हाथ में;
  - narration में लिखा भाव तब तक चेहरे पर रहता है जब तक narration दूसरा भाव न बताए।
  - कहानी का एक भी शब्द बदले बिना दोबारा चलाई: चारों ठीक। Final plan render हुए plan से समान (सिर्फ़ version 0.6.0)।
- **एक बदलाव वापस लिया:** Three-quarter village चेहरे पर authored "scared" की preflight रोक हटाने से पुराना test `test_horror_cast` fail हुआ। इसलिए वह रोक वैसी ही रखी। Planner village और legacy पात्रों पर narration वाला डर नहीं लिखता; उनकी अपनी डर वाली line पर डर अब भी दिखता है।
- **जाँच:**
  - नए tests `tests/test_release_v060.py`: 7 पास।
  - Full suite: 329 में से 328 पास। सिर्फ़ इस computer पर पहले से दर्ज `test_small_resampled_eye_refinement` fail हुआ।
  - `c490b39` से मिलान: 178 golden frames, 45 preflight results, 210 poses और 146 सामान वाले poses समान।
  - नमूना: `output/qa/v060/mele-ka-din-timing.mp4` (960×540, 24 fps, 65.9 सेकंड), इस computer की English SAPI आवाज़ सिर्फ़ timing के लिए। 32 frames और zoom किए हुए frames देखे।
- **असली हिंदी आवाज़ वाला render (GitHub Actions):** run `52272764858`, voice `indictts`। Artifact का plan local plan से बिल्कुल समान। Video 1920×1080, 30 fps, 1950 frames, 65 सेकंड, AAC आवाज़ (औसत −14.6 dB, max −0.3 dB, 1.5 सेकंड से लंबी चुप्पी नहीं)। 32 frames और आख़िरी frames देखे: सभी 6 scenes, बोलने वाले के close-up, आख़िर में बिट्टू चारपाई पर पूरा लेट जाता है। उच्चारण और आवाज़ की गुणवत्ता सुनकर ही जाँची जा सकती है।
- **सीमाएँ:**
  - गाँव वाली माँ के rig में namaste नहीं है (plan में note आता है);
  - बारिश में आसमान गहरा नहीं होता;
  - दो पात्रों के बीच सामान का planned लेन-देन नहीं होता।

## V0.5.9: प्रगति (2026-12-28)

V0.5.3–V0.5.8 की cross-check में मिली कमियाँ इस एक branch पर ठीक कीं ([CHANGELOG](../../CHANGELOG.md), [guide](../../STORY_JSON_GUIDE.md))।

- **चेहरे:** सभी village इंसान और legacy `woman`, `elder`, `farmer_walk` अब `happy`, `angry`, `sad`, `scared`, `surprised` दिखाते हैं और बोलने वाले की ओर देखते हैं (`cartoon/rigs/face_emotions.py`)। सिर्फ़ आँख और मुँह का हिस्सा बदलता है। `neutral` मूल painting ही है। Turnaround views में भौंह अब आकार से अलग की जाती है, इसलिए भाव के साथ भौंह साफ़ बदलती है। Spirits जानबूझकर neutral हैं।
- **Script planner:** narration से 12 actions मिलते हैं (walk, run, namaste, nod, point, give, pick, cook, serve, eat, drink, phone) और बैठना, सोना, खड़े होना भी। हर clause का अपना कर्ता होता है, और सर्वनाम पिछली line का कर्ता लेते हैं। Standard characters को सामान मिलता है: कलछी, गिलास, फ़ोन, थाली। बैठने या सोने पर उनके नीचे चारपाई या कुर्सी भी लगती है।
- **थोड़े समय के लिए सामान:** `held_props` में `from`/`until` line cue। Preflight हर window और beat के शुरू होने पर खाली-हाथ के नियम जाँचता है। परोसी गई थाली परोसने वाली line पर खाने वाले के हाथ में आती है, और गिलास सोने से पहले हट जाता है।
- **भाव के शब्द और आवाज़:** ज़्यादा cue शब्द, शब्दों के stem, नुक्ता वाली spelling और निषेध (`घबराओ मत` neutral रहता है) पहचाने जाते हैं। डर में धीमा कंपन और आवाज़ का हल्का थरथराना आता है। हैरानी ऊँचे सुर से शुरू होकर नीचे आती है।
- **Camera:** रुके हुए close-up में पड़ोसी पात्र का कटा हिस्सा नहीं दिखता। Camera थोड़ा खिसकता है या zoom बदलता है।
- **जाँच:**
  - नए tests `tests/test_pre_release_gaps.py`: 23 पास।
  - Full suite: 322 में से 321 पास। सिर्फ़ इस computer पर पहले से दर्ज `test_small_resampled_eye_refinement` fail हुआ।
  - `c490b39` से मिलान: 178 golden frames, 45 कहानियों के preflight results, 210 movement/posture poses और 146 सामान वाले poses समान।
  - Ducking की जाँच असली रिकॉर्ड की हुई आवाज़ के साथ: बोलते समय music −12.4 dB और effects −4.4 dB, बीच के gap में वापस।
- **नमूना:** `scripts/pre-release-showcase.txt` से `output/qa/fixgaps/pre-release-showcase.mp4` (960×540, 24 fps, 39.5 सेकंड)। इसमें इस computer की English SAPI आवाज़ सिर्फ़ timing के लिए है, असली हिंदी आवाज़ नहीं। 24 frames और zoom किए हुए frames देखे: रसोई (कलछी, दौड़ना, परोसना, थाली से खाना), आँगन (चारपाई पर बैठी दादी फ़ोन पर, गोलू पानी पीता है), खेत (भाव, नज़र, साफ़ close-up), रात (गोलू चारपाई पर सोता है)।
- **बाकी:**
  - असली Indic-TTS वाला render और Kokoro CI चरण push के बाद होंगे।
  - ढलान वाली ज़मीन पर परछाईं नहीं बदली।
  - "1" नाम वाले दो पुराने commit messages वैसे ही हैं।
  - और characters को standard format में बदलना बाकी है।
  - दो पात्रों के बीच सामान का planned hand-over नहीं होता: परोसने वाला सिर्फ़ हाथ से इशारा करता है।

## V0.5.8: प्रगति (2026-12-28)

- बैकग्राउंड को काम के आकार में एक बार resize करके उसकी अलग कॉपी पर हर फ्रेम बनता है। कतार में फ़्रेम की संख्या worker संख्या के दोगुने तक सीमित है। गाँव के पात्रों के बड़े पोज़ कम समय तक कैश में रहते हैं। जोड़ की जाँच में जुड़े पिक्सेल की क्षैतिज पट्टियाँ गिनी जाती हैं। मूल सीमा और चार दिशाओं में जुड़ाव की शर्त वही है।
- [मापने का तरीका](../../README.md#measuring-render-performance-v058) और `python -m qa.render_benchmark`। मशीन पर दो workers, 960×540, 24 fps। समय में worker startup, फ्रेम और RGB हैश शामिल हैं। TTS और एन्कोडिंग अलग हैं। हर 50 ms पर parent और workers का कुल RSS लिया जाता है। साझा मेमोरी दो बार गिनी जा सकती है।
- तीन-तीन स्थानीय रन की माध्यिका। V0.5.7 और V0.5.8 में सभी RGB हैश समान मिले। रिपोर्ट `output/qa/v058/` में `before` और `optimized` नामों से हैं।

| दृश्य | समय पहले → अब | समय की बचत | पीक RSS पहले → अब | मेमोरी की बचत |
|---|---|---|---|---|
| बाज़ार, 120 फ्रेम | 8.086 → 4.001 सेकंड | 50.52% | 193.21 → 156.50 MiB | 19.00% |
| कक्षा, 203 फ्रेम, संवाद सहित | 81.239 → 36.970 सेकंड | 54.49% | 677.66 → 415.02 MiB | 38.76% |

- Python 3.11.18, Pillow 13.0.0, NumPy 2.4.6 पर सभी 299 टेस्ट पास। पहले Python 3.13.14, Pillow 12.1.1, NumPy 2.4.3 वाले रन में 298 में से केवल पहले से दर्ज `test_small_resampled_eye_refinement` विफल हुआ (0.1378 < 0.14)। इसके बाद बेंचमार्क की तुलना का एक और टेस्ट जोड़ा। मूल सीमा नहीं बदली।
- 3×3 के सभी 512 मास्क और हर शुरुआती पिक्सेल पर पुरानी flood fill से गिनती और मास्क मिले। 45 पुरानी कहानियों के preflight परिणाम, 178 golden frames, 64 उपलब्ध पात्रों और जानवरों के idle frames, 121 planned entries के status, 330 movement और posture पोज़ और 146 सामान वाले पोज़ V0.5.7 की स्थानीय रिपोर्ट से समान मिले।
- `scripts/classroom.txt` से Kokoro हिंदी आवाज़ का नया वीडियो `output/performance-classroom-local.mp4` बना। 1280×720, 24 fps, 203 फ्रेम, 8.46 सेकंड। `output/qa/v058/classroom.png` के चार फ्रेम देखे। V0.5.7 की मूल MP4 से नई MP4 का SHA-256 समान मिला।

## V0.5.7: प्रगति (2026-12-28)

- [हिंदी टेक्स्ट का तरीका](../../STORY_JSON_GUIDE.md#hindi-text-input-v057) और उदाहरण [पहली बारिश](../../scripts/first-rain.txt) तथा [एक और तरीका](../../scripts/classroom.txt)। `python render.py scripts/first-rain.txt --output output/rain.mp4 --plan-only` से आवाज़ बनाए बिना संपादन योग्य `rain.story.json` और `rain.plan.json` मिलते हैं। सीधे MP4 के लिए `--plan-only` हटाएँ। संपादन के बाद JSON से render करें। सफल TXT render पर FFprobe के नतीजे `rain.qa.json` में मिलते हैं।
- स्थानीय नियम परिचय, वक्ता के नाम, सीधे उद्धृत संवाद, खाली पंक्ति और जगह के संकेतों से सीन बनाते हैं। रिग के अनुसार एक्शन, भाव, आवाज़, कैमरा और कुछ बाहरी मौसम चुने जाते हैं। नाम की भूमिका एक बार `सीमा (शिक्षिका)` की तरह बताई जा सकती है। अज्ञात वक्ता के लिए रिपोर्ट और draft बचते हैं। `--cast-file` से उपलब्ध चित्र चुनें। अप्रत्यक्ष संवाद, सर्वनाम, जटिल एक्शन और संदर्भ में लेखक की समीक्षा ज़रूरी है। नई ड्रॉइंग नहीं बनती।
- स्थानीय Kokoro हिंदी वीडियो `output/first-rain-local.mp4` (19.17 सेकंड, 460 फ्रेम) और `output/classroom-local.mp4` (8.46 सेकंड, 203 फ्रेम) 1280×720, 24 fps पर बने। क्रमशः छह और चार फ्रेम निकाले और देखे। चित्र `output/qa/v057/first-rain.png` और `output/qa/v057/classroom.png` में हैं। दोनों वीडियो के अंतिम story JSON नए प्लान से समान मिले।
- 109 लक्षित टेस्ट पास। `8791ec1` की 45 पुरानी कहानियों के preflight परिणाम, 178 golden frames, 64 उपलब्ध पात्रों और जानवरों के idle frames और 121 planned entries के status समान मिले। 330 movement और posture पोज़ तथा 146 सामान वाले पोज़ की QA पास हुई और हैश V0.5.6 की सहेजी हुई रिपोर्ट से मिले। GitHub workflow में TXT इनपुट जोड़ा। YAML और बदले हुए Bash चरणों की स्थानीय syntax जाँच पास हुई। GitHub Actions में regression tests, QA gates, डिफ़ॉल्ट JSON कहानी का Indic-TTS render और artifact upload पास हुए। वैकल्पिक Kokoro चरण नहीं चला। दोनों TXT नमूनों के अलग Indic-TTS और workflow_dispatch render बाकी हैं।

## V0.5.6: प्रगति (2026-12-28)

- [आज की पहली कमाई](../../scripts/camera-showcase.json) में बाज़ार का pan, तीन वक्ताओं के automatic close-up, group wide shot और रसोई में manual camera move हैं। [Story guide](../../STORY_JSON_GUIDE.md) में `camera.mode`, `camera.shots` और `transition` का तरीका दिया है। पुराना zoom और pan पहले जैसा है।
- ऑटो कैमरा अंतिम आवाज़ के समय और पात्र की स्थिति से चलता है। 1.35 सेकंड से छोटे जवाब, एक साथ बोलते पात्र और narration में wide shot रहता है। एक वक्ता और एक भाव के बीच 0.45 सेकंड तक के विराम में कैमरा स्थिर रहता है। कट सीधे बदलता है। Dissolve और wipe पिछले सीन के अंतिम स्थिर फ्रेम से शुरू होते हैं। नई टाइमिंग नहीं जोड़ते।
- स्थानीय Kokoro हिंदी नमूना `output/camera-showcase-local.mp4` 1280×720 पर 24 fps, 421 फ्रेम, 17.54 सेकंड। पहले 12 फ्रेम देखे, फिर दीपक के क्लोज़-अप के किनारे से अम्मा की बाँह हटाने के लिए उसकी जगह और ऊँचाई बदली। `reuse_preview` से दोबारा render करके 12 फ्रेम देखे। दोनों वीडियो के AAC हैश समान हैं। अंतिम चित्र `output/qa/v056/review.png` में हैं।
- 88 लक्षित टेस्ट पास। नई कहानी सहित 45 कहानियों का preflight साफ़। `6567cda` के 44 preflight परिणाम, 174 golden frames, 64 उपलब्ध पात्रों और जानवरों के idle frames और 121 planned entries के status पहले जैसे मिले। 330 movement और posture पोज़ तथा 146 सामान वाले पोज़ की QA पास हुई। हैश V0.5.5a की सहेजी हुई रिपोर्ट से मिले। GitHub Actions में regression tests, QA gates, डिफ़ॉल्ट कहानी का Indic-TTS render और artifact upload पास हुए। वैकल्पिक Kokoro चरण नहीं चला। कैमरा नमूने का अलग Indic-TTS render बाकी है।

## V0.5.5a: प्रगति (2026-12-27)

- उपयोगकर्ता का निर्णय है कि कहानियों में मुख्य और सहायक पात्रों की संख्या या पहचान तय नहीं होगी। [Story guide](../../STORY_JSON_GUIDE.md) के अनुसार हर कहानी की `cast` में भूमिका और उसके लिए उपलब्ध चित्र एक बार चुनें। सीन में `actors` छोड़ने पर वक्ता और संबोधित श्रोता अपने आप आते हैं। अपनी सूची देकर मूक पात्र भी जोड़ सकते हैं।
- संवाद में स्पष्ट `emotion` को प्राथमिकता मिलती है, फिर हिंदी के कुछ संकेत और फिर सीन का `mood`। बोलने की शैली, सुनते समय सिर हिलाना और चेहरे की प्रतिक्रिया रिग की क्षमता पर निर्भर हैं। `asset-preflight.json` के `cast` में हर संवाद का चुना भाव, चेहरे का भाव और `limited` मिलता है। व्यंग्य या जटिल संदर्भ में भाव खुद लिखना पड़ सकता है। नई कला अपने आप नहीं बनती। हिंदी गद्य से सीन और कास्ट चुनने का काम V0.5.7 में है।
- [परिवार](../../scripts/cast-family.json) में दादा, बहू (गाँव की महिला की उपलब्ध ड्रॉइंग) और नेहा हैं। [दरबार](../../scripts/cast-court.json) में किसान, राजा और मंत्री हैं। दोनों नमूनों के चार-चार फ्रेम देखे। राजा का चेहरा neutral ही रहता है, आवाज़ में surprised का संकेत लगा। स्थानीय Kokoro हिंदी वीडियो `output/cast-family-local.mp4` (13.58 सेकंड) और `output/cast-court-local.mp4` (9.50 सेकंड) 1280×720, 24 fps पर बने। फ्रेम और रिपोर्ट `output/qa/v055a/` में हैं।
- 81 लक्षित टेस्ट पास। नई कहानियों सहित 44 कहानियों का preflight साफ़। `ce88922` की पुरानी 42 कहानियों के preflight, 168 golden frames, 64 उपलब्ध पात्रों और जानवरों के idle frames और 121 planned entries के status समान मिले। दोनों standard rigs के 330 movement और posture पोज़ तथा 146 सामान वाले पोज़ की QA पास हुई और सभी फ्रेम हैश समान रहे। GitHub Actions में regression tests, सभी QA gates, डिफ़ॉल्ट कहानी का Indic-TTS render और artifact upload पास हुए। वैकल्पिक Kokoro चरण नहीं चला। दोनों नई कहानियों के अलग Indic-TTS render बाकी हैं।

## V0.5.5: प्रगति (2026-12-27)

- [पतंग किसकी है?](../../scripts/interaction-showcase.json) में पहले मोहन और दादी की आमने-सामने बातचीत है। दूसरे दृश्य में दादी बीच में हैं, बाईं ओर मीरा और दाईं ओर मोहन। [Story guide](../../STORY_JSON_GUIDE.md) में scene की `conversation` और संवाद के वैकल्पिक `addressed_to` का उदाहरण है।
- नज़र और प्रतिक्रिया का समय अंतिम ऑडियो से मिलता है। सुनने वाले वक्ता की ओर देखते हैं। संबोधित पात्र ही पर्याप्त लंबी लाइन के अंत में हल्का सिर हिलाता है। Standard चेहरे की नज़र दाएँ-बाएँ चलती है। अपने आप पूरा शरीर नहीं मुड़ता। मीरा जैसे `natural` village पात्र बात और सिर हिलाने के पुराने पोज़ लेते हैं, उनकी पुतलियाँ अलग नहीं चलतीं।
- स्थानीय Kokoro हिंदी नमूना `output/interaction-showcase-local.mp4` (1280×720, 24 fps, 379 फ्रेम, 15.79 सेकंड)। छह फ्रेम और दादी की आँखों के चार क्लोज़-अप देखे। चित्र `output/qa/v055/review.png` और `eyes.png` में हैं। इस कहानी का Indic-TTS render, पूरा test suite और GitHub CI बाकी हैं।
- 52 लक्षित टेस्ट पास। नई कहानी सहित 42 कहानियों का preflight साफ़। `1dec761` से पुरानी 41 कहानियों के preflight परिणाम, 164 golden frames, सभी 64 उपलब्ध पात्रों और जानवरों के idle frames और 121 planned entries के status समान। दोनों standard rigs के 330 movement और posture पोज़ और 146 सामान वाले पोज़ की QA पास हुई। सभी पोज़ के फ्रेम हैश समान रहे।

## V0.5.4b: प्रगति (2026-12-27)

- [CI run 52105374641](https://github.com/punitsinghthakur/indian-2d-cartoon-story-generator/actions/runs/52105374641) में dependencies इंस्टॉल होने से पहले इंजन चुनते समय NumPy का import विफल हुआ। अब delivery का import voice_plan के अंदर होता है। स्थानीय रूप से python -S से इंजन चयन जाँचा और regression test जोड़ा। सभी 23 voice और delivery टेस्ट पास हुए। स्थानीय रूप से पूरा suite और वीडियो render दोबारा नहीं चलाए। सुधार `1dec761` के बाद GitHub Actions में regression tests, सभी QA gates, Indic-TTS render और artifact upload पास हुए। वैकल्पिक Kokoro चरण नहीं चला।

- [कहानी](../../scripts/voice-showcase.json) में दादी और मोहन की दो दृश्यों में सात लाइनें हैं। `emotion` से पाँच भावों में गति, स्वर, ज़ोर और विराम बदलते हैं। `facial_animation` वाले किरदार के भाव और होंठ अंतिम आवाज़ के समय से चलते हैं। `pause_after`, `spoken_text`, `music` और `sfx_duck` के उदाहरण [Story guide](../../STORY_JSON_GUIDE.md) में हैं।
- पुरानी कहानियों का default Indic-TTS ही है। वैकल्पिक Kokoro के लिए अलग environment में `requirements-kokoro.txt` और `python -m cartoon.voice.kokoro` से एक बार setup करें। स्थानीय जाँच में `output/qa/v054b/k/Scripts/python.exe` का इस्तेमाल हुआ। दोनों मॉडल Git से बाहर `models/` में हैं। Windows पर TTS का सामान्य build C++ compiler के बिना नहीं हुआ। तुलना के लिए अलग Python 3.11 में मूल TTS 0.22.0 source और CPU dependencies इस्तेमाल हुए।
- एक ही लाइन “अरे, तुम यहाँ कैसे?” के लिए `output/hindi-comparison.wav` में पहले महिला फिर पुरुष की आवाज़ है। हर जोड़ी में पहले Indic-TTS और फिर Kokoro। एक स्थानीय CPU run में Indic-TTS का peak working set लगभग 1526 MiB, दो लाइनें 9.83 और 4.41 सेकंड में बनीं। Kokoro का peak लगभग 451 MiB, चार आवाज़ें 4.62–6.23 सेकंड प्रति लाइन। ये मॉडल लोड होने के बाद के आँकड़े हैं। दूसरे काम भी साथ चल रहे थे।
- `output/five-emotions.wav` में क्रम खुशी, डर, हैरानी, गुस्सा और दुख है। आवाज़ें सुनकर पाया कि विराम और स्वर बदलते हैं लेकिन डर और हैरानी का अंतर कभी-कभी हल्का है। ये ध्वनि पर लगाए गए बदलाव हैं। रिकॉर्ड की हुई आवाज़ की pitch या गति नहीं बदली जाती।

- Final samples में `output/voice-showcase-local.mp4` (Kokoro, 720p, 24 fps, 445 frames, 18.54 सेकंड, SFX) के 12 frames देखे। आवाज़ सुनी। उसी संवाद के `output/voice-dialogue.wav` और `output/voice-dialogue-indic.wav` सुने। Indic-TTS की अंतिम लाइन के शुरू में लगभग 60 ms का DC pulse मिला। उसे हटाकर दोबारा सुना और पहले 5 ms का peak 0.769 से 0.002 हुआ। Kokoro की दोबारा बनाई गई narration वीडियो की मूल narration से byte-दर-byte समान रही।
- 67 targeted tests पास। 41 scripts का preflight साफ़। 40 पुरानी scripts के preflight, 160 पुराने golden frames, 210 movement/posture poses, 146 prop poses और 64 तैयार किरदारों के idle frames समान। 121 planned entries की स्थिति अपरिवर्तित।
- Music का gain, speech ducking और mix 16-bit stereo test signal से जाँचे। Sound का ट्रैक और उसकी continuation file local save नहीं हो सके। असली background music के साथ सुनकर जाँच बाकी है। पूरा suite और इस branch का GitHub Actions run local पर नहीं चलाया।

## V0.5.4: प्रगति (2026-12-27)

- Branch `feature/v0.5.4-environment` को `feature/v0.5.3-facial` के `2a334d0` से बनाया। पुराने scenes में नया `environment` विकल्प अपने आप चालू नहीं होता।
- `cartoon/scene/environment.py` में सुबह, दोपहर, शाम और रात की रोशनी, स्थानीय दीपक की चमक, किरदार और सामान की दिशा के अनुसार पड़ती परछाई, हवा में हिलती आगे की शाखाएँ, कैमरे के साथ अलग गति, पास और दूर की बारिश व कोहरा, स्रोत से उठता धुआँ और पानी की लहरें। [Story guide](../../STORY_JSON_GUIDE.md) और [पाँच सीन का उदाहरण](../../scripts/environment-showcase.json) देखें।
- 46 targeted tests पास। सभी 40 stories का preflight साफ़। V0.5.3 के 39 preflight परिणाम, 156 golden frames, 210 movement/posture poses और 146 prop poses पहले जैसे। सभी 64 उपलब्ध किरदारों और जानवरों के पुराने idle frames समान और नए environment के साथ भी render हुए। 121 planned entries के status समान।
- Local video `output/environment-showcase-local.mp4` (20 सेकंड, 720p, 24 fps, Windows Speech) के 10 frames और घाट के पानी के चार close-ups देखे। `output/qa/v054/review.png` और `water.png`। पूरे test suite, CI gates और असली Indic-TTS का local run नहीं किया।
- सीमाएँ। मौजूदा background art पर परतें जुड़ती हैं। पानी की सीमा, धुएँ और दीपक की जगह JSON में देनी होती है। परछाई समतल ज़मीन मानती है और दीवार या फर्नीचर को नहीं पहचानती।

## V0.5.3: प्रगति (2026-12-27)

- [facial-showcase.json](../../scripts/facial-showcase.json) में दादी और मोहन का front और side संवाद है। Standard actor पर `"facial_animation": true` से `happy`, `angry`, `scared`, `sad`, `surprised` और `neutral` मिलते हैं। पुराने scenes का व्यवहार सुरक्षित रखने के लिए यह विकल्प default में बंद है।
- `cartoon/skeleton/facial.py` बंद पलक के चित्र से आँख की जगह पहचानता है। उसी से भौंहों का झुकाव और नज़र बदलती है। Beat पर 0.24 सेकंड का बदलाव होता है। सोते समय पलकें बंद रहती हैं। नए किरदार के लिए ज़रूरी layers [standard format](../STANDARD_CHARACTER_FORMAT.md) में हैं।
- `cartoon/voice/lipsync.py` में छोटी प/ब/म ध्वनियों पर होंठ बंद रहने का समय बढ़ाया है और धीमी आवाज़ के विराम में मुँह बंद रखा है। समय का अनुमान हिंदी पाठ और आवाज़ की तीव्रता से है। हर ध्वनि की सटीक पहचान नहीं होती। बोलने और चबाने के समय मुँह का चित्र उस क्रिया से तय होता है।
- Local जाँच में 38 targeted tests पास। नए showcase सहित 39 scripts का preflight साफ़। पुराने 38 scripts का preflight, 152 golden frames और 210 movement/posture poses पहले जैसे। `0252b21` से catalog की सभी 185 entries के status और 64 ready किरदारों/जानवरों के एक-एक idle frame की तुलना समान रही। 121 planned entries की art उपलब्ध नहीं है। सामान वाले 146 poses की QA पास और सभी hashes पहले जैसे।
- पहले sample में पलक के किनारे और डर या दुख में बोलते समय मुस्कान की समस्या मिली। पलक और होंठ सुधारे। डर, दुख और गुस्से में अब हर ध्वनि की अलग आकृति रहती है। दोनों किरदारों के front और side के 24 आकार देखे। अपनी art वाले नए किरदार में वैकल्पिक `mouth_*_frown.png` layers दे सकते हैं। इनके और मेल खाते मूल turnaround के बिना सामान्य मुँह का चित्र लगेगा।
- सुधरा हुआ sample `output/facial-showcase-v053-fix.mp4` (18 सेकंड, 720p, 24 fps, Windows Speech)। छह क्लोज़-अप पहले और बाद के एक ही समय पर मिलाए (`output/qa/v053/before-after.png` में बाएँ पहले, दाएँ बाद में)। छह और frames में दोनों views देखे। ऑडियो का SHA-256 समान। असली Indic-TTS, पूरा suite और सभी CI gates local पर नहीं चलाए।

## V0.5.2b: प्रगति (2026-12-25)

- **Story format:** standardized characters के लिए `prop_tracks` (side view)। State या तो `{"at","ground":{"x","y"}}` (ज़मीन या मेज़ पर सामान का नीचे का बीच) या `{"at","actor","hand"}`। `height` नहीं: सामान पहले मालिक के हाथ वाला आकार रखता है, छोटे character के हाथ में भी (size factor)।
- **उठाना/रखना:** `pick` beat पूरा झुका हो तब बदलाव। हाथ IK से सामान के grip बिंदु तक जाता है (नया `'point'` anchor)। झुकाव grip की ऊँचाई से; `legs` वाले characters ज़रूरत भर उकड़ूँ बैठते हैं (कूल्हे घुटनों से नीचे नहीं), साड़ी सिर्फ़ झुकती है।
- **देना:** दोनों का `give` beat; सामान दोनों के कंधों की दूरी और बाँह की लंबाई से तय बिंदु पर हाथ बदलता है। बाँह पकड़ी जगह से grip तक धीरे-धीरे जाती है, कहीं झटका नहीं।
- **Preflight:** हर बदलाव पर असली pose से हाथ और सामान का फ़ासला नापता है (सीमा max(3, .009 × frame height) px) और बताता है क्या बदलें: कहाँ खड़ा करें (`x`, या walk का `end_x`), सामान कहाँ रखें, साड़ी के लिए ज़मीन की जगह मेज़, किधर मुँह करें, beat की कौन सी window में बदलाव रखें; और format की गलतियाँ।
- **उकड़ूँ बैठने पर निकर का छेद:** गहरे झुकाव में चौड़ी निकर और पिंडली के बीच से background दिखता था (V0.5.1 के `pick` और बैठने में भी हल्का notch है)। सिर्फ़ नए reach poses में: जाँघ pelvis से मुड़कर निकलती है और नीचे rigid जाँघ/पिंडली के टुकड़े घुटने का खाली हिस्सा भरते हैं। पुराने poses नहीं बदले।
- **नए/बदले files:** `cartoon/skeleton/prop_handoff.py` (नया), `skeleton_motion.py`, `skeleton_rig.py`, `cartoon/story/choreography.py`, `cartoon/story/prop_tracks.py`, `cartoon/scene/render.py`, `cartoon/catalog/asset_registry.py`, showcase `scripts/prop-handoff-showcase.json` (`timing: fixed`, ताकि actions को पूरा समय मिले), tests `PropHandoff` (7), `STORY_JSON_GUIDE.md`, `docs/STANDARD_CHARACTER_FORMAT.md`, CHANGELOG।
- **जाँच:** V0.5.1 के 210 poses, V0.5.2a के 146 prop poses, 148 golden frames, 37 scripts का preflight: सब पहले जैसे (IDENTICAL)। Village `qa.prop_track_qa` pass (60 contacts)। Showcase preflight pass, पाँचों बदलाव 0.09 से 1.8 px (सीमा 4.86)। Video local SAPI आवाज़ से render (45 s), render के समय contact QA pass, frames देखे। पूरा test suite (215 tests): 214 pass; सिर्फ़ पुराना local fail `test_small_resampled_eye_refinement` (0.1378 < 0.14, Pillow/numpy versions, CI पर pass)। बाकी gates (जैसे `qa.skeleton_rig_qa`) GitHub Actions पर push के बाद।
- **सीमाएँ:** एक character के एक हाथ से दूसरे हाथ में देना, ज़मीन से ज़मीन, हाथ में घूमने वाला सामान, front view में देना: नहीं। साड़ी ज़मीन से नहीं उठा सकती (मेज़ चाहिए)। मेज़ पर रखी थाली की तस्वीर सीधी खड़ी दिखती है (asset ऐसा है)।

## Code layout सुधार (2026-12-24)

आपकी शिकायत: "code files proper manage nahi h"। आपने चुना: root की files को folders में बाँटना, अलग branch पर, V0.5.2b से पहले।

अभी की हालत: root में 61 Python files एक साथ (rigs, motion, voice, render और 16 QA gates मिले-जुले), 21 files `__file__` से रास्ते निकालती हैं, लगभग 440 import lines, CI (`.github/workflows/render.yml`) हर root file का नाम अलग से लिखता है।

- **जो बना (plan से थोड़ा अलग, ताकि files अपने असली काम के folder में रहें):** package `cartoon/` में:
  - `rigs/`: पुराने characters के layered rigs (rigging, village_*, stride, animal, rabbit, royal/expansion profiles, shoulder_profiles, horror_cast), animation, posture
  - `views/`: character_views, turnaround_art, view_faces, view_eyes, prepare_turnaround
  - `skeleton/`: standardized characters का सारा code: standard_character, auto_rig, skeleton_motion, skeleton_rig, seating, prop_grip
  - `story/`: choreography, pacing, natural_performance, walk_path, prop_tracks
  - `voice/`: voice, voice_batch, voice_settings, voice_styles, lipsync, prepare_indic
  - `scene/`: render का असली code, atmosphere, living_effects, sfx, vehicle_motion, ritual_prop_motion, reuse_preview
  - `catalog/`: asset_registry, character_packs
  - `paths.py`: `PROJECT_ROOT`; सब data रास्ते इसी से निकलते हैं (data folders root पर ही हैं)
  - `qa/` (root पर, package): सभी 16 gates, चलाना `python -m qa.<gate>`
  - root पर छोटा `render.py`: `python render.py scripts/<story>.json` पहले जैसा चलता है
- **Commands बदले:** gates `python -m qa.skeleton_rig_qa`; module commands `python -m cartoon.catalog.asset_registry preflight ...`, `python -m cartoon.voice.prepare_indic`। `tools/` और tests की commands वही हैं।
- **कैसे:** script (`git mv` + AST से 103 files में 416 import बदले); `__file__` वाले रास्ते `PROJECT_ROOT` से; `voice_batch` अब `python -m cartoon.voice.voice_batch` से चलता है; tests में `patch("render.X")` जैसे नाम नए रास्ते पर; CI paths (`cartoon/**`, `qa/**`, `render.py`) और commands; README, `docs/STANDARD_CHARACTER_FORMAT.md`, CHANGELOG।
- **जाँच (पुराने commit `e31ac3a` के worktree से तुलना, सब एक जैसे):** 148 golden frames, V0.5.1 के 210 poses, V0.5.2a के 146 prop poses, 37 scripts का preflight। पूरा test suite (29 files, 208 tests): 207 pass; `test_character_onboarding` का `test_small_resampled_eye_refinement` local पर fail (0.1378 < 0.14), पर पुराने commit पर भी बिल्कुल यही fail होता है: local Pillow/numpy versions का फ़र्क, CI पर pinned versions के साथ pass होता आया है। `python -m qa.skeleton_rig_qa` pass (2 असली, 3 synthetic characters)। Showcase `python render.py` से render: 882 frames और आवाज़ पुराने video से byte-दर-byte एक जैसे; frames देखे। `tools/` और `python -m cartoon.catalog.asset_registry` commands चलते हैं। बाकी gates GitHub Actions पर push के बाद चलेंगे।
- **नहीं हुआ:** कोई feature बदलाव, assets या JSON format बदलाव, `skeleton_rig.py` को तोड़ना।

## V0.5.2a: प्रगति (2026-12-24)

- **नए files:** `prop_grip.py` (grip data पढ़ना, जाँचना, story checks), `tools/grip_prop.py` (`estimate`, `approve`, `check`), `tools/make_props.py` (मोबाइल, गिलास, कड़ाही, कलछी के PNG), `assets/props/grips.json`, `scripts/prop-interaction-showcase.json`।
- **Approved grips:** `prop_steel_glass` (wrap, drink), `prop_mobile_phone` (wrap, phone), `prop_ladle` (wrap, stir), `prop_food_thali` (support, eat_from और serve), `prop_bucket_well`, `prop_old_lantern`, `prop_books_bag` (handle, carry)। सब सीधे (upright) रहते हैं।
- **`skeleton_rig.py`:** `held_prop()` (हथेली पर grip बिंदु, परत का slot, उँगलियाँ), `use_contact()` और `_reach()` में दोहराकर हल: `drink` में गिलास का किनारा होंठ पर, `phone` में फ़ोन का ऊपरी हिस्सा कान पर। `qa_prop()`, `qa_props()`, `hand_mask()`, `fingers()`। शरीर टूटने की जाँच props के बिना होती है।
- **`skeleton_motion.py`:** `_hold()` (पकड़ने की pose: wrap, support, handle), नई `drink` और `phone` (side only)। दोनों में हाथ बाँह की सीध में रहता है: बड़ा wrist turn हाथ की art को मोड़कर तोड़ देता था।
- **`auto_rig.py`:** `auto_rig/3`, capability `hold` (side, front)। दोनों characters फिर से rig और approve हुए।
- **Story:** `held_props` (`lead`/`other`/`both`); `choreography.held_props()` sprite को देता है; registry में `invalid_prop` preflight; render का पुराना village held-props block skeleton के लिए नहीं चलता।
- **जाँच:** V0.5.1 के 210 poses (हर action, बैठना, लेटना) pixel-दर-pixel वही (पुराने commit के worktree से तुलना); 144 golden frames वही; 36 पुराने scripts का preflight वही, नया showcase साफ़। सभी 7 grips की pose QA (खड़े और बैठे) में कोई समस्या नहीं। `tests/test_skeleton_rig.py` के सभी 35 tests pass (9 नए `PropInteraction`); `test_asset_registry`, `test_render`, `test_posture_tracks`, `test_pacing_animation`, `test_voice_styles` pass। `skeleton_rig_qa.py` gate pass: दोनों असली और तीनों synthetic characters पर 73-73 prop poses बिना समस्या। Local video `output/prop-interaction-showcase-local.mp4` (720p, 29.4 s, Windows placeholder आवाज़) के frames देखे, ठीक हैं।
- **एक गलती पकड़ी और ठीक की:** `prop_mobile_phone` master list की entry है, उसका `source` `gemini` ही रहना चाहिए (registry test 360 गिनता है); `tools/make_props.py` अब मौजूदा entry का source नहीं बदलता।
- **सीमाएँ:** सामान पूरे scene में एक हाथ में रहता है (उठाना/रखना/देना V0.5.2b में)। Back view में सामान नहीं। Phone पर बात करते समय पास वाली बाँह चेहरे के निचले हिस्से के आगे से गुज़रती है।

## V0.5.2 plan (2026-12-24)

आपके फ़ैसले (2026-12-24):
- **मोबाइल, गिलास, कढ़ाई, कलछी की art:** code से सादे cartoon style में PNG बनेंगे। बाद में आपकी art आए तो सिर्फ़ तस्वीर बदलकर दोबारा approve होगा, code नहीं।
- **Scope:** पकड़ना, ज़मीन/मेज़ से उठाना और रखना, और एक character से दूसरे को देना। तीनों V0.5.2 में।
- **Commit:** V0.5.1 का commit और push आप खुद करेंगे। उसके बाद V0.5.2 की branch `feature/v0.5.2-prop-interaction` उसी commit से बनेगी और काम शुरू होगा।
- **दो हिस्से (2026-12-24):** V0.5.2 दो हिस्सों में होगा, हर हिस्से के बाद video, report और आपकी मंजूरी।
  - **V0.5.2a:** हाथ में पकड़ना (grip data, `prop_grip` tool, code से बने props), हाथ का अपने-आप सही बैठना, सही परत (उँगलियाँ सामान के ऊपर), और सामान वाली actions: `eat` थाली से, `serve`, `cook` कलछी से, नई `drink` और `phone`।
  - **V0.5.2b:** ज़मीन/मेज़ से उठाना और रखना, और एक character से दूसरे को देना (सामान हवा में न तैरे)।


Roadmap: मोबाइल, प्लेट, गिलास, बर्तन और दूसरा सामान पकड़ना; हाथ का अपने-आप सही बैठना; शरीर और सामान की सही depth/layering।

- **Grip data, code नहीं:** हर पकड़ने लायक prop की grip जानकारी data में होगी, art के sha256 के साथ: पकड़ का बिंदु, पकड़ का प्रकार (`wrap` गिलास/मोबाइल/कलछी, `support` थाली/टोकरी नीचे से, `handle` बाल्टी/लालटेन/बस्ता लटकते हुए), character की ऊँचाई के हिसाब से आकार, और सीधा रहे (gravity) या हाथ के साथ घूमे।
  - `tools/grip_prop.py estimate|approve`: alpha से पकड़ का बिंदु अपने-आप निकालेगा, review तस्वीर (दोनों characters के हाथ में) बनाएगा; देखकर approve।
- **हाथ का अपने-आप सही बैठना:** V0.5.1 के hand socket (`pose['hands']`) पर prop का grip बिंदु रखा जाएगा, हाथ के कोण से घुमाया जाएगा और character के आकार से scale होगा। हर character और हर action पर अपने-आप।
- **Depth:** prop हाथ और शरीर के बीच सही परत में।
  - `wrap` पकड़ में उँगलियाँ prop के ऊपर दिखेंगी (arm part से हाथ वाला हिस्सा अलग परत में)।
  - Side view में पीछे वाले हाथ का सामान शरीर के सामने हो तो शरीर के ऊपर, नहीं तो पीछे।
- **Story JSON:** standard characters के लिए `held_props` (`hand`: `near`/`far`/`left`/`right`/`both`); beats में उठाना/रखना/देना (मौजूदा `prop_tracks` वाला एक-मालिक model, अब skeleton characters के लिए भी)।
- **Actions के साथ सामान:** `eat` (थाली), `serve` (थाली दोनों हाथ), `cook` (कलछी, कढ़ाई scene में), `give`/`pick` से सामान हाथ बदलता है। नई actions: `drink` (गिलास मुँह तक), `phone` (मोबाइल कान पर; side view)। चलते-बात करते सामान हाथ में रहता है।
- **QA:** हर frame में grip बिंदु हाथ पर (0 px drift); उठाते/रखते/देते समय सामान हवा में न तैरे; ज़मीन/मेज़ पर रखा सामान सतह पर टिके; गिलास/बाल्टी सीधे रहें; review तस्वीरें।
- **Regression:** बिना सामान वाले V0.5.1 poses के hashes न बदलें; पुराने village rig के `held_props`/`prop_tracks` और golden frames न बदलें।
- **Showcase:** रसोई में दादी कढ़ाई में कलछी चलाएँ, थाली मोहन को दें, मोहन बैठकर थाली से खाए, गिलास से पानी पिए; मोहन मोबाइल पर बात करे; बस्ता उठाकर चले।
- **Art की कमी:** मोबाइल, गिलास, कढ़ाई और कलछी की art project में नहीं है (`prop_mobile_phone` सिर्फ़ planned)। यह फ़ैसला आपसे पूछा गया है।

## V0.5.1 plan (2026-12-23 को मंज़ूर)

आपके फ़ैसले:
- **साड़ी (दादी) का बैठना:** साड़ी की art को mesh से मोड़कर कोशिश होगी। अच्छा न दिखा तो दादी के लिए sit बंद रहेगा और preflight साफ़ संदेश देगा।
- **पालथी (ज़मीन पर बैठना):** V0.5.1 में नहीं, बाद के version में।
- **खाना बनाना, खाना, परोसना:** V0.5.1 में सिर्फ़ हाथ की हरकत (mime)। असली बर्तन और थाली V0.5.2 में।

- **नई actions:** `run`, `sit` (कुर्सी या चारपाई पर), `sleep` (चारपाई पर लेटना), `namaste`, `point`, `pick`, `eat`, `cook`, `serve`, `give`।
  - ये सब standard characters की साझा library में होंगी।
  - Action पहले से चल रहे साझा movement code (`skeleton_motion.py`) में जुड़ेंगी।
- **कौन-सी action कहाँ चलेगी:** हर action के लिए दर्ज होगा कि वह किस view (side/front) और किस body type (पैर/साड़ी) पर काम करती है।
  - यह जानकारी rig की capabilities में जाएगी।
  - Preflight असमर्थित जोड़ी को साफ़ संदेश के साथ रोकेगा।
- **Story JSON:**
  - नया `posture` (`stand`, `sit`, `sleep`) जोड़ा जाएगा, ताकि बैठे-बैठे खाना या बात करना हो सके।
  - नया `seat` बताएगा कि character किस chair या charpai prop पर बैठेगा। उस prop की सीट की ऊँचाई data में दर्ज होगी।
- **Transitions:** एक action से दूसरी action पर joints लगभग 0.3–0.4 सेकंड में धीरे-धीरे बदलेंगे।
- **Props अभी नहीं:** `cook`, `eat`, `serve` और `pick` अभी सिर्फ़ शरीर की हरकत होंगी। बर्तन, थाली और चीज़ें पकड़ना V0.5.2 में आएगा।
  - V0.5.1 हाथ की पकड़ के बिंदु (hand sockets) तैयार रखेगा, ताकि V0.5.2 उन्हें इस्तेमाल कर सके।
- **जाँच:**
  - V0.5.0 की movements के 144 pose hashes बदलने नहीं चाहिए।
  - पुराने characters के golden frames बदलने नहीं चाहिए।
  - हर नई action की geometry QA होगी: सीट से संपर्क, नमस्ते में हाथ मिलें, खाते समय हाथ मुँह तक पहुँचे, पैर न फिसलें, जोड़ों पर दरार न हो।
  - नया showcase बनेगा और GitHub CI पर भी चलेगा।

## V0.5.1: प्रगति (2026-12-24)

सारे बदलाव branch `feature/v0.5.1-action-library` पर हैं, कुछ भी commit नहीं हुआ।

**हो चुका:**
- `skeleton_motion.py`: नई actions `run`, `pick`, `namaste`, `point`, `give`, `serve`, `cook`, `eat` और postures `stand`, `sit`, `sleep`। `views_for()`, `posture_views()`, `posture_allows()` बताते हैं कि क्या कहाँ चलता है।
  - `eat` और `pick` सिर्फ़ side view में। Front में मुँह तक हाथ ले जाने पर कोहनी बहुत मुड़ती है और बाँह का mesh टूटता था।
  - `run` सिर्फ़ पैरों वाले characters के लिए।
  - खाने की थाली की जगह बाँह की लंबाई के हिसाब से (`'reach'` anchor), ताकि हर character पहुँच सके।
  - Front `point`/`give` में बाँह उठाने पर कंधा थोड़ा अंदर खिसकता है (`FRONT_TUCK`), ताकि बगल में दरार न दिखे।
- `skeleton_rig.py`: `skin()` mesh, `_reach()` IK और wrist turn, hand sockets (`pose['hands']`, V0.5.2 के लिए), `_seated()` बैठना और लेटना (साड़ी भी), `trunk()` कमर का मुड़ना, लेटने के लिए चौड़ा canvas (`SLEEP_MARGIN`)। QA में reach, हाथ मिलना और seat gap की जाँच।
- `seating.py`: कुर्सी और चारपाई के नाप (art के sha256 के साथ), placement और preflight संदेश।
- `choreography.py`: posture timeline और transitions, seat पर x/y, खाते समय मुँह चलना, सोते समय आँखें बंद।
- `auto_rig.py` (`auto_rig/2`): capabilities में `action_views` और `postures`।
- `asset_registry.py`: preflight में `invalid_posture`; action सूची में `namaste`, `point`, `serve` जोड़े।
- `tools/rig_character.py`: review sheet में नई actions और बैठना/लेटना; नए generator से उसी art का rig दोबारा approve करने पर अपनी ही registry entry बदलती है।
- दोनों characters दोबारा rig और approve हुए (2026-12-24): QA में कोई problem नहीं (बच्चा 165 poses, दादी 149 poses)। Preview तस्वीर पहले जैसी।
- Showcase `scripts/action-library-showcase.json` (4 scenes), tests (`ActionLibrary` class), docs (`STORY_JSON_GUIDE.md`, `STANDARD_CHARACTER_FORMAT.md`, `CHANGELOG.md`), CI paths में `seating.py`।
- Regression: V0.5.0 के 144 pose hashes पहले जैसे; पुराने characters के 136 golden frames पहले जैसे; सभी 36 scripts का preflight साफ़, पुराने 34 में कोई बदलाव नहीं।
- Tests: `test_skeleton_rig.py` (नई `ActionLibrary` class सहित) और `test_asset_registry`, `test_render`, `test_posture_tracks`, `test_pacing_animation`, `test_voice_styles` pass। पूरा suite local पर नहीं चलाया (समय बचाने के लिए); वह GitHub Actions पर push के बाद चलेगा।
- बाद के सुधार: नीची seat पर जाँघ थोड़ी झुककर पैर ज़मीन पर रखती है (`SEATED_THIGH_SLOPE`); बहुत चौड़े घेरे वाली साड़ी बैठने पर सिमटती है ताकि कपड़ा seat के नीचे न जाए (`hem_back`, `DRAPE_CLEAR`); render की story जाँच (`choreography.ACTIONS`) में नई actions जोड़ीं।
- Showcase local render: `output/action-library-showcase-local.mp4` (720p, Windows की placeholder English आवाज़, 25.7 सेकंड; छोटी आवाज़ की वजह से scenes छोटे हुए)। Frames देखे: दौड़ना, नमस्ते, इशारा, झुककर उठाना, खाना बनाना, कुर्सी पर बैठकर खाना, चारपाई पर बैठना और लेटना ठीक दिखे।

- Renderer बदलने के बाद दोनों characters फिर rig और approve हुए। `skeleton_rig_qa.py` pass: दोनों असली characters और 3 synthetic (child, tall, sari), कोई problem नहीं। `test_skeleton_rig.py` के 26 tests pass।

**आगे करना है:**
1. आपकी मंजूरी। फिर आप commit और push करें; GitHub Actions पूरा suite और असली Hindi आवाज़ वाला render चलाएगा।
2. उसके बाद V0.5.2 (Prop Interaction) का plan।

नोट: review और hash जाँच की scripts scratchpad में हैं, जो मिट सकता है। Hash जाँच का तरीका: दोनों characters के लिए `auto_rig.build` और `sk.install` चलाएँ, फिर हर view में idle/walk/talk/gesture/nod के sprites कुछ phases, mouths और heights पर बनाकर उनके sha256 को V0.5.0 branch वाले hashes से मिलाएँ।

## अब तक लिए गए फ़ैसले (आपकी मंजूरी से)

1. **V0.4.23 का आधार:**
   - Local `main` को V0.4.23 (`04b3aee`) तक fast-forward किया गया।
   - V0.5.0 का काम local branch `feature/v0.5.0-auto-rig` पर है।
   - आपका निर्देश था "local pr hi edit kr do", इसलिए Claude खुद GitHub पर push या PR नहीं करता।
   - 2026-12-23 को आपने V0.5.0 का commit खुद GitHub पर push किया, ताकि GitHub Actions पर tests चल सकें।
   - Repo public है, इसलिए push हुआ code और art सबको दिखता है।
2. **Standard character format:** अलग-अलग parts वाला format। हर अंग की अलग PNG होगी और सब एक ही canvas पर अपनी जगह रहेंगी। पूरा विवरण [docs/STANDARD_CHARACTER_FORMAT.md](../STANDARD_CHARACTER_FORMAT.md) में है।
3. **Test characters:**
   - मौजूदा `char_kid_boy` और `char_grandmother` की art को एक बार parts में काटा गया।
   - इससे दो characters बने: `char_std_kid_boy` और `char_std_grandmother`।
   - कोई नई painting नहीं की गई।
4. **FFmpeg:** इस computer पर `winget` से install किया गया।

## V0.5.0: क्या बना

नई files:
- `standard_character.py`: format के नियम और जाँच।
- `auto_rig.py`: parts से joints, height, proportion, stride और layer order अपने-आप निकालता है। Code में किसी character का नाम नहीं है।
- `skeleton_motion.py`: साझा movements, यानी idle, walk, talk, gesture और nod।
- `skeleton_rig.py`: renderer। Lip-sync, पलक झपकना, डरा हुआ चेहरा और `walk_path` से अपने-आप view चुनना इसी में है।
- `tools/rig_character.py`: `rig` command draft बनाता है। `approve --reviewed` command registry में entry और `channel.config.json` में आवाज़ जोड़ता है।
- `tools/convert_to_standard.py` और `tools/standard_conversions/*.json`: मौजूदा art को parts में काटने के लिए।
- `tools/synthetic_character.py`: code से बने test characters, जिनके joints पहले से पता हैं।
- `skeleton_rig_qa.py`: CI gate।
- `tests/test_skeleton_rig.py`: 17 tests।
- `scripts/standard-rig-showcase.json`: sample कहानी।
- `assets/rig_characters/char_std_kid_boy/` और `char_std_grandmother/`: दोनों test characters।

बदली हुई files:
- Code: `asset_registry.py`, `choreography.py`, `render.py`।
- Data: `assetRegistry.json` (2 नई entries), `channel.config.json` (2 आवाज़ें)।
- Settings: `.github/workflows/render.yml`, `.gitignore`।
- Docs: `CHANGELOG.md`, `README.md`, `STORY_JSON_GUIDE.md`, `docs/NEW_CHARACTER_HINDI.md`।

## V0.5.0: क्या test हुआ

- **Unit tests:**
  - पूरे suite में 190 tests चले, 188 pass हुए।
  - `test_voice_styles` की failure ठीक कर दी गई है और दोबारा चलाने पर pass है।
  - `test_character_onboarding.test_small_resampled_eye_refinement` (0.1378 < 0.14) V0.4.23 में पहले से fail है। यह मेरे बदलाव से नहीं है।
- **पुराने characters (golden frames):** मौजूदा सभी 136 frames बदलाव से पहले और बाद में एक जैसे निकले।
- **Preflight:** सभी 34 पुरानी scripts का नतीजा पहले जैसा ही है।
- **Pose QA:** दोनों test characters के 48-48 poses जाँचे गए, जिनमें foot slip 0 रहा। Code से बने 3 test characters पर limb joints का error 4 px तक रहा।
- **Sample video:** `output/standard-rig-showcase-local.mp4` (24 सेकंड)।
  - Frames निकालकर खुद देखे गए: walking, gesture, nod, lip-sync, पलक और डर वाले हिस्से सही हैं।
  - इसमें आवाज़ local Windows (SAPI) की placeholder आवाज़ है। असली Hindi Indic-TTS आवाज़ GitHub Actions पर बनती है।
- **GitHub Actions (run `51288760112`, Linux, Python 3.11):**
  - 191 unit tests pass हुए। Local पर fail होने वाला onboarding test भी वहाँ pass हुआ।
  - सभी 17 QA gates pass हुए।
  - Default कहानी Indic-TTS आवाज़ के साथ render हुई: 1920×1080, 37 सेकंड। उसके frames देखे गए और पुराने सभी characters सही दिखे।
- **पहले run (`51286227141`) में 5 नए tests fail हुए थे:**
  - वजह: JSON files का hash line endings पर निर्भर था (Windows पर CRLF, Linux पर LF)।
  - Commit `456718e` में ठीक किया गया।
  - अब एक test CRLF और LF दोनों तरह की files पर यह जाँचता है।
- **Local QA gates:** `rig_qa`, `village_rig_qa`, `animal_rig_qa` और `skeleton_rig_qa` pass हुए। बाकी gates GitHub पर चले, क्योंकि उन्हें local पर दोहराना ज़रूरी नहीं था।

## V0.5.0 की सीमाएँ

- Auto-rig सिर्फ़ standard format (parts) पर काम करता है। किसी एक सपाट तस्वीर से पूरी तरह automatic rigging साबित नहीं हुई है (नियम 7)।
- दोनों test characters की back view नहीं है।
- बैठना, पकड़ना, देना, नमस्ते और props अभी नहीं हैं। ये V0.5.1 और V0.5.2 का काम है।
- दादी की front view में gesture करते समय बगल में छोटी खाली जगह दिखती है, क्योंकि पुरानी art में वह हिस्सा बना ही नहीं था।
- Kid की side walk में पीछे वाला हाथ कहीं-कहीं पीठ के पीछे से झाँकता है।
- Sample के scene 3 का "evening" रंग लगभग दिन जैसा दिखा। यह पुराना feature है और इसकी जाँच नहीं हुई।

## इस computer की ज़रूरी बातें

- Tests: `PYTHONUTF8=1 python -m unittest discover -s tests`। पूरा suite लगभग 12 मिनट लेता है।
  - एक file चलानी हो तो `-p "test_skeleton_rig.py"` दें। `tests` एक package नहीं है, इसलिए `python -m unittest tests.x` काम नहीं करता।
- `PYTHONUTF8=1` के बिना Windows console हिंदी या `→` वाली lines पर error देता है।
- FFmpeg: नई terminal में `ffmpeg` न मिले तो यह folder PATH में जोड़ें:
  `C:\Users\win\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin`
- Indic-TTS model local पर नहीं है, इसलिए असली Hindi आवाज़ वाला render GitHub Actions पर होता है।
- Local Python 3.13 है और CI में 3.11। Code 3.11 पर चलने लायक होना चाहिए।
- `python -m qa.village_rig_qa` अकेला लगभग 20 मिनट लेता है। (Code layout सुधार के बाद gates `qa/` में हैं; ऊपर के पुराने विवरणों में root file नाम उस समय के हैं।)

## नया standard character कैसे जोड़ें (छोटा सार)

1. `assets/rig_characters/<id>/` में `character.json` और `side/`, `front/` folders में parts रखें। नियम [docs/STANDARD_CHARACTER_FORMAT.md](../STANDARD_CHARACTER_FORMAT.md) में हैं।
2. `python tools/rig_character.py rig <id>` चलाएँ, फिर `review-skeleton.png` और `review-poses.png` खुद देखें।
3. सब सही हो तो `python tools/rig_character.py approve <id> --reviewed` चलाएँ।
4. Story JSON में `"asset": "<id>"` लिखें। कोई नया code नहीं चाहिए।
