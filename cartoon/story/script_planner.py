"""Local Hindi text to editable story JSON. No synthesis or downloads during planning."""
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from cartoon.catalog.asset_registry import write_json
from cartoon.story.cast import infer
from cartoon.story import scene_interactions


RULES = json.loads(Path(__file__).with_name("hindi_roles.json").read_text(encoding="utf-8"))
ROLES = {key: (asset, style) for names, asset, style in RULES["characters"]
         for key in names.split("|")}
NAME_HINTS = {name: role for role, names in RULES["name_hints"].items() for name in names}
HINDI_NAME = re.compile(r"[अ-हक़-य़][\u0900-\u0963]*(?: [अ-हक़-य़][\u0900-\u0963]*)?")
FAMILY = re.compile(r"(?<!\S)(पति|पत्नी|सास|बहू|भाई|बहन|दोस्त) ([^\s।,!?]+) "
                    r"(?=और |के साथ|से |को |ने )")
NARRATORS = {"कथावाचक", "वाचक", "वर्णन", "narrator"}
LABEL = re.compile(r"^([^:：।!?“”\[\]]{1,48})[:：]\s*(.*)$")
NAMED = re.compile(r"^([^:：()]+?)\s*\(([^()]+)\)\s*[:：](.*)$")
INTRO = re.compile(r"(?<!\S)([^\s।,!?]+) नाम (?:का|की) (?:एक )?([^\s।,!?]+)")
NAME_IS = re.compile(r"(?<!\S)([^\s।,!?]+) का नाम ([^\s।,!?]+) (?:था|थी|है)(?=[\s।,!?]|$)")
_WORD = r'[^\s।!?“”"‘’,:ः.]+'
_TAG = (rf'(?P<who>{_WORD})\s+(?:ने\s+)?(?:(?P<listener>(?!(?:धीरे|ज़ोर|जोर|ज़ोर)\s){_WORD})\s+से\s+)?'
        r'(?:(?:मुस्कुराकर|हँसकर|धीरे से|ज़ोर से|जोर से|ज़ोर से|खुश होकर|घबराकर|मुस्कुराते हुए)\s+)?'
        r'(?:कहा|पूछा|बोला|बोली|चिल्लाया|चिल्लाई|जवाब दिया|आवाज़ दी)')
_BEFORE = re.compile(r'(?<!\S)' + _TAG + r'\s*[,ः:—-]?\s*$')
_AFTER = re.compile(r'\s*[,—-]?\s*' + _TAG + r'(?=\s*[।!?.]|$)')
_DIRECT = re.compile(r'^' + _TAG + r'\s*[,ः:]\s*(?P<speech>.+)$')
_QUOTE = re.compile(r'“([^”]+)”|"([^"]+)"|‘([^’]+)’')


def words(text):
    return re.findall(r"[^\s।,!?“”\".():;]+", text)


def _place(text, rules):
    """(word, background) of the first rule whose word or phrase the text has."""
    tokens = [_nfc(w) for w in words(text)]
    found, line = set(tokens), " " + " ".join(tokens) + " "
    for names, asset in rules:
        for name in _nfc(names).split("|"):
            if name in found or (" " in name and f" {name} " in line):
                return name, asset
    return None


def location(text):
    # In a journey the destination, not the order of the location table,
    # determines the new set. Keep the normal rules for non-travel prose.
    if " से " in text and re.search(r"(?:लौट|पहुँच|पहुंच|गए|गया|गई|चले|चली|आए|आई|आया)", text):
        source, _, destination = text.rpartition(" से ")
        if _place(source, RULES["locations"]):
            target = _place(destination, RULES["locations"])
            if target:
                return target[1]
    hit = _place(text, RULES["locations"])
    return hit[1] if hit else None


def missing_place(text):
    """V0.6.2: a place the story names whose background has no art yet:
    (word, planned background id), or None."""
    return _place(text, RULES["missing_locations"])


def sentences(text):
    for sentence in re.split(r"(?<=[।!?])(?![।!?])\s*|(?<=\.)\s+", text):
        parts = sentence.split()
        for i in range(0, len(parts), 45):
            yield " ".join(parts[i:i+45])


def lines(text, warnings):
    """Read labels and dialogue tags on either side of a quotation."""
    label = LABEL.match(text)
    if label and not _BEFORE.search(label[1]):
        name, speech = (s.strip() for s in label.groups())
        if not name or not speech:
            raise ValueError(f"Missing speaker or dialogue in {text!r}")
        yield ("narrator" if name in NARRATORS else name), speech.strip('“”"')
        return
    def narration(fragment):
        if any(q in fragment for q in '“”"‘’'):
            warnings.append(f"Unattributed quote kept as narration: {fragment[:70]}")
        for part in sentences(fragment):
            direct = _DIRECT.match(part)
            if direct and not _QUOTE.search(part) and not direct["speech"].startswith("कि "):
                if direct["listener"]:
                    yield "narrator", part[:direct.start("speech")].rstrip(" ,ः:")+"।"
                yield direct["who"], direct["speech"]
            else:
                yield "narrator", part

    pos = 0
    for quote in _QUOTE.finditer(text):
        before = text[pos:quote.start()].strip()
        tag = _BEFORE.search(before)
        after = None if tag else _AFTER.match(text, quote.end())
        tag = tag or after
        if not tag or tag["who"] in {"से", "ने", "कर", "हुए", "और", "फिर"}:
            continue
        prefix = before if after else before[:tag.start()].rstrip()
        if not after and (tag["listener"] or (prefix and prefix[-1] not in "।!?.")):
            prefix = before.rstrip(" ,ः:—-")+"।"
        yield from narration(prefix)
        yield tag["who"], next(s for s in quote.groups() if s).strip().rstrip(",")
        if after and tag["listener"]:
            yield "narrator", after[0].lstrip(" ,—-")+"।"
        pos = after.end() if after else quote.end()
        while pos < len(text) and text[pos] in "।, ":
            pos += 1
    yield from narration(text[pos:].strip())


