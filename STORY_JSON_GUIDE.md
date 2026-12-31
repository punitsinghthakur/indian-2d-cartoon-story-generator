# Story JSON guide

किसी AI से नई कहानी लिखवाने या मौजूदा कहानी को वीडियो स्क्रिप्ट में बदलने के लिए [हिंदी स्टोरी प्रॉम्प्ट](docs/STORY_PROMPT_HI.md) कॉपी करें।

For a new topic with specific visuals, start with [direct story JSON](#writing-story-json-directly).
See [गाँव में पिशाच का साया](scripts/गाँव%20में%20पिशाच%20का%20साया.json)
for paths, timed appearances and lamps. Check the file locally, then inspect
frames at important moments. Preflight checks supported assets and actions.
It cannot tell whether the image matches the story.

```sh
python -m cartoon.catalog.asset_registry preflight "scripts/गाँव में पिशाच का साया.json" --report output/check.json
```

## Hindi text input (V0.5.7)

TXT produces an editable JSON draft using local rules. V0.6.6 recognizes
additional night, morning, group travel and shadow cues. Check who moves,
where they stop and when they appear. For precise staging, edit the JSON.
When both formats with the same stem change in one push, the render
workflow picks JSON. Changing only TXT generates a fresh draft.

Save a UTF-8 `.txt` file. The optional first line beginning with `#` supplies
the title. Use blank lines for scene breaks. A bracketed heading like
`[कक्षा]` or `[bg_village_day]` sets the location without reading it aloud.

```text
# पहली बारिश
खेत में किसान बादलों को देख रहा था।
किसान ने कहा, “अरे, ये ठंडी हवा कहाँ से आई?”
बेटी बोली, “बाबा, मेरे हाथ पर बूँद गिरी!”

गाँव में हल्की बारिश होने लगी।
माँ: क्या हुआ? दोनों भीग कैसे गए?
बेटी: माँ, आज पहली बारिश हुई है!
```

Generate the plan without loading a voice model, or render straight to MP4.
Use separate output names if keeping more than one version.

```sh
python render.py scripts/first-rain.txt --output output/rain.mp4 --plan-only
python render.py scripts/first-rain.txt --output output/rain.mp4
python render.py scripts/classroom.txt --output output/classroom.mp4 --voice kokoro
```

The first two commands write `output/rain.story.json` and
`output/rain.plan.json`. The report contains review warnings, asset checks
and the available expressions. A successful TXT render also writes
`output/rain.qa.json` after checking frame count, dimensions and stream
durations with FFprobe. To keep your hand edits, render the edited JSON
directly with `python render.py output/rain.story.json --output output/edited.mp4`.
Rerunning the TXT command regenerates the plan. The GitHub render workflow
also accepts a TXT filename inside `scripts`.

### How the local planner reads Hindi

- Use one named dialogue per line, for example `सीमा (शिक्षिका): शाबाश!`.
  A single role declaration works throughout the story. Later lines can say
  `सीमा: ...`. [Classroom example](scripts/classroom.txt).
- A paragraph can include narration and direct speech. See
  [पहली बूँद](scripts/pehli-boond.txt). Introductions such as
  `रीना नाम की एक लड़की` and `किसान का नाम रामू था` bind names to roles.
  - Put the speaker before or after a quote. For example,
    `रीना ने रवि से पूछा, “कब?” “अभी।” रवि बोला।` keeps the listener in
    the scene. A short unquoted reply such as `रवि ने कहा, चलो।` also works.
    Indirect speech with `कि` stays narration. For ambiguous dialogue and
    names with spaces use explicit speaker labels.
  - A clear recent subject can supply the speaker for `उसने कहा`.
    A scene beginning with `वह` can carry over a single actor, and `दोनों`
    can carry over a pair. Use names when more people are present.
  - On a trip such as `दोनों खेत से गाँव लौट आए।` the destination sets
    the new background. A place in direct speech does not change scenes.
    Simple negations such as `पानी नहीं पिया` skip the action. Review the
    plan for longer clauses, unclear pronouns and missing speaker tags.
- The planner matches [Hindi role and place cues](cartoon/story/hindi_roles.json)
  in narration. A change of recognized location starts a scene. Without a
  location, it keeps the previous one or starts in the village. Mentioned
  characters can appear as silent listeners. Clear rain, fog and snow cues
  can add outdoor weather.
  - V0.6.2: every painted background has Hindi words. A place can be one
    word (`खलिहान`, `झोपड़ी`, `किचन`, `बंगला`) or a phrase (`मंदिर के अंदर`,
    `हवेली के अंदर`, `भूतिया कुआँ`, `महल के बगीचे`, `बच्चों के कमरे`,
    `खेल का मैदान`, `गंगा के किनारे`, `रास्ते में`). The first matching rule in
    `locations` wins, so phrases come before the plain word (`मंदिर के अंदर`
    before `मंदिर`). Both nukta spellings match.
  - A place whose background is not painted yet (`missing_locations`: station,
    police station, court, office, mountain, cave, sea, library and others)
    gives a warning such as `No background yet for 'पहाड़' (bg_mountain_peak is
    planned), keeping the scene's place`. In a `[...]` heading it says
    `using village day`. Write a painted place instead, or add the art and
    move the words to `locations`.
  - Rain (`बारिश होने लगी`, `बारिश हो रही`, `बारिश शुरू`, `बरसात होने लगी`,
    `पानी बरसने लगा`) gives the outdoor scene
    `"environment": {"rain": 0.6, "wind": 0.3, "overcast": 0.8}`: rain in two
    depths, dimmer light and a grey sky. `बादल छा` or `बादल घिर` without rain
    gives `"environment": {"overcast": 0.7}`. Fog and snow stay
    `atmosphere.weather`. Indoors no weather is added.
- Dialogue uses measured speech timing for nods, gestures
  and lip sync. Simple cues such as `बेटा दौड़कर आया`, `किसान ने सिर हिलाया`
  or `दादी ने नमस्ते की` can trigger supported actions during narration.
  Solo narration scenes use gentle camera movement. Group scenes stay wide.
- V0.5.9: narration can trigger walking, running, namaste, nodding, pointing,
  giving, picking up, cooking, serving, eating, drinking and phoning, plus
  sitting, sleeping and standing up. Each clause gets its own subject, so
  `दादी ने खाना परोसा और गोलू खाना खाने लगा` serves and eats. A clause
  without a subject continues the previous one, and a line that starts with
  `वह`/`उसने` continues the previous line.
  - Standardized characters (`char_std_*`) also get hand props: a ladle for
    cooking, a glass for drinking, a phone, and a thali for eating. Each prop is
    held only between the lines that need it (`from`/`until`, see below): a
    served thali appears in the eater's hand on the serving line, and the glass
    goes away before sleeping.
  - Sitting and sleeping put a chair or charpai under the character (a charpai
    to sleep on, a chair in a classroom, hospital room, shop or city street, or
    where `कुर्सी` or `स्टूल` is named).
    `दादी चारपाई पर बैठी थी` starts the scene seated. A seat to sit on is made
    low enough for the sitter's own legs, so the feet (or a sari's hem) rest
    on the ground; a bed to sleep on is sized for the sleeper.
  - Village and legacy characters do the actions they have, but stay standing.
    The plan report warns about every action it leaves out.
