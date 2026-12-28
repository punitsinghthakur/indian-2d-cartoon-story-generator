# Standard layered character (V0.5.0, action library V0.5.1, props V0.5.2)

इस format में बना कोई भी नया character बिना Python code लिखे चलता, बोलता, हाथ हिलाता और सिर हिलाता है। Joints, height, अनुपात और layer order `cartoon/skeleton/auto_rig.py` parts से खुद निकालता है। सभी movements `cartoon/skeleton/skeleton_motion.py` में एक बार लिखे गए हैं और हर standard character उन्हें दोबारा इस्तेमाल करता है।

यह **एक सपाट तस्वीर से automatic rigging नहीं है।** Character को अलग-अलग parts (layers) में बनाना ज़रूरी है, जैसे Krita या Photoshop की layered file से export किया जाता है।

## Folder

```
assets/rig_characters/char_naya_naam/
  character.json
  side/   head.png torso.png pelvis.png upper_arm_near.png ... mouth_rest.png ...
  front/  head.png torso.png pelvis.png upper_arm_left.png ...
  back/   (वैकल्पिक) head.png torso.png ...
```

`character.json`:

```json
{
  "schema": "standard_character/1",
  "id": "char_naya_naam",
  "gender": "female",
  "body_type": "long_garment",
  "views": ["side", "front"],
  "description": "गाँव की दादी",
  "voice_style": "boodhi",
  "accessories": [{"name": "acc_gamcha", "view": "side", "parent": "torso", "above": "torso"}]
}
```

- `id` folder के नाम जैसा हो और `char_` से शुरू हो।
- `body_type`:
  - `legs`: पैंट, निकर, धोती जैसे कपड़े, जिनमें घुटने मुड़ते दिखते हैं।
  - `long_garment`: साड़ी या लंबा लहँगा। इनमें पैर कपड़े में छिपे रहते हैं और सिर्फ़ तलवे दिखते हैं।
- `views` में `side` और `front` ज़रूरी हैं। `back` वैकल्पिक है।
- `voice_style` और `accessories` वैकल्पिक हैं।

## हर view के parts

एक view के सभी PNG एक ही canvas size के हों: RGBA, transparent background। हर part अपनी सही जगह पर बना हो, ताकि सभी parts को एक के ऊपर एक रखने पर पूरा character बन जाए।

| | `legs` | `long_garment` |
|---|---|---|
| धड़ | `head`, `torso`, `pelvis` | `head`, `torso`, `skirt` |
| हर बाँह | `upper_arm_X`, `forearm_X`, `hand_X` | वही |
| हर पैर | `thigh_X`, `shin_X`, `foot_X` | `foot_X` |

X की जगह क्या लिखें:
- side view में `near` (कैमरे के पास वाला अंग) और `far` (पीछे वाला अंग)
- front और back view में `left` और `right`, यानी **तस्वीर का** बायाँ और दायाँ हिस्सा

चेहरा (सिर्फ़ side और front view में):
- **ज़रूरी:** `mouth_rest` (सामान्य मुँह), `mouth_closed`, `mouth_open`
- **वैकल्पिक:**
  - मुँह के आकार: `mouth_small`, `mouth_wide`, `mouth_spread` (ई), `mouth_round` (ऊ/ओ), `mouth_scared`
  - आँखें: `eyes_half`, `eyes_closed` (इनसे पलक झपकती है), `eyes_scared`
  - `mouth_cut`: सिर के जिस हिस्से को mouth sprite लगाने से पहले मिटाना है

Mouth और eye sprites भी पूरे canvas पर, सिर पर सही जगह बने हों।

## Drawing के नियम (rest pose)

1. **सीधा खड़ा pose:** बाँहें नीचे लटकी हों (45° से कम झुकी हों), टाँगें सीधी हों और दोनों पैर एक ही ज़मीन की रेखा पर हों। Side view में मुँह दाईं ओर हो।
2. **हर part एक ही टुकड़ा हो।** अगर कोई part टूटकर दो हिस्सों में बना है, तो tool उसे अस्वीकार कर देता है।
3. **जोड़ पर थोड़ा overlap हो:**
   - upper arm और forearm सिर्फ़ elbow के आसपास एक-दूसरे को ढकें। Forearm और hand भी इसी तरह wrist के आसपास ढकें। Thigh और shin पर यही नियम घुटने के लिए है।
   - बहुत ज़्यादा overlap (छोटे part का 60% से ज़्यादा) हो तो जोड़ का पता नहीं चलता।
   - Upper arm का ऊपरी सिरा गोल हो और torso के नीचे जाए।
   - Thigh का ऊपरी सिरा pelvis के नीचे जाए।
   - Head का निचला हिस्सा (गर्दन) torso पर हो।