def _sections(text, warnings, bindings, aliases):
    """Paragraphs, explicit locations and location changes define scene boundaries."""
    background = None
    group = []
    duration = 0
    subject = None
    def known(token):
        if token in bindings or token in ROLES or token in NAME_HINTS:
            return aliases.get(token, token)
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw or (raw.startswith("[") and raw.endswith("]")):
            if group:
                yield background, group
                group, duration = [], 0
            if raw:
                subject = None
                hint = raw[1:-1].strip()
                background = hint if hint.startswith("bg_") else location(hint)
                gap = None if background else missing_place(hint)
                if gap:
                    warnings.append(f"No background yet for {hint!r} ({gap[1]} is planned), using village day")
                elif not background:
                    warnings.append(f"Unknown location {hint!r}, using village day")
            continue
        for who, speech in lines(raw, warnings):
            if not speech:
                raise ValueError("Empty dialogue")
            if who in _PRONOUN:
                if subject:
                    who = subject
                else:
                    warnings.append(f"Unclear speaker {who!r}, keeping dialogue as narration: {speech[:60]}")
                    who = "narrator"
            if who == "narrator":
                tokens = words(speech)
                people = {person for w in tokens if (person := known(w))}
                if people:
                    subject = _subject(speech, known) if len(people) == 1 else None
                elif "दोनों" in tokens:
                    subject = None
            else:
                subject = aliases.get(who, who)
            place = scene_interactions.location_hint(speech, location(speech)) if who == "narrator" else None
            # "रात में" alone is a time cue, not a move from an explicit
            # forest to the village. Keep a verified interaction's night plate.
            if place == "bg_village_night" and background in RULES["night_locations"]:
                mapped = RULES["night_locations"][background]
                kinds = scene_interactions.requested(speech)
                other_places = [rule for rule in RULES["locations"] if rule[1] != "bg_village_night"]
                if (len(kinds) == 1 and mapped in scene_interactions.PROFILES[kinds[0]]
                        and not _place(speech, other_places) and not missing_place(speech)):
                    place = mapped
            gap = missing_place(speech) if who == "narrator" and not place else None
            if gap:
                warnings.append(f"No background yet for {gap[0]!r} ({gap[1]} is planned), keeping the scene's place")
            seconds = max(2, len(speech.split())*.55+.8)
            if seconds > 110:
                raise ValueError("Split long dialogue into shorter lines")
            if group and ((place and place != background) or duration+seconds > 110):
                yield background, group
                group, duration = [], 0
            background = place or background
            group.append((who, speech, seconds))
            duration += seconds
    if group:
        yield background, group


def _choose(name, overrides, registry, warnings):
    if name in overrides:
        spec = overrides[name]
        if isinstance(spec, str):
            return {"asset": spec}
        if not isinstance(spec, dict) or not isinstance(spec.get("asset"), str):
            raise ValueError(f"Expected an asset or cast definition for {name}")
        return dict(spec)
    if name in ROLES:
        asset, style = ROLES[name]
        return {"asset": asset, "voice_style": style}
    if name.startswith("char_") or registry.resolve(name):
        return {"asset": name}
    warnings.append(f"Unknown speaker {name!r}. Assign a character with --cast-file")
    return {"asset": "unassigned_" + name}


def _named_roles(text, overrides):
    """Resolve explicit labels and unambiguous introductions before staging."""
    definitions, raw_lines = {}, []
    def bind(name, role):
        if role not in ROLES or not name or name in NARRATORS:
            raise ValueError(f"Invalid role label {name} ({role}). Use --cast-file for custom roles")
        if name in definitions and definitions[name] != role:
            raise ValueError(f"Conflicting roles for {name}")
        definitions[name] = role

    for raw in text.splitlines():
        match = NAMED.match(raw.strip())
        if match:
            name, role, speech = (part.strip() for part in match.groups())
            bind(name, role)
            raw = f"{name}: {speech}"
        elif not LABEL.match(raw.strip()):
            for name, role in INTRO.findall(raw):
                if role in ROLES:
                    bind(name, role)
            for role, name in NAME_IS.findall(raw):
                if role in ROLES:
                    bind(name, role)
        raw_lines.append(raw)
    bindings = {}
    for name, role in definitions.items():
        asset, style = ROLES[role]
        bindings[name] = {"asset": asset, "voice_style": style}
    # A role noun can stand in for a name only if it identifies one person.
    aliases = {}
    for name, role in definitions.items():
        if role not in overrides and role not in definitions:
            aliases[role] = name if role not in aliases else role
    return "\n".join(raw_lines), {**bindings, **overrides}, aliases


def _mentions(phrase, overrides, aliases):
    # Keep the spoken text intact. Omit the role noun of a named introduction
    # from the cast list so two named pupils do not create a third pupil.
    phrase = INTRO.sub(lambda m: m[1] if m[2] in ROLES else m[0], phrase)
    phrase = NAME_IS.sub(lambda m: m[2] if m[1] in ROLES else m[0], phrase)
    return [aliases.get(w, w) for w in words(phrase) if w in overrides or w in ROLES]