- V0.6.0:
  - A feeling the narration names stays on that character's face
    (`मुनिया रो रही थी` → sad) until the narration names another
    (`मुनिया मुस्कुराई`). Her own lines show their emotion, then return to it.
    The planner writes these as beat expressions. A narrated fear stays only on
    standardized characters: an authored `scared` face needs the front or side
    view.
  - A greeting among the first three words is a namaste (`दादी, प्रणाम!`).
  - Food comes into the hand when it is served or when eating starts.
  - `बारिश होने लगी`, `कोहरा छा` or `बर्फ गिर` add weather in every outdoor
    place of `hindi_roles.json` (its `outdoor` list), never in a room.
  - The planner does not invent new prop contact (a hand-over between two
    characters), new character art or actions a rig does not have. Use the
    editable story JSON for those.
- For other names, supply a JSON file such as
  `{"रीना":"char_school_girl","काका":{"asset":"char_grandfather","voice_style":"buzurg"}}`
  with `--cast-file roles.json`. Explicit bindings take priority.

### Automatic casting (V0.6.4)

Use one or two Hindi words as a speaker name. The planner first checks
role labels, introductions and cast overrides. It can also recognize some
family relationships, first-person phrases such as `मैं जा रही हूँ`, and
common names listed in `cartoon/story/hindi_roles.json`. It can pick up
some silent characters, for example `रिया और माया स्टेशन पर मिलीं।`.
It cannot identify every name in free prose.

Check the warnings in the generated `.plan.json`. When no clue is available
the planner assigns a provisional adult look, alternating between male and
female by order of appearance. To correct the assignment, label the speaker
once, for example `रीना (शिक्षिका): नमस्ते।`. An invalid asset ID still
blocks rendering. The planner selects existing looks across the whole story.
It warns when alternatives run out. Some looks share the same face.

New TXT plans enable `settings.autoVoices`. Kokoro uses its two Hindi voices
per model gender. When a voice and style repeat, including on Indic-TTS,
small pitch variations help distinguish speakers. The choices are finite.
Recorded clips, narrator settings and explicit voice profiles are preserved.
Use `--voice-plan-out output/voices.json` during rendering to inspect
`speaker` and any `voiceVariant`. Set `autoVoices` to false in the edited
story JSON to keep the old voice selection.

## Writing story JSON directly

Give the AI the JSON prompt in [हिंदी स्टोरी प्रॉम्प्ट](docs/STORY_PROMPT_HI.md)
and the sections below. Include the story, desired length and key visual details.

You are writing a story file for a Hindi 2D cartoon renderer. Output one valid JSON object only. Use ONLY the IDs and actions listed here: anything else stops the render.

## Rules

- Top level: `title`, `scenes`, optional `cast` and `settings`. Give each scene a `background`, `duration`, `actors` and `speech`. Cast scenes can infer actors from speech. Add `sfx` and `effects` as needed.
- Length: about 8 seconds per scene. For 5 minutes write 35-40 scenes and about 4000 Hindi characters of speech.
- `text` is Devanagari only. Write numbers as words. Use commas and ।  for pauses. One or two short sentences per line.
- `speaker` is `narrator` or the `id` of an actor in the SAME scene. Give each character the same `id` in every scene.
- `start`/`end` in seconds must not overlap and must stay inside `duration`. Allow about 0.09 s per character, 0.3 s between lines. Final timing follows the real voice.
- Include every participant in a group conversation. Check spacing in wider group shots. `x` runs from 0 left to 1 right (two people at 0.28 and 0.68). Set `y` at the feet on the painted ground. Starting foreground values are 0.95–0.98 for `y` and 0.62 (child) or 0.78 (adult) for `height`. Reduce height for distant figures.
- Set `facing` to `left` or `right` so people talking face each other. For sitting and holding objects use compatible standard rigs below.
- Multi-view characters: standing uses `"action":"talk"` with `character_view` `front`, `side` or `back`. A frightened face is `"expression":"scared"` with front or side.
- Multi-view walking: exactly the form in the example. The first point must equal `x`,`y`,`height`; `character_view` is `auto`.
- Three-quarter characters: never write `character_view` or `scared`. Use `talk`, or `walk` with `end_x` if `walk` is listed.
- Ghosts marked `float`: `"action":"float"`, optional `end_x`. Horror characters can use `visibility` with `appear` and `vanish` as scene fractions.
- `sfx` `at` is a scene fraction from 0 to below 1, or `{"line":1,"edge":"end"}`; `volume` up to 1.5.
- Day backgrounds can become evening or night with `"atmosphere":{"timeOfDay":"night"}`. Do not add this to backgrounds marked night.
- Use `beats`, `props`, `prop_tracks` and `held_props` according to the rig and action rules below. Keep `beats` and `walk_path` on separate placements. For a standard rig walking in profile use `character_view` set to `side` as in the village story.

## Multi-view characters (best choice)

- `char_kid_boy`: छोटे बच्चे (6-10 साल, कैज़ुअल) (talk, walk, scared)
- `char_kid_girl`: छोटे बच्चे (6-10 साल, कैज़ुअल) (talk, walk, scared)
- `char_father_village`: पिता (शहरी और ग्रामीण) (talk, walk, scared)
- `char_grandmother`: दादीजी (साड़ी, सफेद बाल) (talk, walk, scared)
- `char_vegetable_seller`: सब्ज़ी/फल बेचने वाला (talk, walk, scared)
- `char_teacher_female`: शिक्षक/शिक्षिका (talk, walk, scared)
- `char_chudail_classic`: चुड़ैल (उल्टे पैर, बिखरे लंबे बाल, सफेद साड़ी, लाल आँखें) (talk, walk)
- `char_bhoot_ghost_male`: पारदर्शी उड़ता हुआ पुरुष भूत (धुएं जैसा शरीर) (float, talk)
- `char_mysterious_old_woman`: गाँव की रहस्यमयी बूढ़ी औरत (जो चेतावनी देती है) (talk, walk)

## Auto-rigged standard characters (V0.5.0, V0.5.1 action library, V0.5.2 props)

`char_std_kid_boy`, `char_std_grandmother`, `char_std_man` (kurta-dhoti), `char_std_woman` (sari), `char_std_girl` (ghagra-choli, two braids) and any character approved with `tools/rig_character.py`:

- actions in every view: `idle`, `walk`, `talk`, `gesture`, `nod`
- actions in `side` and `front`: `namaste`, `point`, `give`, `serve` (both hands forward as if holding a plate), `cook` (stirring)
- actions in `side` only: `eat` (hand to the mouth, the mouth chews), `pick` (bend down to the ground), `drink` (needs a glass, see below), `phone` (needs a phone)
- `run` with `end_x`: only characters with visible legs (`char_std_kid_boy`, `char_std_man`; not the sari or ghagra bases)
- expressions: `neutral`, `scared`
- `character_view`: `side` (default), `front`, or `auto` with `walk_path`
- use `beats` for timed actions: `{"at":0.5,"action":"namaste"}`
- sitting and sleeping (side view only):
  - put the seat in the scene's `props` with an `id` and `"layer":"behind"`: `prop_chair` (sit) or `prop_charpai` (sit or sleep)
  - the actor gets `"posture":"sit"` or `"posture":"sleep"` and `"seat":"<prop id>"`, and stands at the seat point; preflight prints the exact `x`, `y` to use
  - a chair is sat on from its open front: preflight says which `facing` to use
  - the feet rest on the ground only on a low seat; on a higher one they hang, as a child's do on a big chair. For a standardized character the highest such seat is `skeleton_rig.max_grounded_seat(id)` (a fraction of its height: about 0.17 for the man, 0.21 for the boy, 0.22 for the grandmother); the seat height is the ground below the seat point minus the seat point
  - a beat changes posture over about one second: `{"at":0.4,"posture":"sit","seat":"bed"}`, then `{"at":0.6,"posture":"sleep"}`, and `{"posture":"stand"}` before walking again
  - seated: `idle`, `talk`, `nod`, `gesture`, `namaste`, `point`, `give`, `serve`, `cook`, `eat`; asleep: `idle` only (eyes closed)
- objects in the hands (V0.5.2, `side` and `front` views, standing or seated):
  - `"held_props": [{"asset": "prop_steel_glass", "hand": "lead"}]` for the whole scene
  - V0.5.9: hold a prop for part of the scene with line cues: `"from": {"line": 5}` (appears when line 5 starts), `"until": {"line": 5}` (gone when line 5 starts), or `{"line": 5, "edge": "end"}`; with `from`/`until` every beat must use line cues too, and preflight checks the free-hand rules where each window and beat starts
  - `hand`: `lead` (the hand that acts: near hand in the side view, right hand in the front view), `other`, or `both` (a plate held from below)
  - props with an approved grip: `prop_steel_glass` (drink), `prop_mobile_phone` (phone), `prop_ladle` (stir with `cook`), `prop_food_thali` (`eat` from it in the `other` hand, `serve` it with `both`), `prop_bucket_well`, `prop_old_lantern`, `prop_books_bag` (carried by the handle)
  - size, grip point, depth and fingers come from the grip data: no `height` here
  - `drink` puts the glass rim at the lips; `phone` puts the phone at the ear
  - preflight explains: a prop without a grip, `drink`/`phone` without the right prop, a movement that needs a free hand (`eat`, `namaste`, `point`, `pick`), two props in one hand, a prop while sleeping
  - a new prop needs no code: `python tools/grip_prop.py estimate <prop> --grip wrap|support|handle --uses ...`, look at the picture, then `approve <prop> --reviewed`
- picking up, putting down and handing over (V0.5.2b, `side` view): a `prop_tracks` entry says where the prop is over time; see `scripts/prop-handoff-showcase.json`
  - states: `{"at":0,"ground":{"x":0.52,"y":0.935}}` (the bottom centre of the resting prop: on the floor, or on a table top) or `{"at":0.5,"actor":"mohan","hand":"lead"}`; times are scene fractions
  - no `height`: the prop keeps the size it has in its first owner's hand, also in a smaller character's hand
  - pick up / put down: the actor plays a `pick` beat and the change sits where the bend is fully down (preflight prints the window); the hand goes to the prop's grip, characters with legs crouch for low props, a sari bends but never crouches
  - hand over: both actors play `give` at the change, stand facing each other, about an arm's length apart; the prop changes hands at a point between them
  - the owner needs `beats` (not `walk_path`); it may walk before and after, carrying the prop
  - scenes full of actions need their time: `"settings":{"pacing":{"timing":"fixed"}}` keeps each scene's `duration` (every speech line must then fit its `start`..`end`); with the default `auto` a scene follows measured speech plus short pauses, and an optional action-only `minimum_duration`
  - preflight measures every change and says what to move: "stand mohan near x 0.456", "put mohan near x 0.41", "put the prop higher, on a table", "dadi must face mohan"
  - a prop can be held by one character at a time; changing hands within one character, ground-to-ground moves and props that turn in the hand are not supported yet
- not supported yet: sitting in the front view, sitting on the floor

### Side walking (V0.6.7)

See [the 30-second silent example](scripts/walk-preview.json). On
`char_std_man`, `char_std_kid_boy` or their wardrobe looks
(`char_kisan`, `char_dada`, `char_dukandar`, `char_pujari`,
`char_kid_boy_b`, `char_kid_boy_c`), set `action` to `walk`,
`character_view` to `side`, `walk_quality` to `grounded` and supply a
`walk_path`. Face the direction of travel. Keep the points in travel order. The path accelerates briefly, cruises by distance relative to
body height, then slows down. Set the time between path start and end
to suit the distance. As a starting point allow about two seconds to
travel one body height. Use fixed pacing for silent action shots.

The example uses pan keyframes for the camera and a cut to front view
when the man looks up. Omitting the quality setting retains the original gait.
The TXT planner sets it for these rigs on uninterrupted village road paths.

### Stop, turn and return (V0.6.8)

For any of the eight grounded side walkers above, add a `turn` inside
`walk_path`. See [three full shots](scripts/turning-preview.json). In this
example a walker starts on the left, brakes at x=0.76, looks around,
steps through the front pose and runs back to x=0.18.

```json
{
  "id": "walker", "asset": "char_kisan",
  "action": "walk", "character_view": "side", "facing": "right",
  "walk_quality": "grounded", "x": 0.18, "y": 0.94, "height": 0.58,
  "walk_path": {
    "start": 0.03, "end": 0.97,
    "points": [[0.18,0.94,0.58],[0.76,0.94,0.58]],
    "turn": {"start": 0.54, "end": 0.74, "return": "run"}
  }
}
```

All times are fractions of the full paced scene. Keep both turn times
strictly inside the path interval. Allow about 1–2 seconds for the turn.
Use increasing x coordinates when facing right and decreasing x when facing
left. Write the outward points once. After the turn the actor retraces them
with `return` set to `walk` or `run`. The head leads the body through separate
front and side drawings. The actor stays facing the return direction at
the end. This supports one reversal per path. V0.6.10 can infer a clear narrated turn on the measured village path (see below).

### Painted objects and veranda entry (V0.6.9)

