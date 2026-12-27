# Indian 2D Cartoon Generator: V0.4.23 से V0.6.0 अपग्रेड

तुम मेरे मौजूदा "Indian 2D Cartoon Generator" प्रोजेक्ट पर काम कर रहे हो। यह 2D puppet-style animation प्रोजेक्ट है और अभी V0.4.23 पर है। नया प्रोजेक्ट मत बनाओ, इसी को आगे बढ़ाओ। मुझसे हिंदी में बात करो; code, commits और file names English में रखो।

## लक्ष्य

Animation engine एक बार तैयार हो जाए, तो नई कहानी या नया character जोड़ने के लिए बार-बार coding न करनी पड़े।

अंतिम नतीजा: Hindi story script दो और तैयार animated MP4 मिले, बिना 3D मॉडल और बिना किसी paid AI API के।

## मौजूदा स्थिति

यह सूची पुरानी चर्चा से है। काम शुरू करने से पहले इसे असली code से मिलाओ और फर्क हो तो बताओ।

| फीचर | स्थिति |
|---|---|
| Character walking | उपलब्ध |
| Talking और lip-sync | उपलब्ध |
| Multiple characters | उपलब्ध |
| बारिश और रात के दृश्य | उपलब्ध |
| Hand movements | सुधार चाहिए |
| बैठना, खाना, खाना बनाना | विस्तार चाहिए |
| सामान पकड़ना और इस्तेमाल करना | सुधार चाहिए |
| Detailed backgrounds और props | सुधार चाहिए |
| Universal Auto Rig Generator | पेंडिंग |

## Development Rules (हर version पर लागू)

1. किसी पुराने working feature को खराब नहीं करना है। V0.4.23 को सुरक्षित रखो।
2. हर major upgrade के लिए अलग Git branch बनाओ।
3. सभी मौजूदा characters पर regression testing करो।
4. हर upgrade के बाद sample video render करो और frames निकालकर खुद देखो कि नतीजा सही है।
5. Runtime पर कोई paid API नहीं।
6. Token बचाने के लिए केवल संबंधित code और targeted tests पर काम करो, लेकिन quality कम करके नहीं।
7. किसी भी arbitrary character image की पूरी तरह automatic rigging को पहले prototype से verify करो। उससे पहले इसे काम करने वाला feature मत बताओ।
8. जो test या render नहीं किया, उसे "हो गया" मत कहो। जो काम नहीं कर रहा, साफ बताओ।

## Roadmap

| Version | Upgrade | प्राथमिकता |
|---|---|---|
| V0.5.0 | Universal Auto Rig Generator | सबसे जरूरी |
| V0.5.1 | Reusable Movement & Pose Library | सबसे जरूरी |
| V0.5.2 | Advanced Prop Interaction | सबसे जरूरी |
| V0.5.3 | Facial Expressions & Lip-sync | High |
| V0.5.4 | Background & Environment Engine | High |
| V0.5.4b | Advanced Voice Engine | High |
| V0.5.5 | Multi-character Interaction | High |
| V0.5.6 | Advanced Camera & Scene Direction | High |
| V0.5.7 | Automatic Script-to-Animation | High |
| V0.5.8 | Testing & Performance Optimization | High |
| V0.6.0 | Production-ready Release | Final |

Testing के आधार पर version या feature का क्रम बदल सकता है। बदलना हो तो पहले कारण बताकर मुझसे पूछो।

### Phase 1: Character & Animation Engine

**V0.5.0 Universal Auto Rig Generator**
- Automatic body-part identification और joint mapping
- Height, proportion, pivot और layer alignment
- Compatible नए characters पर पुराने animations का reuse
- **Acceptance test:** एक नया standardized character जोड़ने पर, उसके लिए अलग animation code लिखे बिना, existing movements सफलतापूर्वक चलें।

**V0.5.1 Reusable Action Library**
- चलना, दौड़ना, बैठना, उठना और सोना
- नमस्ते, इशारा करना, खाना बनाना, खाना परोसना, खाना और सामान उठाना
- Actions के बीच smooth transitions
- सभी compatible characters यही library इस्तेमाल करें

**V0.5.2 Prop Interaction System**
- मोबाइल, प्लेट, गिलास, बर्तन और अन्य सामान पकड़ना
- Automatic hand alignment
- Body और objects की सही depth एवं layering