def _estimate_roles(groups, registry, bindings, aliases, warnings):
    dialogue = {}
    relations = {}
    speakers = {who for _, group in groups for who, _, _ in group if who != "narrator"}
    for _, group in groups:
        for who, phrase, _ in group:
            if who != "narrator":
                dialogue.setdefault(aliases.get(who, who), []).append(phrase)
                continue
            # A known name needs a subject cue. Avoid casting common nouns
            # such as पूजा or दीपक just because they occur in the text.
            tokens = words(phrase)
            tag = _BEFORE.search(phrase.rstrip("।"))
            if tag and tag["listener"] and tag["listener"] not in _PRONOUN | {"उस", "मुझ", "उन", "तुम"}:
                dialogue.setdefault(tag["listener"], [])
            for i, word in enumerate(tokens[:-1]):
                if word in NAME_HINTS and tokens[i+1] in ("ने", "अपने", "अपनी", "आया", "आई", "बोली", "बोला"):
                    dialogue.setdefault(word, [])
                if (i+2 < len(tokens) and tokens[i+1] == "और"
                        and word in NAME_HINTS and tokens[i+2] in NAME_HINTS):
                    dialogue.setdefault(word, [])
                    dialogue.setdefault(tokens[i+2], [])
            for role, name in FAMILY.findall(phrase):
                if name in NAME_HINTS or name in speakers or name in bindings:
                    dialogue.setdefault(name, [])
                    if role != "दोस्त" and name not in ROLES:
                        relations[name] = role
                        if role not in bindings and role not in aliases:
                            aliases[role] = name
                        elif aliases.get(role) in relations and aliases[role] != name:
                            aliases[role] = role
    inferred = {}
    for name, phrases in dialogue.items():
        if aliases.get(name, name) != name:
            continue
        if name in bindings or name in ROLES or registry.resolve(name):
            continue
        # Only simple Hindi speaker labels qualify. Missing asset IDs must
        # still fail preflight instead of silently turning into a person.
        if not HINDI_NAME.fullmatch(name):
            continue
        cues = {role for role, pattern in (
            ("महिला", r"मैं (?:भी |तो )?(?:आई|गई|आऊँगी|जाऊँगी|करूँगी|आ रही|जा रही|कर रही)"),
            ("आदमी", r"मैं (?:भी |तो )?(?:आया|गया|आऊँगा|जाऊँगा|करूँगा|आ रहा|जा रहा|कर रहा)"))
            if any(re.search(r"(?<!\S)"+pattern+r"(?=[\s।,!?]|$)", p) for p in phrases)}
        role = relations.get(name) or (next(iter(cues)) if len(cues) == 1 else NAME_HINTS.get(name))
        reason = "Estimated role" if role else "Uncertain adult placeholder"
        role = role or ("आदमी" if len(inferred) % 2 == 0 else "महिला")
        asset, style = ROLES[role]
        inferred[name] = {"asset": asset, "voice_style": style}
        warnings.append(f"{reason} for {name}: {role}. Use a role label such as {name} (बेटी) to correct it.")
    return inferred


def _auto_cast(groups, registry, bindings, aliases, fixed, warnings):
    """Choose once for the entire story. Reserve requested art before filling gaps."""
    inferred = _estimate_roles(groups, registry, bindings, aliases, warnings)
    bindings.update(inferred)
    names = dict.fromkeys(name for _, group in groups for who, phrase, _ in group
                          for name in (_mentions(phrase, bindings, aliases) if who == "narrator"
                                       else [aliases.get(who, who)]))
    specs = {name: _choose(name, bindings, registry, warnings) for name in names}
    reserved = {s["asset"] for s in specs.values()}
    used = set()
    def priority(name):
        if name in fixed or name.startswith("char_") or registry.resolve(name):
            return 0
        return 2 if name in inferred else 1
    for name in sorted(names, key=priority):
        spec = specs[name]
        asset = spec["asset"]
        if asset in used and priority(name):
            for alt in RULES["alternates"].get(asset, []):
                if (alt not in reserved and alt not in used
                        and (registry.resolve(alt) or {}).get("status") == "approved"):
                    spec["asset"] = alt
                    break
            else:
                warnings.append(f"No distinct look for {name}, reusing {asset}. Review cast.")
        used.add(spec["asset"])
    return specs


# V0.5.9: narration verbs that become actions and postures. A cue may span
# a compound verb ("बना दिया"); where two cues overlap the earlier row wins,
# so "फ़ोन उठाया" is a phone call and not a pick-up.
_END = r"(?=$|[\s।!?.,;:\"”])"
_AUX = re.compile(r"(?:\s+(?:दिया|दी|दिए|दे|लिया|ली|लिए|ले|रहा|रही|रहे|था|थी|थे|है|हैं|गया|गई|गयी|"
                  r"गए|चुका|चुकी|चुके|लगा|लगी|लगे|सका|सकी|कर|हुआ|हुई|हुए))+" + _END)
_FOOD = r"(?:खाना|रोटी|रोटियाँ|रोटियां|सब्ज़ी|सब्जी|दाल|चावल|खीर|हलवा|पकवान|खिचड़ी|पूरी|पूरियाँ|पराठा|पराठे|लड्डू|मिठाई)"
def _nfc(text):
    # Nukta letters (ड़, फ़) come precomposed or with a separate nukta.
    return unicodedata.normalize("NFC", text)