See [Back home](scripts/interaction-entry.json). Add `occluders` to a
scene to let specific actors pass behind a tree, pillar or wall already
painted on the background. Trace its outline in the original background
before the camera crop, using 3–64 normalized points. Coordinates start
at the top left. Use the actor IDs after cast expansion.

```json
{
  "occluders": [{
    "actors": ["farmer"],
    "points": [[0.12,0.22],[0.19,0.22],[0.17,0.59],[0.22,0.68],[0.05,0.68]]
  }]
}
```

Only the named actors and their shadows pass behind this outline. Keep
the actor on that depth layer for the whole shot. For a different tree
trace a new polygon. Check the first and last contact frames.

For `bg_pakka_house_veranda`, give a grounded walker a side path facing
left. For an adult try ending the approach at `[0.401,0.565,0.282]` by
scene fraction 0.45. Use an explicit actor ID. Add this at scene level.

```json
{
  "doorway": {"actor":"farmer","open":[0.51,0.66],"enter":[0.69,0.945]},
  "sfx": [{"asset":"sfx_creaking_door","at":0.51,"volume":0.65}]
}
```

All times are fractions of the full scene. Leave time after the approach
to reach for the latch. The door swings inward, then the actor takes
shorter steps into the room and passes behind the jamb. Keep the hand free
and omit `walk_path.turn`. Preflight checks the hand position on the
16:9 plate. Add a separate interior shot to continue the action. The
door stays open. V0.6.10–11 can plan these interactions for the measured backgrounds
from clear Hindi narration. Other backgrounds still need authored directions.

### Automatic scene interaction (V0.6.10)

Write one interaction in its own narration-only paragraph; keep one unambiguous
grounded walker in the shot. Examples (no custom JSON or per-character code):

```text
[जंगल]
किसान बड़े पेड़ के पीछे से होकर गुज़रा और आगे निकल गया।

[पगडंडी]
किसान पगडंडी पर चलते हुए रुका, फिर पीछे मुड़ा और वापस दौड़ गया।

किसान ने घर का दरवाज़ा खोला। वह अंदर चला गया।
```

The TXT planner uses the verified data profiles in
`cartoon/story/scene_interaction_profiles.json`:

- Tree passage: `bg_forest_clearing`, `bg_dark_forest_fog` and
  `bg_river_bank`, each with a measured mask and grounded path.
- Turn and return (walk or run): `bg_village_path`, `bg_village_day`,
  `bg_village_night`, `bg_village_market` and `bg_school_playground`.
  Each path follows the usable ground of its painting; the forest night variant
  reuses its source painting's mask. A generic night cue on a supported
  forest interaction keeps the forest rather than switching to the village.
- `bg_pakka_house_veranda`: left-facing approach, a computed palm/latch
  alignment for the actor, hinged door, door-creak cue and entry. A clear
  house-door opening can choose this exterior without a location heading.

See `scripts/auto-scene-coverage.txt` for V0.6.11 examples. New stories using
these profiles need no code; adding another painting needs a measured data
profile and visual review, not another character-specific motion implementation.

All eight grounded side walkers share the logic. The planner cannot safely
infer a tree silhouette in a different painting, a door on another house,
open-only/close-only actions, a second simultaneous mover, dialogue mixed
with these paths, or complex/negated/ambiguous actions. It preserves default
acting and records a review warning rather than inventing contact or dropping
existing prop/posture beats. Separate complex actions into shots or direct
them in JSON. An interior shot after entry must be written separately.
Not every Hindi paraphrase is recognized.

**V0.6.12 — one mover with a stationary observer.** In the daytime forest
(tree passage), daytime village and school playground (turn/return), write
one narrated action followed by `जबकि <name> वहीं खड़ा रहा` or
`जबकि <name> वहीं खड़ी रही`. The second name must resolve to a distinct
standardized character with a front idle pose. Keep both in the same
paragraph and omit dialogue/extra actions. The observer stays in a measured
position outside the walking lane; the tree mask applies only to the mover.
The camera is wide throughout. Other backgrounds, joint movement, custom
heights and conflicting actions fall back to default acting with a review
warning. Example: `scripts/auto-scene-observer.txt`.

The planner sets an optional scene field `minimum_duration` (seconds), 8 for
tree, 11 for turning, 9 for door. It must lie between 1.2 and authored
`duration` (inclusive), and is used only to prevent automatic voice pacing
from shrinking a shot below the time reserved for the animation. Longer
speech can still extend it; fixed pacing is unchanged. Do not copy authored
`duration` into every scene as a minimum: ordinary narration/dialogue needs
no floor. Reserve only the time needed to complete a visible action (e.g.,
walking or a handoff). Keep natural pauses (roughly 0.4–0.7 seconds across
ordinary cuts); review longer action holds instead of leaving idle silence.
The path and door
timings are scene fractions, not word-level narration alignment.

```sh
python render.py scripts/auto-scene-interaction.txt --output output/interaction.mp4 --plan-only
python render.py scripts/auto-scene-interaction.txt --output output/interaction.mp4
```

The second command requires the project's local Hindi voice backend; use
`--silent` for a visual-only preview or push the TXT to render with Indic-TTS
on GitHub Actions. Preview the generated `.plan.json` and `.story.json`.


## New characters by changing clothes (V0.6.1a, V0.6.1b)

A *look* is a new character made from a standard base. It changes the colours of the base's clothes, hair or skin and can add a print or head extras. Everything else stays the base's own: the joints, every action above, sitting and sleeping, held props, faces and lip sync. A look needs no new rigging and no code.

- Bases with a wardrobe: `char_std_grandmother`, `char_std_kid_boy`, and (V0.6.1b) `char_std_man`, `char_std_woman`, `char_std_girl`. The V0.6.1b bases were cut from the art of `char_father_village`, `char_teacher_female` and `char_kid_girl`, with no new painting.
- Ready looks:
  - `char_nani`: grandmother base, light sari, red border, white hair. The Hindi word `नानी` chooses her.
  - `char_padosan_amma`: grandmother base, green sari with buti, red border. The Hindi word `पड़ोसन` chooses her.
  - `char_kid_boy_b`: boy base, striped shirt, black shorts, black hair.
  - `char_kid_boy_c`: boy base, green shirt, khaki shorts, glasses.
  - V0.6.1b, man base: `char_kisan` (white kurta, red gamcha, white pagdi; `किसान`), `char_dukandar` (yellow kurta, black topi, glasses; `दुकानदार`, `सेठ`), `char_pujari` (saffron kurta, tilak, beard; `पुजारी`, `पंडित`), `char_dada` (white kurta, white hair, white beard, glasses; `दादा`, `नाना`).
  - V0.6.1b, woman base: `char_maa` (red sari with buti; `माँ`, `बहू`), `char_sabziwali` (green checked sari; `सब्ज़ीवाली`), `char_chachi` (purple sari, black hair; `चाची`, `बुआ`, `मौसी`).
  - V0.6.1b, girl base: `char_girl_b` (yellow choli, blue skirt with dots), `char_girl_c` (blue choli, pink skirt).
  - The bases themselves are chosen by `पिता`, `पापा`, `बाबा`, `चाचा` (man), `शिक्षिका`, `मैडम` (woman) and `लड़की`, `बेटी`, `बच्ची` (girl). `छात्रा` still chooses the school-uniform girl.
