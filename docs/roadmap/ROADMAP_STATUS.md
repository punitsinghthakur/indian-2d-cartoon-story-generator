# Roadmap की प्रगति: V0.4.23 से V0.6.0

अंतिम update: 2026-12-23

पूरा roadmap, नियम और हर version का तरीका [CARTOON_ROADMAP_PROMPT.md](CARTOON_ROADMAP_PROMPT.md) में है। वह file असली roadmap की हू-ब-हू copy है। उसका "अभी का काम" वाला हिस्सा V0.5.0 की शुरुआत के समय का है। अब आगे क्या करना है, यह इसी file से तय होगा।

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
| V0.5.0 | Universal Auto Rig Generator | काम और testing पूरी। Branch `feature/v0.5.0-auto-rig` पर commits `fc32e9c` और `456718e` (line ending fix) हैं। दोनों GitHub पर push हो चुके हैं। GitHub Actions run `51288760112` पूरी तरह pass हुआ (2026-12-23)। अंतिम report दी जा चुकी है। `main` में merge की मंजूरी बाकी। |
| V0.5.1 | Reusable Action Library | शुरू नहीं हुआ |
| V0.5.2 | Prop Interaction System | शुरू नहीं हुआ |
| V0.5.3 | Facial Animation Engine | शुरू नहीं हुआ |
| V0.5.4 | Background & Environment Engine | शुरू नहीं हुआ |
| V0.5.5 | Multi-character Interaction | शुरू नहीं हुआ |
| V0.5.6 | Camera & Scene Direction | शुरू नहीं हुआ |
| V0.5.7 | Automatic Script-to-Animation | शुरू नहीं हुआ |
| V0.5.8 | Testing & Performance | शुरू नहीं हुआ |
| V0.6.0 | Production-ready Release | शुरू नहीं हुआ |

## अगला कदम

1. V0.5.0 की report पर आपकी मंजूरी का इंतज़ार।
2. मंजूरी मिलने पर `feature/v0.5.0-auto-rig` को `main` में merge करना। Merge local होगा या GitHub PR से, यह आपसे पूछकर तय होगा।
3. वैकल्पिक: GitHub Actions पर showcase `standard-rig-showcase.json` को असली Indic-TTS आवाज़ के साथ render करना।
   - यह "Run workflow" से होगा।
   - Branch `feature/v0.5.0-auto-rig` और story `standard-rig-showcase.json` चुननी होगी।
4. फिर V0.5.1 के लिए नई branch बनाना:
   - पहले छोटा plan और जोखिम बताना;
   - फिर मंजूरी लेना।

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
- `village_rig_qa.py` अकेला लगभग 20 मिनट लेता है।

## नया standard character कैसे जोड़ें (छोटा सार)

1. `assets/rig_characters/<id>/` में `character.json` और `side/`, `front/` folders में parts रखें। नियम [docs/STANDARD_CHARACTER_FORMAT.md](../STANDARD_CHARACTER_FORMAT.md) में हैं।
2. `python tools/rig_character.py rig <id>` चलाएँ, फिर `review-skeleton.png` और `review-poses.png` खुद देखें।
3. सब सही हो तो `python tools/rig_character.py approve <id> --reviewed` चलाएँ।
4. Story JSON में `"asset": "<id>"` लिखें। कोई नया code नहीं चाहिए।