ACTION_CUES = tuple((action, re.compile(_nfc(rx))) for action, rx in (
    ("phone", r"(?:फ़ोन|फोन|मोबाइल)\S*\s+(?:पर|किया|की|लगाया|लगाई|उठाया|उठाई|मिलाया|मिलाई|आया|बजा)"),
    ("serve", r"परोस"),
    ("cook", _FOOD + r"\s+(?:बना|पका|तल|सेंक)|(?<!\S)(?:पका\s+(?:रहा|रही|रहे)|पकाने|पकाया|पकाई)"
             r"|चूल्हे\s+पर|(?:करछी|कलछी)\s+चला"),
    ("drink", r"(?:पानी|दूध|चाय|लस्सी|शरबत|छाछ|दवा)\s+(?:पी|पिया|पिए|पीने)"
              r"|(?<!\S)(?:पिया|पी\s+लिया|पी\s+ली|पीने\s+लग|पी\s+रह)"),
    ("eat", r"(?:" + _FOOD[3:-1] + r"|फल|आम|सेब|केला)\s+(?:खा|खाने)|खाने\s+(?:लगा|लगी|लगे|बैठ)"
            r"|(?<!\S)(?:खा\s+रहा|खा\s+रही|खा\s+रहे|खाया|खाई|खा\s+लिया|खा\s+ली)" + _END),
    ("give", r"(?<!\S)(?:दिया|दी|दिए|दे\s+दिया|दे\s+दी|थमाया|थमाई|थमा\s+दिया|थमा\s+दी|सौंपा|सौंपी"
             r"|पकड़ाया|पकड़ाई)" + _END),
    ("pick", r"(?<!\S)(?:उठाया|उठाई|उठा\s+लिया|उठा\s+ली|उठाकर|उठा\s+कर)" + _END),
    ("namaste", r"नमस्ते|नमस्कार|प्रणाम|हाथ\s+जोड़"),
    ("nod", r"सिर\s+हिला|हामी\s+भरी|सहमति\s+में"),
    ("point", r"इशारा|(?:उँगली|उंगली)\s+(?:उठा|दिखा)"),
    ("run", r"(?:दौड़|भाग)(?:कर|ते\s+हुए)\s+(?:आ|गया|गई|पहुँच|पहुंच)|दौड़\s+पड़"
            r"|(?<!\S)(?:भागकर|भागा|भागी|भागे|दौड़ा|दौड़ी|दौड़े)" + _END),
    ("walk", r"चल(?:कर|ते\s+हुए)\s+(?:आ|पहुँच|पहुंच)|के\s+पास\s+(?:आया|आई|आए|गया|गई|पहुँच|पहुंच)"
             r"|(?<!\S)(?:चल\s+पड़|लौट\s+(?:आया|आई|आए|गई|गए|गया))"
             r"|(?<!\S)(?:पैदल\s+चल|चलते\s+हुए|चलती\s+हुई|(?:चल|जा|आ)\s+रह[ाीे]|"
             r"पहुँच[ाीे]|पहुंच[ाीे]|में\s+(?:आया|आई|आए|गया|गई|गए))" + _END),
))
POSTURE_CUES = tuple((posture, re.compile(_nfc(rx))) for posture, rx in (
    ("sleep", r"(?<!\S)सो\s+(?:गया|गई|गयी|गए|रहा|रही|रहे|जाता|जाती)|(?<!\S)सोने\s+(?:लगा|लगी|चला|चली|गया|गई)"
              r"|(?<!\S)लेट\s+(?:गया|गई|गयी|गए)|(?<!\S)(?:लेटा|लेटी|लेटे)" + _END + r"|नींद\s+आ"),
    ("sit", r"(?<!\S)बैठ(?:ा|ी|े|कर|ने)?" + _END),
    ("stand", r"(?:खड़ा|खड़ी|खड़े)\s+(?:हो|हुआ|हुई|हुए)|(?<!\S)उठ\s+(?:गया|गई|गयी|गए|खड़ा|खड़ी)"
              r"|(?<!\S)उठकर|जाग\s+(?:गया|गई|गयी|उठा|उठी)"),
))
_CLAUSE = re.compile(r"[।!?;,]|\s(?:और|फिर|तब|लेकिन|मगर|जबकि)\s")
_OBJECT = {"को", "से", "के", "की", "का", "पर", "में", "लिए", "तक", "साथ", "पास"}
_PRONOUN = {"वह", "वो", "उसने", "उन्होंने", "वे", "वही", "उसी"}


def _reference(text):
    return next((w for w in words(text) if w not in {"फिर", "तब", "बाद", "में", "वहाँ", "वहां"}), None)


_TOKEN = re.compile(r"[^\s।,!?“”\".():;]+")
# Hand props the planner gives a standardized character for an action.
ACTION_PROPS = {"cook": ("prop_ladle", "lead"), "drink": ("prop_steel_glass", "lead"),
                "phone": ("prop_mobile_phone", "lead"), "serve": ("prop_food_thali", "both"),
                "eat": ("prop_food_thali", "other")}
GREETING = ("नमस्ते", "नमस्कार", "प्रणाम")
# "दिया" after these words is not handing something over ("जवाब दिया",
# "बता दिया"): a give also needs a receiver marked with "को".
_NOT_GIVEN = set(_nfc("जवाब ध्यान धन्यवाद आशीर्वाद साथ आवाज़ आवाज सुझाव मौका बता सुना दिखा छोड़ खोल रख "
                      "कर डाँट डांट मार गिरा जला लगा हटा भेज बुला समझा सिखा बना पका").split())


def _cues(table, clause):
    """[(start, end, name)] of the cues in a clause; spans include the auxiliaries."""
    taken = []
    for name, rx in table:
        for m in rx.finditer(clause):
            if (re.search(r"(?:नहीं|मत)\s+$", clause[:m.start()])
                    or re.match(r"\S*\s+(?:नहीं|मत)(?=\s|[।,.!?]|$)", clause[m.end():])):
                continue
            if name == "give":
                before = _TOKEN.findall(clause[:m.start()])
                if not before or before[-1] in _NOT_GIVEN or "को" not in before:
                    continue
            aux = _AUX.match(clause, m.end())
            end = aux.end() if aux else m.end()
            if not any(m.start() < e and s < end for s, e, _ in taken):
                taken.append((m.start(), end, name))
    return taken


def _subject(clause, resolve):
    """The first character of a clause that is not the object of a postposition."""
    tokens = _TOKEN.findall(clause)
    for i, token in enumerate(tokens):
        name = resolve(token)
        if name and (i+1 == len(tokens) or tokens[i+1] not in _OBJECT):
            return name


def narrated(text, resolve, last=None, pair=()):
    """V0.5.9: what narration says each character does, as
    ({name: {"action":..., "posture":..., "state":bool}}, last subject).
    A clause without its own subject continues the previous one; a line that
    starts with a pronoun continues the previous line's subject."""
    events = {}
    ref = _reference(text)
    subject = last if ref in _PRONOUN else None
    targets = pair if ref == "दोनों" and len(pair) == 2 else []
    for clause in _CLAUSE.split(text):
        if not clause.strip():
            continue
        subject = _subject(clause, resolve) or subject
        if subject:
            targets = [subject]
        if not targets:
            continue
        feeling = infer(clause, "neutral")
        clause = _nfc(clause)
        acts, posts = _cues(ACTION_CUES, clause), _cues(POSTURE_CUES, clause)
        row = {}
        if feeling != "neutral":
            row["emotion"] = feeling   # V0.6.0: "मुनिया रो रही थी" makes her sad
        if acts:
            # The main verb ends a Hindi clause: "थाली उठाकर दी" gives.
            row["action"] = max(acts)[2]
        if posts:
            start, end, posture = max(posts)
            row["posture"] = posture
            row["state"] = bool(re.search(r"(?<!\S)(?:था|थी|थे)" + _END, clause[start:end]))
        for person in targets:
            events.setdefault(person, {}).update(row)
    # A list of travellers shares a plural movement verb. Do not extend it
    # to every bystander or to the object of a postposition.
    if subject and events.get(subject, {}).get("action") in ("walk", "run") and re.search(
            r"(?:पहुँचे|पहुंचे|चल पड़े|जा रहे|चल रहे|आए|लौट गए|भागे|दौड़े)(?: थे| हैं)?[।.!?\s]*$", text):
        travellers = re.match(r"^((?:[^\s,।]+,\s*)*[^\s,।]+\s+और\s+[^\s,।]+)\s+", text)
        if travellers:
            group = [resolve(w) for w in words(travellers[1]) if w != "और"]
            if all(group) and subject in group:
                for name in group:
                    events.setdefault(name, {})["action"] = events[subject]["action"]
                subject = None
    return {k: v for k, v in events.items() if v}, subject