- Use a look in story JSON like any standard character: `{"asset": "char_nani", "id": "nani", ...}`.
- In Hindi text, a second or third named person of the same role gets the next look. For example, the second `लड़का` gets `char_kid_boy_b` and the third gets `char_kid_boy_c`. The list is `alternates` in `cartoon/story/hindi_roles.json`.
- To make a new look:
  1. See which materials the base has: `python tools/character_look.py masks char_std_grandmother`. The grandmother has `saree`, `border`, `jewelry`, `hair` and `skin`; the boy has `shirt`, `shorts`, `hair` and `skin`; the man has `kurta`, `dhoti`, `gamcha`, `hair` (with the moustache) and `skin`; the woman has `saree`, `border`, `jewelry`, `hair` and `skin`; the girl has `choli`, `skirt`, `border`, `hair` and `skin`.
  2. Add the look:

     ```sh
     python tools/character_look.py add char_meena_dadi --base char_std_grandmother --description "मीना दादी (नीली साड़ी)" --look '{"colors":{"saree":[40,70,160],"border":[230,190,80]},"print":{"on":"saree","pattern":"dots","color":[240,240,230]},"extras":[{"kind":"bindi"}]}'
     ```

     In PowerShell, put the look in a `.json` file and pass its path to `--look`. The command checks the look and draws its preview and the review sheet `output/qa/looks/<id>.png`. It also writes the registry entry and the voice. Look the sheet over before using the look.
  3. To choose the look from Hindi text, add its word to `hindi_roles.json`.
- Look fields:
  - `colors`: material → `[r, g, b]`. The base's shading stays: folds, shadows and outlines keep their light and dark.
  - `print`: `{"on": material, "pattern": "dots" | "buti" | "stripes" | "checks", "color": [r, g, b], "size": 0.4..2.5}`.
  - `extras`: any of `glasses`, `bindi`, `tilak`, `moustache`, `beard` (V0.6.1b), `topi` (Gandhi cap) and `pagdi` (turban), each with an optional `color`. A topi and a pagdi cannot be worn together. The extras sit on the head and move with it.
  - `beard` takes the hair colour unless it has its own `color`. It runs from the sideburns round the jaw, hangs a little below the chin and stays open over the lips, so the speaking mouth shows. It is made for the man base: on the boy, the woman or the grandmother it spreads over the hair beside the face.
- A base's materials are in its `wardrobe.json`, next to `character.json`, written once per base as colour ranges. Each material has `hue`, `sat`, `val` and `parts` (part names or patterns such as `upper_arm_*`), and optionally:
  - `min_width`: keep only bands at least 2×`min_width`+1 pixels wide (a sari border, not a necklace; hair, not the fringe along an outline);
  - `rows`: `[first, last]` canvas rows where the material can be (V0.6.1b: a gamcha above the waist, the dhoti seen through the kurta slits below it);
  - `exclude`: other materials taken out of this one; `spare_eyes`: keep the irises.
  - List `mouth_*` in `parts` for every material that reaches the lower face or the collar: the talking mouth sprites carry the jaw and collar, and leaving them out shows the old colour there while the character speaks. Use `rows` when the colour could also catch the lips or teeth.

  The registry pins the base's rig and wardrobe. If either changes, preflight says to run `python tools/character_look.py refresh <id>` and look again.
- Limits:
  - The body shape and the face stay the base's. A young woman cannot be made from the grandmother.
  - The kind of garment cannot change: no salwar from a sari, no kurta from a T-shirt.
  - Two looks of one base standing together have similar faces. Hair colour, glasses, a moustache or a beard tell them apart.
  - The sari and ghagra bases (`char_std_woman`, `char_std_girl`, `char_std_grandmother`) do not run; the planner keeps their default acting and says so.
  - White hair on the woman base leaves one darker eyebrow in the front view (that brow is drawn darker than the hair).
  - A base has to be approved first: `tools/rig_character.py` for new art, or `tools/convert_to_standard.py` for existing turnaround art.

## Three-quarter characters

- `char_school_boy`: स्कूल यूनिफॉर्म और बैग में बच्चे (gesture, talk, walk)
- `char_school_girl`: स्कूल यूनिफॉर्म और बैग में बच्चे (gesture, talk, walk)
- `char_mother_village`: माँ (शहरी और ग्रामीण) (talk, gesture)
- `char_grandfather`: दादाजी (चश्मा, छड़ी, सफेद धोती/कुर्ता) (talk)
- `char_farmer_male`: किसान (पगड़ी, गमछा, कुदाल) (walk, talk, gesture)
- `char_shopkeeper`: दुकानदार/लालाजी (बही-खाता के साथ) (gesture, talk, walk)
- `char_milkman`: दूधवाला (दूध के डिब्बे और साइकिल के साथ) (gesture, talk, walk)
- `char_teacher_male`: शिक्षक/शिक्षिका (gesture, talk, walk)
- `char_king`: राजा (मुकुट, शाही वस्त्र) (gesture, talk, walk)
- `char_queen`: रानी (gesture, talk, walk)
- `char_prince`: राजकुमार और राजकुमारी (gesture, talk, walk)
- `char_princess`: राजकुमार और राजकुमारी (gesture, talk, walk)
- `char_minister`: मंत्री/बीरबल जैसा बुद्धिमान पात्र (gesture, talk, walk)
- `char_sage_rishi`: ऋषि/मुनि (जटा, कमंडल, भगवा वस्त्र) (gesture, talk, walk)
- `char_pandit_pujari`: पंडित जी / पुजारी (gesture, talk, walk)
- `char_chudail_bridal`: दुल्हन के भेष में चुड़ैल (लाल जोड़ा, घूंघट, डरावना चेहरा) (gesture, talk, walk)
- `char_bhoot_ghost_female`: पारदर्शी उड़ती हुई महिला आत्मा (float, gesture, talk)
- `char_shadow_entity`: काली परछाई (Shadow Figure), सिर्फ चमकती लाल/सफेद आँखें (float, gesture, talk)
- `char_tantrik_dark`: अघोरी / काला तांत्रिक (काला चोगा, भस्म, खोपड़ी वाली छड़ी, रुद्राक्ष) (gesture, talk, walk)
- `char_good_ojha_baba`: भूत भगाने वाले अच्छे ओझा/पुजारी (भभूत/मंत्र) (gesture, talk, walk)