4. **छिपा हुआ हिस्सा भी बनाएँ:** बाँह के पीछे का कपड़ा torso में और कंधे के नीचे की बगल पूरी बनाएँ। वरना हाथ हिलाने पर खाली जगह दिखेगी।
5. **एक ही scale:** सभी views में शरीर की ऊँचाई 6% के अंदर बराबर हो। Character कम से कम 240px ऊँचा हो।
6. बाएँ और दाएँ अंगों की लंबाई में 25% से ज़्यादा फ़र्क न हो।

## Commands

```bash
python tools/rig_character.py rig char_naya_naam
```

यह command ये files बनाती है:

| File | क्या है |
|---|---|
| `rig.json` (draft) | joints, ज़मीन की रेखा, ऊँचाई, अनुपात, layer order, कदम की लंबाई |
| `review-skeleton.png` | जोड़ों की जाँच के लिए तस्वीर |
| `review-poses.png` | सभी movements की जाँच के लिए तस्वीर |
| `qa-report.json` | QA का नतीजा |

QA हर view और हर movement को जाँचता है:
- जोड़ जुड़े रहें
- शरीर टुकड़ों में न बिखरे
- ज़मीन पर टिका पैर न फिसले
- (V0.5.1) हाथ अपने लक्ष्य तक पहुँचे: नमस्ते में दोनों हथेलियाँ मिलें, खाते समय हाथ मुँह तक जाए
- (V0.5.1) बैठने पर कूल्हा seat पर टिके, न हवा में रहे न seat में धँसे; लेटा हुआ शरीर पूरा दिखे

कोई नियम टूटा हो तो साफ़ संदेश आता है, जैसे "forearm_near and hand_near do not overlap at the wrist"।

दोनों review तस्वीरें खुद देखें। सब सही लगे, तभी approve करें:

```bash
python tools/rig_character.py approve char_naya_naam --reviewed
```

Approve होने पर:
- art दोबारा जाँची जाती है
- नए generator (जैसे `auto_rig/1` से `auto_rig/2`) से वही art दोबारा rig करके approve की जाए, तो registry में उसी character की entry बदल जाती है। किसी दूसरे asset की entry कभी नहीं बदलती।
- `preview.png` और `actor-example.json` बनते हैं
- `assetRegistry.json` में `renderer: skeleton_rig` वाली entry जुड़ती है
- `channel.config.json` के `characterVoices` में character की आवाज़ जुड़ती है: `voice_style` दिया हो तो वही, नहीं तो `samanya`। वहाँ पहले से कोई आवाज़ हो तो उसे नहीं बदला जाता।

हर part और `rig.json` का hash दर्ज होता है। Approval के बाद कोई part बदला गया तो वह character render नहीं होगा। ऐसे में फिर से `rig` चलाकर review करें।

## पुरानी art से standard character (V0.6.1b)

पहले से मौजूद turnaround art को नई painting के बिना parts में काटा जा सकता है:

```bash
python tools/convert_to_standard.py tools/standard_conversions/char_std_man.json
python tools/rig_character.py rig char_std_man
python tools/rig_character.py approve char_std_man --reviewed
```

Cutting guide (`tools/standard_conversions/<id>.json`) हर view के लिए बताता है कि कौन-सा part कहाँ से कटेगा:
- हर part के लिए `rows`/`cols` की पट्टी, `poly` (अंदर रखना) और `minus` (बाहर करना) polygons। बार-बार आने वाले polygons view की `polys` table में नाम से रखे जाते हैं।
- `from`: किस layer से काटना है: `repaired` (हाथ हटाकर भरा हुआ शरीर), `source` (मूल तस्वीर), `arm`, `leg` या `foot`।
- हाथ-पैर के parts `"limb": {"joints": [...], "piece": 0, "overlap": 7}` से जोड़ों के बीच काटे जाते हैं (`piece` 0 = ऊपर वाला टुकड़ा); `overlap` जोड़ पर दोनों टुकड़ों को थोड़ा ढकने देता है। एक जैसे joints view की `limbs` table में नाम से रखे जा सकते हैं।
- `fade: [y0, y1]` उन rows में part को धीरे-धीरे पारदर्शी करता है; `"copy": "<part>", "shade": 0.84` किसी part की थोड़ी गहरी copy बनाता है (दूर वाला हाथ या पैर)।
- V0.6.1b: view-level `repair`: काटने से पहले किसी layer पर बचे टुकड़े (जैसे कपड़े पर उँगलियों के सिरे) उसी art के pixels से भरे जाते हैं: `{"layers":["repaired"],"poly":[...],"mode":"v"}`। `mode`: `v` (ऊपर और नीचे के pixel के बीच blend), `left`/`right`/`above`/`below` (उस तरफ़ का pixel दोहराना), या `"from":"source"` (दूसरी layer से वही जगह copy)।
- V0.6.1b: part-level `drop`: `[{"hue":[70,160],"sat":[0.3,1]}]` उस रंग के pixels हटाता है, जैसे हाथ के polygon में आ गया घाघरे का हरा किनारा।