def _speaker_action(line, actions=("namaste",)):
    tokens = words(line["text"])
    # V0.6.0: a greeting among the first words, also after a name ("दादी, प्रणाम!").
    if any(t in GREETING for t in tokens[:3]) and "namaste" in actions:
        return "namaste"
    if tokens and tokens[0] in ("हाँ", "हां", "ठीक", "जी"):
        return "nod"
    if "?" in line["text"] or line["emotion"] in ("angry", "surprised"):
        return "gesture"


def _faces(beats, moods, own, allowed):
    """V0.6.0: when narration names a character's feeling, the character keeps
    that face until the narration names another; its own lines show their
    emotion and return to it. Beats with an expression make the face authored
    for the scene, so the timeline covers every line of the character."""
    changes = sorted([((i, 0), 0, e) for i, e in moods] + [((j, 0), 1, e) for j, e in own]
                     + [((j, 1), 2, None) for j, _ in own])
    mood, speaking, faces = "neutral", None, []
    for pos, kind, emotion in changes:
        if kind == 0 and emotion in allowed:
            mood = emotion
        elif kind == 1:
            speaking = emotion if emotion != "neutral" and emotion in allowed else None
        elif kind == 2:
            speaking = None
        faces.append((pos, speaking or mood))
    def pos(beat):
        return (beat["at"]["line"], 0 if beat["at"].get("edge", "start") == "start" else 1)
    marks = sorted({pos(b) for b in beats} | {p for p, _ in faces})
    out = []
    for mark in marks:
        face = ([f for p, f in faces if p <= mark] or ["neutral"])[-1]
        here = [b for b in beats if pos(b) == mark] or [{"at": {"line": mark[0]} if not mark[1] else {"line": mark[0], "edge": "end"}}]
        for beat in here:
            beat["expression"] = face
            out.append(beat)
    return out


def _capabilities(entry):
    if entry["renderer"] != "skeleton_rig":
        return None
    from cartoon.skeleton import skeleton_rig as sk
    return sk.rig_of(entry["id"])["capabilities"] if entry["id"] in sk.RIGS else None


def _clash(items, action, posture):
    """True if these props in hand stop this movement (drink and phone bring
    their own prop)."""
    from cartoon.skeleton.prop_grip import held_issues
    own = ACTION_PROPS.get(action) if action in ("drink", "phone") else None
    if own and {"asset": own[0], "hand": own[1]} not in items:
        items = items+[{"asset": own[0], "hand": own[1]}]
    return bool(held_issues(items, [action] if action else [], (posture,)))


def _props_for(events, start_posture, given=False, served=()):
    """V0.5.9: hand props for the actions of one standardized character in a
    scene. Each prop is held from the scene start, or from the line that
    needs it, until a later movement needs that hand (or the character goes
    to sleep). A served thali appears in the eater's hand on the serving
    line; the server mimes it (given=True)."""
    opened, before = [], []   # [item, from line, until line]; (action, posture) so far
    for i, action, _, posture in events:
        live = [w for w in opened if w[2] is None]
        prop = None if action == "serve" and given else ACTION_PROPS.get(action)
        if prop:
            item = {"asset": prop[0], "hand": prop[1]}
            if any(w[0] == item for w in live):
                before.append((action, posture))
                continue
            for w in live:
                if _clash([w[0], item], action, posture):
                    w[2] = i
            start = None
            if action == "eat":
                # V0.6.0: food comes when it is served or when eating starts,
                # not before ("दो जलेबी दे दो" ... "जलेबी खाने लगा").
                start = max([s for s in served if s <= i], default=i)
                if start == 1 and not before:
                    start = None
            elif (_clash([item], None, start_posture) or any(_clash([item], a, p) for a, p in before)
                  or any(_clash([w[0], item], None, "stand") for w in opened)):
                start = i
            opened.append([item, start, None])
        else:
            for w in live:
                if _clash([w[0]], action, posture):
                    w[2] = i
        before.append((action, posture))
    held = []
    for item, start, until in opened:
        if start is not None:
            item["from"] = {"line": start}
        if until is not None:
            item["until"] = {"line": until}
        if start is None or until is None or until > start:
            held.append(item)
    return held


GROUNDED_SEAT = .9   # V0.6.1b: a seat this much of the highest one that keeps the feet on the ground


def _grounded_seat(entry):
    """The highest seat, as a fraction of the character's height, on which
    its seated feet still reach the ground; None when it cannot be measured."""
    if not entry or entry["renderer"] != "skeleton_rig":
        return None
    from cartoon.skeleton import skeleton_rig as sk
    return sk.max_grounded_seat(entry["id"]) if entry["id"] in sk.RIGS else None