## Silent extras (`idle` only, no speech)

`char_teen_girl`, `char_mother_modern`, `char_lord_ram`, `char_lord_krishna`, `char_lord_shiva`, `char_lord_ganesha`, `char_lord_vishnu`, `char_lord_hanuman`, `char_goddess_sita`, `char_goddess_parvati`, `char_goddess_lakshmi`, `char_lord_jagannath`, `char_lord_balabhadra`, `char_goddess_subhadra`, `char_uncle_modern`, `char_aunt_modern`

## Night backgrounds

`bg_village_night`, `bg_haunted_haveli_ext`, `bg_haunted_haveli_hall`, `bg_dark_forest_fog`, `bg_cursed_banyan_tree`, `bg_abandoned_well_night`

## Day backgrounds

`bg_village_day`, `bg_village_well`, `bg_village_market`, `bg_farm_field`, `bg_farm_harvest_barn`, `bg_hut_interior`, `bg_pakka_house_veranda`, `bg_panchayat`, `bg_village_pond_ghat`, `bg_village_school_ext`, `bg_city_street`, `bg_modern_house_exterior`, `bg_modern_house_living`, `bg_modern_kitchen`, `bg_bedroom_kids`, `bg_school_classroom`, `bg_school_playground`, `bg_hospital_room`, `bg_shop_grocery`, `bg_forest_clearing`, `bg_river_bank`, `bg_royal_palace_exterior`, `bg_royal_court`, `bg_royal_garden`, `bg_temple_exterior`, `bg_temple_garbhagriha`, `bg_gurukul_ashram`, `bg_river_ghat_aarti`, `bg_heaven_swarg`, `bg_village_path`, `bg_village_kitchen`, `bg_jagannath_sanctum`

## Animals (`idle` or `walk` with `end_x`, no speech)

`ani_dog`, `ani_cat`, `ani_cow`, `ani_calf`, `ani_buffalo`, `ani_goat`, `ani_sheep`, `ani_donkey`, `ani_lion`, `ani_elephant`, `ani_monkey`, `ani_fox`, `ani_deer`

## Sounds (`sfx`)

`sfx_wind_howl`, `sfx_cricket_night`, `sfx_owl_hoot`, `sfx_creaking_door`, `sfx_thunder_crack`, `sfx_heartbeat_fast`, `sfx_ghost_whisper`, `sfx_ghungroo_anklet`, `sfx_glass_break`, `sfx_sudden_violin_screech`

## Conversational Hindi (V0.5.4b)

Write lines that the character would say out loud. Prefer “माँ, मैं स्कूल जा रहा हूँ।”
for everyday conversation. Put a comma where the actor would actually pause.
For a borrowed word, use the pronunciation you want in Devanagari.

```json
{
  "start": 0.4, "end": 3.5, "speaker": "dadi",
  "text": "अरे, तुम यहाँ कैसे?",
  "emotion": "surprised", "pause_after": 0.32
}
```

- Optional `emotion` values are `neutral`, `happy`, `scared`, `surprised`, `angry` and `sad`. Pitch, speed, emphasis and existing quiet breaks change on synthesized speech. This is an approximation of delivery. Recorded lines keep their original performance.
- Enable `"facial_animation": true` on a compatible standard actor. The speaking actor eases into the line's emotion during the measured audio interval and returns to the underlying expression afterwards. Omit `emotion` to keep the actor's normal beat expression.
- `pause_after` (0–2 seconds) overrides the gap before the next line within an auto-paced scene. Fixed scenes use the written slots. Optional `spoken_text` overrides the pronunciation for synthesis and lip-sync while preserving the original `text`. It also guides lip-sync with recorded audio.
- Keep the same actor ID and `settings.characterVoices` mapping across scenes. See [the two-scene conversation](scripts/voice-showcase.json). Indic-TTS stays the default. When running Kokoro, an explicit voice profile can select `hf_alpha` or `hf_beta` (female), `hm_omega` or `hm_psi` (male). Use a matching `gender` in the profile.

For example, add the following optional fields to a scene with an audio file you own.

```json
{
  "music": {"audio": "audio/bed.wav", "volume": 0.18, "duck": 0.24},
  "sfx_duck": 0.60
}
```

Use a 16-bit PCM WAV (mono or stereo, 8–96 kHz) inside the story directory.
The file plays once from the start of this scene with short fades. A long file
stops at the scene boundary. All three levels are fractions from 0 to 1.
During speech, music falls to the specified fraction of its volume and
effects fall to the `sfx_duck` fraction of their normal level. The narration
export stays free of music and effects.

### Optional local Kokoro setup

Use a separate Python 3.11–3.13 virtual environment with FFmpeg available.
Kokoro uses NumPy 2 and the pinned Indic environment uses NumPy 1.26.
The setup command downloads and verifies the model and voices once. Rendering
then works offline. GitHub Actions also offers `kokoro` in the voice menu.

```sh
python -m pip install -r requirements-kokoro.txt
python -m cartoon.voice.kokoro
python render.py scripts/voice-showcase.json --voice kokoro --output output/voice.mp4 --voice-plan-out output/voice-plan.json
```

## Scene environment (V0.5.4)

Add an optional `environment` object to an individual scene. Coordinates
refer to the background before the camera crop. The origin is the top left.
See [the five-scene example](scripts/environment-showcase.json).

```json
{
  "background": "bg_river_bank",
  "duration": 4,
  "camera": {"zoom": 1.09, "pan": -0.025},
  "environment": {
    "light": "morning", "light_from": "left", "shadows": 0.55,
    "wind": 0.36, "fog": 0.29, "foliage": "right",
    "water": [[0.003,0.495],[0.39,0.468],[0.685,0.46],[0.625,0.531],
              [0.52,0.575],[0.46,0.615],[0.215,0.661],[0.164,0.601],[0.003,0.55]]
  }
}
```

| Field | How to use it |
|---|---|
| `light` | `morning`, `noon`, `evening`, or `night`. Choose a matching background. Painted night art already contains night colours. |
| `light_from` | `left` (default) or `right`. The projected shadow falls in the opposite direction. |
| `shadows` | Projected silhouette strength from 0 to 1. Defaults to 0.55 with a light preset and 0 otherwise. The existing ground contact shadow remains. |
| `lamp` | Warm flickering pool of light, e.g. `[0.67,0.79,0.41]` for centre x, centre y, radius as a fraction of frame height. Place the lantern prop separately. |
| `foliage` | `left`, `right` or `both` adds swaying foreground branches with extra camera travel. Leave room above faces. |
| `wind` | -1 (left) through 1 (right), default 0.25. Affects the direction or speed of the environmental motion. |
| `rain`, `fog` | Independent strengths from 0 to 1. Both use near and distant layers. Rain also reduces sunlight. |
| `overcast` | V0.6.2: 0 to 1. Rain clouds turn the painted sky grey: blue sky and white clouds in the upper part of the background darken, while trees, roofs, people and props keep their colours. Use it with `rain` (0.8 with rain 0.6 looks like a monsoon shower) or alone for a cloudy day. Without it a scene renders as before. |
| `water` | Trace a simple polygon of 3–64 normalized [x,y] points around painted water. Keep banks, boats and flowers outside. Only this part of the background ripples. |
| `smoke` | `[x,y,rise]` for a plume behind the cast, e.g. `[0.142,0.414,0.35]` above the kitchen pot. Rise is a fraction of frame height. |

