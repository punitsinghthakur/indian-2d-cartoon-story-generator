# नया character कैसे जोड़ें

दोनों तरीकों में Python code बदलने की ज़रूरत नहीं है।

## तरीका 1: मौजूदा character को नया रूप देना (drawing नहीं चाहिए)

रंग, बाल, चमकती आँखें या भूत वाला रूप एक JSON file से बनता है। चलना और lip-sync अपने आप मिलते हैं।

`daadi-bhoot.json`:

```json
{"mono":[200,255,220],"eyes":[255,60,40],"spirit":{"alpha":0.75,"glow":[120,220,170]}}
```

```bash
python tools/add_character.py look char_daadi_bhoot --base char_grandmother --look daadi-bhoot.json --gender female
```

सिर्फ़ कपड़े या त्वचा का रंग बदलना हो तो `mono` की जगह `recolor` लिखें:

```json
{"recolor":[{"from":"cloth","to":[40,40,48],"ref":0.45},{"from":"skin","to":[170,185,170],"ref":0.98}]}
```

`from` में ये चल सकते हैं: `cloth`, `skin`, `gold`, `saffron`, `white`, `red`, `brown_hair`, `grey_hair`। `ref` उस रंग की मूल चमक है (0 से 1)।

## तरीका 2: बिल्कुल नई drawing

### 1. Image tool से एक sheet बनवाएँ

> Original Indian 2D cartoon character turnaround sheet, transparent background PNG. Three full-body views of the SAME character side by side with wide empty space between them: exact front view, exact right-facing side profile, exact back view. Same height, same clothes and colours, feet on one line, standing straight, arms hanging relaxed and slightly away from the body, mouth closed, eyes open. Clean dark outlines, flat soft shading, no text, no shadow, no props. Character: **[यहाँ character लिखें]**

ज़रूरी: background सच में transparent हो, क्रम front, side, back हो, और side view का मुँह दाईं ओर हो।

### 2. एक command में character तैयार करें

```bash
python tools/add_character.py onboard char_naya_naam sheet.png --gender female --voice-style samanya
```

Sheet की जगह ऐसा folder भी दे सकते हैं जिसमें `front.png`, `side.png`, `back.png` हों। Left-facing side image के लिए `--side-facing left` दें। Tool silhouette के आधार पर template चुनेगा (पाँच built-in rigs और पहले से approved custom packs), body points transfer करेगा और आसपास की image edges से eye/mouth alignment सुधारने की कोशिश करेगा। गलत template चुना हो तो `--template char_teacher_female` जैसा override दे सकते हैं। Input artwork नहीं बदलेगी।

### 3. Review और JSON correction

Tool इन files को `assets/character_packs/char_naya_naam/` में बनाएगा:

- `pack.json`: body/face/eye data और artwork hash
- `fit-report.json`: template ranking, eye/mouth patch-match scores (ये accuracy probability नहीं हैं)
- `review-points.png`: landmark overlay
- `review-poses.png`: चलना, lip shapes, blinking, डर और दोनों travel directions (technical checks pass होने पर)
- `onboarding-report.json`: hard QA status और errors

घेरे आँखों पर, गुलाबी outline मुँह पर और हरी outline बाँह पर होनी चाहिए। अगर कुछ गलत हो तो `corrections.json` में केवल बदलने वाले points दें, उदाहरण: `{"face":{"front":{"c":[90,105]}}}` (अपने artwork की coordinates इस्तेमाल करें)।

```bash
python tools/add_character.py adjust char_naya_naam corrections.json
```

Tool दुबारा QA और preview बनाएगा। Manual pack edits के बाद `check` चलाएँ। Failed draft को नए input से बनाने के लिए वही onboard command + `--overwrite` दें; approved pack कभी overwrite नहीं होगा।

### 4. Visual approval

```bash
python tools/add_character.py approve char_naya_naam --reviewed
```

Current overlay/poses देखने और सही होने पर ही command चलाएँ। यह फिर से QA चलाकर asset registry entry और `actor-example.json` बनाएगा। Voice style स्वतः इस्तेमाल होगी, लेकिन story override को प्राथमिकता मिलेगी। नया approved rig खुद आगे के templates में उपलब्ध होगा।

## तरीका 3: Standard layered character (V0.5.0)

अगर character के अंग अलग-अलग layers में बने हैं, तो उन्हें `assets/rig_characters/char_naya_naam/` में रखें। फिर ये दो commands चलाएँ:

```bash
python tools/rig_character.py rig char_naya_naam
python tools/rig_character.py approve char_naya_naam --reviewed
```

Joints, height, अनुपात और layer order अपने-आप निकलते हैं। Character बिना code के चलता, बोलता, हाथ हिलाता और सिर हिलाता है। Format और drawing के नियम: [STANDARD_CHARACTER_FORMAT.md](STANDARD_CHARACTER_FORMAT.md)।

## सीमाएँ

- अभी upright human shapes और पाँच compatible rig families के लिए automation है; चलना, lip-sync, पलकें, डर और idle समर्थित हैं।
- Image generation, सही anatomy की guarantee, बैठना, वस्तु पकड़ना, नए gesture/action या चार-पैर/उड़ने वाले जीवों की नई rig अपने आप नहीं बनती।
- Approval जानबूझकर manual रखा है। अलग artwork पर landmark adjustment लग सकता है, पर supported shapes में Python code edit जरूरी नहीं है।