def _seat(scene, actor, kind, sleeping, facing, index, grounded=None):
    """Put a chair or charpai under a standardized character's lane and move
    the character to its seat point (measured seats, see seating.py). A seat
    to sit on is made low enough for the character's own legs (grounded), so
    the feet rest on the ground; a bed to sleep on is sized for the sleeper."""
    from cartoon.skeleton import seating
    W, H = 960, 540
    h = actor["height"]
    height = h/(.94*seating.MAX_SLEEPER)+.01 if sleeping else h*(.75 if kind == "prop_chair" else .73)
    if grounded and not sleeping:
        sit = seating.SEATS[kind]["sit"]
        height = min(height, GROUNDED_SEAT*grounded*h/(sit[2]-sit[1]))
    item = {"asset": kind, "id": f"seat_{index+1}", "x": actor["_lane"], "y": .95,
            "height": round(height, 3), "layer": "behind"}
    if kind == "prop_chair":
        item["facing"] = "left" if facing == "right" else "right"   # the chair opens toward the character's facing
    geo = seating.geometry(item, W, H)
    item["x"] = round(item["x"]+actor["_lane"]-geo["sit"][0]/W, 3)
    geo = seating.geometry(item, W, H)
    scene.setdefault("props", []).append(item)
    return item["id"], round(geo["sit"][0]/W, 3), round(geo["ground"]/H, 3)


def _seat_kind(sitting, text, background):
    """A charpai to sleep on or where the story names one; a chair where the
    story names one or in a room that has chairs."""
    if "sleep" in sitting or re.search(_nfc("चारपाई|खाट|पलंग|बिस्तर"), text):
        return "prop_charpai"
    if re.search("कुर्सी|स्टूल", text) or background in CHAIR_ROOMS:
        return "prop_chair"
    return "prop_charpai"


def _stage(names, speech, cast, registry, warnings, resolve=None, background=None, previous=None):
    actors = []
    count = len(names)
    narration, last = [], previous
    for line in speech:
        found = {}
        if line["speaker"] == "narrator" and resolve:
            found, last = narrated(line["text"], resolve, last, names)
        elif line["speaker"] in names:
            last = line["speaker"]
        narration.append(found)
    hint = _nfc(" ".join(line["text"] for line in speech))
    # A thali that is served passes to whoever eats from it.
    servers = {i: {n for n, row in found.items() if row.get("action") == "serve"} for i, found in enumerate(narration, 1)}
    eaters = {n for found in narration for n, row in found.items() if row.get("action") == "eat"}
    for index, name in enumerate(names):
        entry = registry.resolve(cast[name]["asset"])
        actor = {"role": name}
        child = cast[name].get("voice_style") in ("bachcha", "bachchi")
        if child and "height" not in cast[name]:
            actor["height"] = min(.63, 2.1/count)
        actors.append(actor)
        if entry and entry["renderer"] == "variant_rig" and "spirit" in entry["look"]:
            lane = (index+.5)/count
            actor.update(action="float", y=.82, height=min(.69, 2.1/count),
                         end_x=lane+(.055 if lane < .5 else -.055))
            continue
        if not entry or entry["renderer"] not in ("skeleton_rig", "legacy_actor", "village_rig"):
            continue
        caps = _capabilities(entry)
        if caps:
            actor["_caps"] = True
        posture, events, moods, own = "stand", [], [], []
        for i, line in enumerate(speech, 1):
            if line["speaker"] == name:
                action, change = _speaker_action(line, entry.get("actions", [])), None
                own.append((i, line["emotion"]))
            elif name in narration[i-1]:
                row = narration[i-1][name]
                action, change = row.get("action"), row.get("posture")
                if row.get("emotion"):
                    moods.append((i, row["emotion"]))
                if change and not caps:
                    if change != "stand":
                        warnings.append(f"{name}: {'sitting' if change == 'sit' else 'sleeping'} needs a standardized character, keeping default acting")
                    change = None
                elif change and change not in caps.get("postures", {}):
                    warnings.append(f"{name}: {change} unavailable, keeping default acting")
                    change = None
                if change == posture or (change == "stand" and posture == "stand"):
                    change = None
                if change and row.get("state") and not events:
                    # "दादी चारपाई पर बैठी थी": seated from the start.
                    actor["posture"] = posture = change
                    change = None
            else:
                continue
            if change:
                posture = change
            if action and action not in entry.get("actions", []):
                warnings.append(f"{name}: {action} unavailable, keeping default acting")
                action = None
            if action and caps:
                from cartoon.skeleton.skeleton_motion import posture_allows
                if not posture_allows(posture, action):
                    warnings.append(f"{name}: {action} is not played while {posture}, keeping default acting")
                    action = None
            if action or change:
                events.append((i, action, change, posture))
        if not events and "posture" not in actor and not moods:
            continue
        sitting = [c for _, _, c, _ in events if c in ("sit", "sleep")] + ([actor["posture"]] if "posture" in actor else [])
        side_only = {a for _, a, _, _ in events if a and caps and "front" not in caps["action_views"].get(a, ["front"])}
        if caps and (sitting or side_only):
            actor["character_view"] = "side"
        served = sorted(i for i, who in servers.items() if who - {name})
        props_held = (_props_for(events, actor.get("posture", "stand"), bool(eaters - {name}), served)
                      if caps else [])
        if props_held:
            actor["held_props"] = props_held
        beats, entered = [], False
        for i, action, change, now in events:
            beat = {"at":{"line":i}}
            if change:
                beat["posture"] = change
            if action in ("walk", "run"):
                # Only one entrance per scene. Stay in the actor's own lane.
                if entered or "x" in actor or now != "stand":
                    warnings.append(f"{name}: review repeated entrance")
                    action = None
                else:
                    dest = (index+.5)/count
                    step = .30/count
                    actor["x"] = dest-step if dest <= .5 else dest+step
                    beat["end_x"] = dest
                    entered = True
            if action:
                beat["action"] = action
            if len(beat) > 1:
                beats.append(beat)
                if action:
                    beats.append({"at":{"line":i, "edge":"end"}, "action":"idle"})
        if moods:
            # An authored "scared" needs the front or side view (preflight): painted
            # three-quarter characters keep fear for their own lines only.
            from cartoon.skeleton.facial import POSES
            beats = _faces(beats, moods, own, set(POSES) if caps else set(entry.get("expressions", [])) - {"scared"})
        if beats:
            actor["beats"] = beats
        if props_held:
            from cartoon.skeleton import prop_grip
            problems = (prop_grip.timed_held_issues(props_held, actor, len(speech)) if prop_grip.timed(props_held)
                        else prop_grip.held_issues(props_held, sorted({b.get("action", "idle") for b in beats}),
                                                   {actor.get("posture", "stand"), *(b.get("posture", "stand") for b in beats)}))
            if problems:
                warnings.append(f"{name}: hand props left out ({problems[0][1]}), keeping default acting")
                del actor["held_props"]
                for beat in beats:
                    if beat.get("action") in ("drink", "phone"):
                        beat["action"] = "idle"
        if sitting:
            actor["_lane"] = (index+.5)/count
            actor["_seat"] = _seat_kind(sitting, hint, background)
            actor["_sleeps"] = "sleep" in sitting
            actor["_child"] = child
    # An uninterrupted journey can use the ground perspective of the
    # painted road. Keep dialogue, hand props and timed entrances intact.
    paths = RULES["walk_paths"].get(background, [])
    if (len(speech) == 1 and count <= len(paths) and all(
            a.get("_caps") and "height" not in cast[a["role"]] and not a.get("held_props")
            and [b.get("action") for b in a.get("beats", [])] == ["walk", "idle"]
            and not any("expression" in b or "posture" in b for b in a["beats"])
            for a in actors)):
        from cartoon.skeleton.skeleton_rig import supports_grounded_walk
        for actor, path in zip(actors, paths):
            if supports_grounded_walk(cast[actor["role"]]["asset"]):
                actor["walk_quality"] = "grounded"
            del actor["beats"]
            scale = .76 if cast[actor["role"]].get("voice_style") in ("bachcha", "bachchi") else 1.
            points = [[x, y, round(h*scale, 3)] for x, y, h in path]
            x, y, height = points[0]
            actor.update(x=x, y=y, height=height, character_view="side", action="walk",
                         facing="left" if x > points[-1][0] else "right",
                         walk_path={"points":points, "start":.03, "end":.97})
    # Standardized characters of one scene share a view: two characters in
    # side view face each other, one in front view would look past the other.
    if any(a.get("character_view") == "side" for a in actors if a.get("_caps")):
        for actor in actors:
            if actor.get("_caps"):
                actor["character_view"] = "side"
    elif (count >= 2 and any(line["speaker"] != "narrator" for line in speech)
          and all(not a.get("held_props") and not a.get("posture")
                  and all(b.get("action", "idle") in ("idle", "nod", "gesture", "talk", "namaste")
                          and "posture" not in b for b in a.get("beats", ()))
                  for a in actors)):
        # Keep the middle listeners front-facing for gaze shifts. The
        # two outer participants look inwards across the shared shot.
        for actor, facing in ((actors[0], "right"), (actors[-1], "left")):
            if actor.get("_caps"):
                actor.update(character_view="side", facing=facing)
    for actor in actors:
        actor.pop("_caps", None)
    return actors


