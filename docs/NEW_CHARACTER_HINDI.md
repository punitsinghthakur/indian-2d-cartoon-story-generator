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

### 2. Draft बनाएँ

सबसे मिलता-जुलता character `--template` में दें: साड़ी के लिए `char_teacher_female` या `char_grandmother`, धोती-कुर्ते के लिए `char_father_village`, बच्ची के लिए `char_kid_girl`।

```bash
python tools/add_character.py draft char_naya_naam sheet.png --template char_teacher_female --gender female
```

### 3. Points देखें और सुधारें

`assets/character_packs/char_naya_naam/review-points.png` खोलें। घेरे आँखों पर, गुलाबी आकृति मुँह पर और हरी आकृति बाँह पर होनी चाहिए। जो हटी हो, उसके numbers `pack.json` में बदलें।

### 4. जाँचें और मंज़ूर करें

```bash
python tools/add_character.py check char_naya_naam
python tools/add_character.py approve char_naya_naam --reviewed
```

`check` के बाद `review-poses.png` ज़रूर देखें। मंज़ूरी के बाद character front, side और back में चल सकता है, बोल सकता है, पलक झपका सकता है और डर सकता है।

## अभी क्या नहीं होता

- नई drawing वाले character में हाथ के इशारे, बैठना और सामान पकड़ना नहीं है।
- चार पैर वाले या उड़ने वाले नए जीवों के लिए अलग rig बनाना पड़ता है।
- Tool points का अंदाज़ा लगाता है। अलग शरीर वाली drawing में सुधार करना पड़ेगा।