Positions are in 0–1. Radius and rise must be positive and at most 1.
Use a single time preset per scene. Leave `atmosphere.timeOfDay` unset or
at `day` when using `environment.light`. Avoid duplicate rain or fog in
`atmosphere.weather` or in explicit effects. The simple projected shadows
assume a flat floor and do not detect walls or furniture.

## Effects (`effects`, `intensity` 0-1)

`vfx_rain`, `vfx_snow`, `vfx_fire`, `vfx_smoke_dust`, `vfx_magic_sparkles`, `vfx_sunrays`, `vfx_confetti_celebration`, `vfx_water_splash`, `vfx_falling_leaves`, `vfx_heavy_fog_scroll`, `vfx_lightning_flash`, `vfx_flickering_light`, `vfx_vignette_dark`, `vfx_glitch_distortion`, `vfx_floating_embers`, `vfx_ghost_aura_mist`, `vfx_spider_webs_corner`, `vfx_screen_shake`

## Camera and scene transitions (V0.5.6)

V0.5.9: a held close-up shows no sliver of a neighbour. The camera slides,
or zooms a little closer or wider, until every visible character is either
fully in the frame or out of it. During a camera move, a character can still
cross the frame edge.

Choose one camera style per scene. Existing `zoom` and `pan` settings keep
their previous behavior. For two or more people talking or working together,
keep everyone in view throughout the scene with
`"camera":{"shots":[{"at":0,"type":"wide"}]}`. Space the actors so faces,
hands and shared objects remain visible as they move. Keep this framing
across speaker changes.

For an explicitly requested speaker close-up, `"camera":{"mode":"auto"}`
follows the speaking actor's current position using
the final audio times. It holds the framing through pauses up to 0.45 seconds
between consecutive lines with the same speaker and emotion. It eases back
to a group view between other turns. Narration,
silent renders, overlapping speakers and replies shorter than 1.35 seconds
stay wide. Sad or scared lines gradually move closer. Surprised or angry
lines start with a tighter framing and ease back.

V0.6.16: new TXT plans enable `settings.dialogueStaging: "front"`.
For new authored JSON, set the same option, for example:
```json
{"settings": {"dialogueStaging": "front"}}
```
A supported stationary group of 2–6 characters shares a full-body wide
shot. Standardized rigs face front; suitable continuous village rigs use
their available three-quarter view. Listeners shift their gaze toward the
active speaker, and talk gestures stop when their own measured dialogue
ends. A shallow arc separates large groups; preserve painted ground and
prop positions when authoring. Never assign one asset to two unrelated
roles when visually different looks are available. The TXT planner discovers
new approved wardrobe looks of the same standard base automatically, then
warns when the distinct look pool is exhausted.

Movement, seating, timed entrances, doorway and hand-prop/track scenes
keep their existing view and choreography; unsupported groups are not
automatically restaged. A solo speaker keeps automatic framing. Older
authored JSON without the option retains its camera/view behavior.
New wardrobe looks reuse the existing rig and are not independently
sculpted or differently proportioned characters.

In `bg_hut_interior`, adding a `prop_charpai` to the scene's `props` frames
the left part of the room to keep the painted bed out of view. The actual
seat, posture and actor coordinates stay unchanged.

For a planned move, use a sequence of framing keyframes. This example starts
wide, moves toward Tara, holds on her, then pans toward the right.

```json
{
  "camera": {
    "shots": [
      {"at":0, "type":"wide"},
      {"at":0.25, "type":"close", "target":"tara", "zoom":2.1},
      {"at":0.55, "type":"close", "target":"tara", "zoom":2.1},
      {"at":1, "type":"pan", "x":0.7, "y":0.45, "zoom":1.8}
    ]
  },
  "transition":{"type":"dissolve", "seconds":0.45}
}
```

- `at` is a fraction of the paced scene. Start at zero and increase up to 1.
  The last framing holds until the end. Repeat a framing to hold before a move.
- `wide` shows the full canvas. `close` tracks a scene actor ID or cast role.
  Omit its zoom to frame the upper body from the actor's height. `pan` takes
  a normalized center and zoom. Zoom ranges from 1 to 3. The crop stops at
  image edges, so a subject near an edge can remain off center.
- Set `transition` on the **incoming** scene after the first. Use
  `{"type":"cut"}` for a direct cut. A `dissolve` blends from the previous
  scene's final frame and a `wipe` reveals the next scene from left to right.
  Both take 0.08–2 seconds, default 0.45, capped at half the incoming scene.
  The audio timeline and frame count stay unchanged. Omit the field for the
  original dip to black.

See [the market, family dialogue and kitchen example](scripts/camera-showcase.json).

## Story cast and automatic acting (V0.5.5a)

Define any number of roles once per story. A role can be a registered
character asset ID or an object with `asset` and optional `voice_style`,
`gender` and `height`. Give the role its own ID, including for supporting
characters. Reserve `auto`, `male`, `female` and `narrator` for voice selection.

```json
{
  "title": "कहाँ गई चाबी?",
  "cast": {
    "bahu": "char_mother_village",
    "dada": {"asset":"char_grandfather", "voice_style":"buzurg"},
    "neha": {"asset":"char_school_girl", "voice_style":"bachchi"}
  },
  "scenes": [{
    "background":"bg_village_day", "duration":8, "mood":"neutral",
    "actors":[{"role":"dada"}, {"role":"bahu"}, {"role":"neha","height":0.62}],
    "speech":[
      {"speaker":"dada","addressed_to":"bahu","start":0.2,"end":3.4,"text":"मेरी चाबी खो गई।"},
      {"speaker":"neha","addressed_to":"dada","start":3.6,"end":7.7,"text":"ये रही!","emotion":"happy"}
    ]
  }]
}
```

- Omit the scene's `actors` to place speakers in first-speaking order followed
  by silent addressees. An explicit list controls left-to-right order, silent
  extras and scene membership. Mix role placements with existing asset-based
  actors. Override position, facing, height, actions or beats on each placement.
  Check spacing manually in crowds. Change the cast entry once to recast every scene.
- Cast dialogue uses explicit `emotion` first, then Hindi cues such as
  “शाबाश”, “बचाओ” or “खो गई”, then scene `mood` (default `neutral`). Both fields
  support the six delivery values. These local rules can miss sarcasm and context.
  Narration and manually placed non-cast actors keep their usual dialogue settings.