CHAIR_ROOMS = {"bg_school_classroom", "bg_hospital_room", "bg_shop_grocery", "bg_city_street",
               "bg_modern_house_living", "bg_bedroom_kids"}
WEATHER_CUES = (("बारिश होने लगी", "rain"), ("बारिश हो रही", "rain"), ("बारिश शुरू", "rain"),
                ("बरसात होने लगी", "rain"), ("पानी बरसने लगा", "rain"),
                ("कोहरा छा", "fog"), ("बर्फ गिर", "snow"), ("बर्फ़ गिर", "snow"))
CLOUD_CUES = ("बादल छा", "बादल घिर")
RAIN = {"rain": .6, "wind": .3, "overcast": .8}   # environment: falling rain, storm light, grey sky
CLOUDY = .7                                       # environment.overcast without rain


def _seat_scene(scene, cast, warnings, registry=None):
    """Seats for the characters that sit or sleep, and a common scale so
    that seated and standing characters of the scene stay comparable."""
    seated = [a for a in scene["actors"] if "_seat" in a]
    if not seated:
        return
    sleeping = any(a["_sleeps"] for a in seated)
    for actor in scene["actors"]:
        if "height" in cast[actor["role"]]:
            continue
        child = cast[actor["role"]].get("voice_style") in ("bachcha", "bachchi")
        actor["height"] = (.4 if child else .5) if sleeping else (.42 if child else .55)
    for index, actor in enumerate(scene["actors"]):
        if "_seat" not in actor:
            continue
        facing = "right" if actor["_lane"] <= .5 else "left"
        if "height" in cast[actor["role"]]:
            actor["height"] = cast[actor["role"]]["height"]
        entry = registry.resolve(cast[actor["role"]]["asset"]) if registry else None
        ident, x, y = _seat(scene, actor, actor["_seat"], actor["_sleeps"], facing, index, _grounded_seat(entry))
        actor["facing"] = facing
        actor["y"] = y
        walk = [b for b in actor.get("beats", []) if "end_x" in b]
        if walk:
            walk[0]["end_x"] = x
        else:
            actor["x"] = x
        if "posture" in actor:
            actor["seat"] = ident
        for beat in actor.get("beats", []):
            if beat.get("posture") in ("sit", "sleep"):
                beat["seat"] = ident
        for key in ("_lane", "_seat", "_sleeps", "_child"):
            del actor[key]