हर बदलाव के बाद `review-*.png` खुद देखें: कपड़े पर बचे टुकड़े, जोड़ पर दरार, और `qa-report.json` की `problems` सूची खाली होनी चाहिए।

## Story JSON में

```json
{"asset": "char_naya_naam", "id": "dadi", "x": 0.6, "y": 0.94, "height": 0.6,
 "character_view": "side", "facing": "left",
 "beats": [{"at": 0, "action": "idle"}, {"at": {"line": 1, "edge": "end"}, "action": "nod"}]}
```

- **Movements (V0.5.0):** `idle`, `walk`, `talk`, `gesture`, `nod`। Speech line के दौरान lip-sync अपने आप चलता है।
- **Action library (V0.5.1):** `namaste`, `point`, `give`, `serve`, `cook` (side और front), `eat`, `pick` (सिर्फ़ side), `run` (सिर्फ़ `legs` वाले characters, side और front)।
- **हाथ में सामान (V0.5.2, side और front, खड़े या बैठे):** `"held_props": [{"asset": "prop_steel_glass", "hand": "lead"}]`। `hand`: `lead` (side में पास वाला हाथ, front में दायाँ), `other`, या `both` (नीचे से पकड़ी थाली)। सामान का आकार, पकड़ का बिंदु, परत और उँगलियाँ grip data (`assets/props/grips.json`) से आती हैं। `drink` (गिलास होंठ तक) और `phone` (फ़ोन कान पर) सिर्फ़ side view में हैं।
- **उठाना, रखना, देना (V0.5.2b, सिर्फ़ side view):** scene के `prop_tracks` में सामान की जगह समय के साथ: `{"at":0,"ground":{"x","y"}}` (ज़मीन या मेज़ पर, नीचे का बीच) या `{"at":0.5,"actor":"<id>","hand":"lead"}`। उठाने/रखने के लिए `pick` beat, देने के लिए दोनों का `give` beat। हाथ अपने-आप पकड़ के बिंदु तक जाता है; `legs` वाले characters नीचे की चीज़ के लिए उकड़ूँ बैठते हैं, साड़ी सिर्फ़ झुकती है। Preflight बताता है कहाँ खड़ा करें या सामान कहाँ रखें। नियम `STORY_JSON_GUIDE.md` में; उदाहरण `scripts/prop-handoff-showcase.json`।
- **Posture (V0.5.1, सिर्फ़ side view):** `"posture": "sit"` या `"sleep"` और `"seat": "<prop id>"`। Seat के लिए scene के `props` में `prop_chair` या `prop_charpai` होना चाहिए, `"layer": "behind"` के साथ। Character seat के बिंदु पर खड़ा हो; सही `x`, `y` preflight बताता है। Beat में posture बदलने पर लगभग एक सेकंड में बैठना/लेटना/उठना होता है। साड़ी (`long_garment`) भी मोड़कर बैठती है।
- **Expression:** `neutral`, और अगर `eyes_scared` व `mouth_scared` बने हों तो `scared`।
- **`character_view`:** `side` (default), `front`, या `back` (सिर्फ़ तब, जब back art बना हो)।
  - `auto` चुनने पर `walk_path` की दिशा से view अपने-आप चुना जाता है। Back art न हो तो side view दिखता है।
- **चलना:** beats में `end_x` के साथ `walk`, या `walk_path`।

## rig.json की capabilities (`auto_rig/3`)

- `actions`: वे movements जो कम से कम एक view में बनती हैं।
- `action_views`: हर movement किन views में बनती है, जैसे `"eat": ["side"]`। Preflight इसी से रोकता है।
- `postures`: `stand`, `sit`, `sleep` किन views में बनते हैं।
- `hold` (V0.5.2): किन views में हाथ में सामान पकड़ा जा सकता है (`side`, `front`)। पुराने rig में यह नहीं होता; `rig` और `approve` दोबारा चलाएँ।

ये सब body type और मौजूद views से अपने-आप तय होते हैं, किसी character का नाम code में नहीं है।

## नया सामान पकड़ाना (V0.5.2)

किसी prop के लिए code नहीं लिखना पड़ता:

```
python tools/grip_prop.py estimate prop_steel_glass --grip wrap --uses drink
python tools/grip_prop.py approve prop_steel_glass --reviewed
python tools/grip_prop.py check
```