- Supported characters join a conversation automatically. Standard rigs use
  facial acting. Compatible village and legacy humans use speech emphasis
  and listening nods. An explicit actor or beat expression takes control of
  that actor's face for the scene. Recorded speech retains its performance.
- V0.5.9: every village and legacy human (`woman`, `elder`, `farmer_walk`)
  shows `happy`, `angry`, `sad`, `scared` and `surprised` (brows, eyelids,
  pupils, an open mouth for surprise) and looks at the speaker. Only the
  eye and mouth area changes; `neutral` is the untouched painting. Spirits
  keep their neutral face by design.
- The cast reads more emotion words, including stems, nukta spellings and
  negation (`घबराओ मत` stays neutral). A bare `क्या?!` is surprised.
- Fear trembles (a slow vibrato and a quiet loudness tremor) and surprise
  starts high and falls. Both are deterministic on synthesized speech.
- Inspect `asset-preflight.json` under `cast` for the selected emotion, actual
  facial mapping and `limited` flag per line. A rig can use a concerned or
  neutral face when it lacks an expression. Missing art blocks rendering.
  Assign available artwork to roles in JSON. The renderer does not generate
  new drawings or infer a cast directly from prose.

Examples include [a family](scripts/cast-family.json) and
[a royal court](scripts/cast-court.json).

## Conversations (V0.5.5)

List the participating actor IDs in the scene. Optionally set `addressed_to`
on a speech line to direct the speaker to one listener.

```json
{
  "conversation": ["meera", "dadi", "mohan"],
  "speech": [
    {"start":0.4, "end":3.8, "speaker":"mohan", "addressed_to":"meera", "text":"मीरा, ये तुम्हारी पतंग है?"},
    {"start":4, "end":7.8, "speaker":"meera", "text":"हाँ! कहाँ मिली तुम्हें?"}
  ]
}
```

Use at least two distinct IDs from the scene. The default addressee is the
previous different speaker, then the next different speaker, then the first
other participant in list order. Other listeners follow the current speaker.
Only the addressee can nod near the end of a line lasting at least 1.15 seconds.
Timing follows the paced audio. Narration and silent renders trigger no turns.

- For horizontal eye contact use a standard rig with `"facial_animation":true`.
  Use front views for a group. Stage side views facing each other. Eyes can
  shift inside the painted face but the character cannot turn around automatically.
- Continuous village humans with `"performance":"natural"` in the default
  three-quarter view use their existing talk and nod poses without pupil motion.
- Leave `conversation` and `addressed_to` out to keep the original performance.
  See [the full example](scripts/interaction-showcase.json).

## Standard character faces (V0.5.3)

Set `"facial_animation": true` on a compatible standard actor. Choose
`neutral`, `happy`, `angry`, `sad`, `scared` or `surprised` on the actor or a beat.
Omit the flag to keep the original rendering and expression checks.

```json
{
  "asset": "char_std_kid_boy", "id": "mohan",
  "x": 0.5, "y": 0.95, "height": 0.8, "character_view": "front",
  "facial_animation": true, "expression": "happy",
  "beats": [
    {"at": 0.35, "expression": "surprised"},
    {"at": 0.70, "expression": "sad"}
  ]
}
```

Each beat without an expression uses the actor's default. Allow 0.24 s for a
change. For dialogue, match the line's `speaker` to the actor's `id` and use
Devanagari text. Speech and chewing take priority over the resting mouth.
Gaze and blinks run automatically. Sleeping keeps the eyes closed.
See [the two-view dialogue example](scripts/facial-showcase.json).

## Working example

```json
{
 "title": "रात का मेहमान",
 "scenes": [
  {
   "background": "bg_village_night",
   "duration": 10,
   "actors": [
    {
     "asset": "char_kid_boy",
     "id": "chintu",
     "x": 0.34,
     "y": 0.96,
     "height": 0.66,
     "action": "talk",
     "character_view": "side",
     "facing": "right"
    },
    {
     "asset": "char_grandmother",
     "id": "dadi",
     "x": 0.64,
     "y": 0.97,
     "height": 0.82,
     "action": "talk",
     "character_view": "side",
     "facing": "left"
    }
   ],
   "sfx": [
    {
     "asset": "sfx_cricket_night",
     "at": 0
    },
    {
     "asset": "sfx_owl_hoot",
     "at": {
      "line": 1,
      "edge": "end"
     },
     "volume": 0.8
    }
   ],
   "speech": [
    {
     "start": 0.2,
     "end": 4.5,
     "speaker": "chintu",
     "text": "दादी, बाहर कौन खड़ा है?"
    },
    {
     "start": 4.8,
     "end": 9.5,
     "speaker": "dadi",
     "text": "दरवाज़ा मत खोलना बेटा!"
    }
   ]
  },
  {
   "background": "bg_dark_forest_fog",
   "duration": 7,
   "actors": [
    {
     "asset": "char_kid_boy",
     "id": "chintu",
     "x": 0.15,
     "y": 0.94,
     "height": 0.6,
     "action": "walk",
     "expression": "scared",
     "character_view": "auto",
     "walk_quality": "multi_view",
     "walk_path": {
      "start": 0.02,
      "end": 0.98,
      "points": [
       [
        0.15,
        0.94,
        0.6
       ],
       [
        0.75,
        0.94,
        0.6
       ]
      ]
     }
    }
   ],
   "effects": [
    {
     "asset": "vfx_heavy_fog_scroll",
     "intensity": 0.4
    }
   ],
   "sfx": [
    {
     "asset": "sfx_wind_howl",
     "at": 0
    }
   ],
   "speech": [
    {
     "start": 0.2,
     "end": 6.5,
     "speaker": "narrator",
     "text": "पर चिंटू नहीं माना, और अकेला ही जंगल की ओर चल पड़ा।"
    }
   ]
  },
  {
   "background": "bg_abandoned_well_night",
   "duration": 7,
   "actors": [
    {
     "asset": "char_bhoot_ghost_female",
     "id": "aatma",
     "x": 0.7,
     "y": 0.9,
     "height": 0.7,
     "action": "float",
     "end_x": 0.58,
     "facing": "left",
     "visibility": {
      "appear": [
       0.05,
       0.3
      ],
      "vanish": [
       0.8,
       0.97
      ]
     }
    },
    {
     "asset": "char_kid_boy",
     "id": "chintu",
     "x": 0.28,
     "y": 0.97,
     "height": 0.62,
     "action": "talk",
     "expression": "scared",
     "character_view": "side",
     "facing": "right"
    }
   ],
   "speech": [
    {
     "start": 0.2,
     "end": 6.5,
     "speaker": "aatma",
     "text": "डरो मत, मैं बस अपना घर ढूँढ रही हूँ।"
    }
   ]
  }
 ]
}
```