**V0.5.3 Facial Animation Engine**
- बेहतर Hindi lip-sync
- खुशी, गुस्सा, डर, दुख और आश्चर्य
- Automatic blinking और eye movement

### Phase 2: Visual Quality

- **V0.5.4:** Detailed backgrounds, shadows, lighting, बारिश, धुआँ, पानी
- **V0.5.4b Advanced Voice Engine** (2026-12-27 को roadmap में जोड़ने की मंज़ूरी)
  - पहली प्राथमिकता रोज़मर्रा की सहज बोलचाल वाली हिंदी है। कोई खास क्षेत्रीय उच्चारण या “native Hindi” का लेबल ज़रूरी नहीं है। संवाद सुनकर लगे कि किरदार आपस में बात कर रहे हैं। किताबी भाषा और पाठ पढ़ने जैसे एकसार लहजे से बचें।
  - एक ही लाइन “अरे, तुम यहाँ कैसे?” को खुशी, डर और हैरानी में सुनकर तुलना करें। शब्दों पर ज़ोर, आवाज़ का उतार-चढ़ाव और ठहराव भाव के हिसाब से स्वाभाविक लगने चाहिए।
  - मौजूदा Indic-TTS की तुलना मुफ़्त, open-source विकल्पों से करें। एक ही हिंदी संवाद सुनकर उच्चारण, स्वाभाविकता और भाव जाँचें। CPU पर समय और मेमोरी भी मापें। Prototype के बाद ही इंजन चुनें। Runtime पर कोई paid API नहीं।
  - मौजूदा voice profiles और styles को आगे बढ़ाएँ। बच्चे, बुज़ुर्ग, महिला और पुरुष पात्रों की अपनी अलग आवाज़ हो और हर दृश्य में उसकी पहचान बनी रहे।
  - खुशी, गुस्सा, डर, दुख और आश्चर्य के अनुसार बोलने का लहजा, गति और विराम बदलें। आवाज़, चेहरे के भाव और होंठों का तालमेल बनाए रखें।
  - संवाद के दौरान SFX की आवाज़ पहले से अपने आप कम होती है। इस सुविधा को बेहतर करें और background music तक बढ़ाएँ। संवाद खत्म होने पर स्तर धीरे से वापस आए।
  - Story JSON से आवाज़ और भाव चुन सकें। नए किरदार या कहानी के लिए नया code न लिखना पड़े।
  - **स्वीकृति जाँच** में एक ही संवाद के पुराने और नए audio samples सुनें। कई दृश्यों वाले वीडियो में किरदार की आवाज़, भाव, विराम, lip-sync और संगीत व SFX के बीच संवाद की स्पष्टता जाँचें।
- **V0.5.5:** Character-to-character interaction, group conversation, eye contact
- **V0.5.6:** Camera zoom, pan, close-up, wide shots और cinematic transitions

### Phase 3: Complete Automation

**V0.5.7 Automatic Script-to-Animation** का pipeline:

```
Hindi Story Script
  → Automatic Scene Planning
  → Character, Background & Action Selection
  → Voice, Lip-sync & Animation
  → Automatic Quality Validation
  → Final Animated MP4
```

**V0.5.8 Testing & Performance Optimization:** पूरे pipeline की regression testing, और render की गति व memory को मापकर सुधारना।

**V0.6.0 Production-ready Release:** एक नई Hindi कहानी, बिना नया code लिखे, script से final MP4 तक पूरी बने।

## हर version का तरीका

1. संबंधित code पढ़ो और छोटा plan बताओ।
2. नई branch बनाकर implement करो।
3. Targeted tests और सभी characters पर regression tests चलाओ।
4. Sample video render करके frames जाँचो।
5. छोटी report दो: क्या बदला, क्या test हुआ, sample video कहाँ है, क्या कमी बाकी है।
6. रुको। मेरी मंजूरी के बाद ही merge करो और अगला version शुरू करो।

## अभी का काम

केवल **V0.5.0** पर काम करो:

1. Project structure, मौजूदा rig format और animation code पढ़ो। अभी कुछ मत बदलो।
2. ऊपर की "मौजूदा स्थिति" को code से मिलाओ।
3. बताओ कि "standardized character" का format क्या होगा: कौन-से body parts, layers, नाम और pose चाहिए।
4. V0.5.0 का plan और जोखिम बताओ, फिर मेरी मंजूरी का इंतज़ार करो।