- `--grip`: `wrap` (उँगलियाँ चारों ओर: गिलास, फ़ोन, कलछी), `support` (हथेली नीचे: थाली), `handle` (मुट्ठी में हैंडल: बाल्टी, लालटेन, बस्ता)।
- `--uses`: `drink`, `phone`, `stir`, `eat_from`, `serve`, `carry`।
- `estimate` तस्वीर से पकड़ का बिंदु निकालता है, हर approved character के हाथ में सामान रखकर जाँचता है (सामान दिखे, हाथ उसे छुए, शरीर न टूटे) और `output/prop-grips/<prop>.png` बनाता है। तस्वीर देखकर `approve` करें। Prop की तस्वीर बदली तो grip की मंज़ूरी चली जाती है।
- नया character जुड़ने के बाद `check` सब approved grips को फिर जाँचता है।
- ज़रूरत हो तो: `--held-height` (शरीर की ऊँचाई का हिस्सा), `--at` (wrap: ऊपर से पकड़ की ऊँचाई), `--upright` / `--turns`, `--axis`।

## चेहरे की हरकत (V0.5.3)

Story के actor पर `"facial_animation": true` से यह सुविधा चालू होती है।
पुराने rig की मंज़ूरी और `rig.json` बदलने की ज़रूरत नहीं है। नए किरदार के लिए
सामान्य mouth layers के साथ `mouth_round`, `mouth_scared`, `eyes_half`,
`eyes_closed` और `eyes_scared` रखें। बंद पलक की layer में front पर दो
अलग हिस्से और side पर एक हिस्सा चाहिए। हर हिस्से की चौड़ाई और ऊँचाई
कम से कम 5 px हो। दोनों आँखों के बीच खाली कॉलम छोड़ें।

डर, दुख और गुस्से में बोलते समय होंठों के कोने नीचे रखने के लिए हर view में
वैकल्पिक `mouth_closed_frown.png`, `mouth_small_frown.png`, `mouth_open_frown.png`,
`mouth_wide_frown.png`, `mouth_spread_frown.png` और `mouth_round_frown.png`
दे सकते हैं। हर चित्र का canvas और स्थान उसी ध्वनि के सामान्य चित्र जैसा रखें।
इन्हें जोड़ने के बाद फिर से rig और review करें। किसी आकार की layer न मिलने पर
इंजन पहले मूल turnaround से मेल जाँचता है। दादी और मोहन की तरह माप उपलब्ध
हों तो उन्हीं से होंठ बनते हैं। अन्यथा उस ध्वनि का सामान्य चित्र लगता है।

Preflight इन layers और हिस्सों की गिनती जाँचता है। भौंहों और पुतलियों की
जगह का अनुमान बंद पलकों से लगता है। नई art की समीक्षा में बाल, चश्मा,
बिंदी और पलक के किनारे दोनों views में ज़रूर देखें। सिर के पीछे चेहरे
की कोई परत नहीं दिखती। [उदाहरण](../scripts/facial-showcase.json)।

## सीमाएँ (V0.5.0, V0.5.1, V0.5.2a)

- एक सपाट तस्वीर या अनजान drawing का पूरी तरह automatic rig नहीं बनता। Parts अलग बनाने ही होंगे।
- सामान पूरे scene में एक ही हाथ में रहता है। उठाना, रखना और एक character से दूसरे को देना V0.5.2b में आएगा।
- Back view में सामान नहीं पकड़ा जाता।
- बैठना और लेटना सिर्फ़ side view में हैं। Front view में बैठना उकड़ूँ बैठने जैसा दिखा, इसलिए बंद है। ज़मीन पर पालथी मारकर बैठना बाद के version में आएगा।
- Front view में `eat` नहीं है: मुँह तक हाथ ले जाने के लिए बाँह को छोटा (foreshortened) दिखाना पड़ता है, जो सपाट parts से अच्छा नहीं बनता।
- सोते समय `talk` नहीं चलता (idle रहता है)।
- Image generators सपाट तस्वीर देते हैं, इसलिए parts में काटना और छिपे हिस्से बनाना manual काम है।
- `char_std_kid_boy`, `char_std_grandmother`, और V0.6.1b में `char_std_man`, `char_std_woman`, `char_std_girl` पुरानी art को काटकर बनाए गए हैं (`tools/convert_to_standard.py`)। उनमें बगल और कंधे के नीचे का छिपा हिस्सा नहीं बना है, इसलिए front view में gesture के समय छोटी दरार दिख सकती है। उनका back view नहीं है।
- V0.6.1b bases: आदमी की धोती का पिछला किनारा side view में सीधा कटा दिखता है (पुरानी walk art जैसा)। औरत की पीठ और लड़की की कमर के पीछे की मरम्मत में हल्का धब्बा है, जो सिर्फ़ हाथ हिलने पर दिखता है। साड़ी और घाघरे वाले bases दौड़ते नहीं।