def plan(text, registry, overrides=None):
    text = text.lstrip("\ufeff").strip()
    title = "हिंदी कहानी"
    if text.startswith("#"):
        heading, _, text = text.partition("\n")
        title = heading.lstrip("# ").strip() or title
    if overrides is None:
        overrides = {}
    if not isinstance(overrides, dict):
        raise ValueError("Cast file must map names to character assets")
    fixed = set(overrides)
    text, overrides, aliases = _named_roles(text, overrides)
    warnings, scenes = [], []
    groups = list(_sections(text, warnings, overrides, aliases))
    cast = _auto_cast(groups, registry, overrides, aliases, fixed, warnings)
    previous = []
    night = False
    for background, group in groups:
        if not background:
            warnings.append(f"Scene {len(scenes)+1}: no location cue, using village day")
        names, speech = [], []
        reference = _reference(group[0][1]) if group[0][0] == "narrator" else None
        carried = None
        if reference == "दोनों" and len(previous) == 2:
            names.extend(previous)
        elif reference in _PRONOUN and len(previous) == 1:
            carried = previous[0]
            names.append(carried)
        elif previous and (reference == "दोनों" or reference in _PRONOUN):
            warnings.append(f"Scene {len(scenes)+1}: unclear reference {reference!r}, review cast")
        cursor = .4
        for who, phrase, seconds in group:
            who = aliases.get(who, who)
            mentions = [who] if who != "narrator" else _mentions(phrase, overrides, aliases)
            for name in mentions:
                if name not in names:
                    names.append(name)
            speech.append({"speaker":who, "text":phrase, "start":round(cursor, 3),
                           "end":round(cursor+seconds-.2, 3), "emotion":infer(phrase, "neutral")})
            cursor += seconds
        if len(names) > 4:
            warnings.append(f"Scene {len(scenes)+1}: check spacing of {len(names)} actors")
        assets = [cast[name]["asset"] for name in names]
        if len(set(assets)) < len(assets):
            warnings.append(f"Scene {len(scenes)+1}: multiple roles share artwork, review cast")
        def resolve(word, names=names):
            if word in overrides or word in ROLES:
                name = aliases.get(word, word)
                return name if name in names else None
        stage_warnings = []
        actors = _stage(names, speech, cast, registry, stage_warnings, resolve, background or "bg_village_day", carried)
        previous = names
        if not actors:
            warnings.append(f"Scene {len(scenes)+1}: narration only, no recognized characters")
        dialogue = any(line["speaker"] != "narrator" for line in speech)
        scene = {"background":background or "bg_village_day", "duration":round(cursor+.3, 3),
                 "actors":actors, "speech":speech,
                 "camera":{"mode":"auto", "cuts":True} if dialogue else {"zoom":1.08, "pan":.02}}
        # Include silent listeners and people working during narration.
        if len(actors) >= 2:
            scene["camera"] = {"shots":[{"at":0, "type":"wide"}]}
        _seat_scene(scene, cast, stage_warnings, registry)
        narration = _nfc(" ".join(phrase for who, phrase, _ in group if who == "narrator"))
        # Only narration and location headings set the clock. A character
        # mentioning last night in dialogue must not change a daytime shot.
        if re.search(r"(?<!\S)(?:सुबह|सवेरा|दोपहर|सूरज निकल)", narration):
            night = False
        elif scene["background"] == "bg_village_night" or re.search(
                r"(?<!\S)(?:रात होते|रात में|रात हो गई|आधी रात|सूरज ढल)", narration):
            night = True
        if scene["background"] in RULES["outdoor"]:   # V0.6.0: every outdoor place in hindi_roles.json
            for cue, weather in WEATHER_CUES:
                if _nfc(cue) in narration:
                    if weather == "rain":
                        scene["environment"] = dict(RAIN)   # V0.6.2: rain clouds darken the sky
                    else:
                        scene["atmosphere"] = {"weather": weather}
                    break
            else:
                if any(_nfc(cue) in narration for cue in CLOUD_CUES):
                    scene["environment"] = {"overcast": CLOUDY}
        if night:
            bg = scene["background"]
            mapped = RULES["night_locations"].get(bg, bg)
            scene["background"] = mapped
            if (registry.resolve(mapped) or {}).get("lighting") != "night":
                scene.setdefault("atmosphere", {})["timeOfDay"] = "night"
        if scene_interactions.apply(scene, cast, stage_warnings, len(scenes)+1,
                                    lambda phrase: _subject(phrase, resolve), carried):
            # A repeated entrance is deliberate in the measured return path.
            stage_warnings = [w for w in stage_warnings if w != f"{names[0]}: review repeated entrance"]
        warnings.extend(stage_warnings)
        if scenes:
            scene["transition"] = {"type":"dissolve", "seconds":.35}
        scenes.append(scene)
    if not scenes:
        raise ValueError("Script contains no narration or dialogue")
    story = {"title":title, "version":"0.6.0", "scenes":scenes,
             "settings":{"pacing":{"timing":"auto", "sceneLead":.4, "sceneTail":.4}}}
    if cast:
        story["cast"] = cast
        story["settings"]["autoVoices"] = True
    return story, list(dict.fromkeys(warnings))


def prepare(source, output, registry, cast_file=None):
    overrides = json.loads(cast_file.read_text(encoding="utf-8-sig")) if cast_file else None
    story, warnings = plan(source.read_text(encoding="utf-8-sig"), registry, overrides)
    path = output.with_suffix(".story.json")
    report_path = output.with_suffix(".plan.json")
    if cast_file and cast_file.resolve() in (path.resolve(), report_path.resolve(), output.resolve()):
        raise ValueError("Choose an output name that will not overwrite the cast file")
    report = registry.preflight(story)
    write_json(path, story)
    write_json(report_path, {"warnings":warnings, "preflight":report})
    print(f"Planned {len(story['scenes'])} scenes in {path}. Report: {report_path}")
    for warning in warnings:
        print("Review:", warning)
    if not report["ready_to_render"]:
        raise ValueError(f"Resolve script issues in {report_path} before rendering")
    return path


def check_video(path, width, height, fps, sound):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                   "-of", "json", str(path)])
    streams = {row["codec_type"]:row for row in json.loads(raw)["streams"]}
    video = streams.get("video", {})
    if (video.get("width"), video.get("height")) != (width, height) or int(video.get("nb_frames", 0)) < 1:
        raise ValueError("Missing video frames or wrong output dimensions")
    duration = float(video["duration"])
    if sound and ("audio" not in streams or
                  abs(float(streams["audio"]["duration"])-duration) > max(.1, 2/fps)):
        raise ValueError("Missing audio or audio and video durations differ")
    write_json(path.with_suffix(".qa.json"), dict(width=width, height=height,
               frames=int(video["nb_frames"]), duration=duration, audio="audio" in streams))
