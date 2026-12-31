"""Data-driven asset catalog, strict preflight, and missing-art production queue.

A registered ID is not a renderable asset: approval, installed media, compatible
renderer and action/expressions are checked separately. No low-quality image
placeholder or 3D render is substituted in a production export.
"""
from cartoon.paths import PROJECT_ROOT
import argparse
import collections
import hashlib
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import sys
from PIL import Image
from cartoon.scene.living_effects import LIVING_EFFECTS,DISTORTIONS

ROOT=PROJECT_ROOT
DEFAULT_MANIFEST=ROOT/"assetRegistry.json"
DEFAULT_ASSETS=ROOT/"assets"
KINDS={"background","character","animal","vehicle","prop","effect","ui","audio"}
ACTOR_TYPES={"character","animal"}
ACTIONS={"idle","walk","run","talk","sit","jump","hide","tremble","float","fight","pray","eat",
         "fly","swim","gesture","nod","bend","pet","crawl","fall","sleep","cry","laugh","chase",
         "pick","hold","give","carry","hug","cook","feed","transform","namaste","point","serve","drink","phone"}
EXPRESSIONS={"neutral","happy","sad","angry","shocked","crying","thinking","scared","evil_smile","sleeping","concerned","surprised"}
# Grip anchor on source prop PNG: center of the raised bucket handle.
HAND_PROPS={"prop_bucket_well":(.50,.035)}
HAND_PROP_SHA256={"prop_bucket_well":"914e7782b6bbf8391d62f7ca5e2e37a08fca239f756c1750d823d4b546e0daee"}
FIXED_DEVOTIONAL_ICONS={"char_lord_jagannath","char_lord_balabhadra","char_goddess_subhadra"}
# Preserve original orientation of devotional art: a mirror would swap
# traditional attributes (held conch/chakra, bow, trident, tilak, etc.).
DEVOTIONAL_ORIENTATION_LOCKED=FIXED_DEVOTIONAL_ICONS|{"char_lord_ram","char_goddess_sita","char_lord_krishna","char_lord_hanuman","char_lord_shiva","char_lord_ganesha","char_lord_vishnu","char_goddess_lakshmi","char_goddess_parvati"}
LEGACY_ACTORS={"farmer","woman","elder","calf","cow","pigeon"}
PROCEDURAL_EFFECTS={"vfx_rain","vfx_snow","vfx_heavy_fog_scroll","vfx_lightning_flash","vfx_vignette_dark"}|LIVING_EFFECTS
TIME_OF_DAY={"day","evening","night"}
WEATHER={"clear","rain","fog","snow"}
THEMES={"normal","magical","horror"}
ID_RE=re.compile(r"^[a-z][a-z0-9_]*$")
IMAGE_EXT={".png",".jpg",".jpeg",".webp"}
PREFIX_KIND={"bg":"background","char":"character","ani":"animal","bird":"animal","insect":"animal","creature":"animal","veh":"vehicle","prop":"prop","vfx":"effect","ui":"ui","sfx":"audio"}
KIND_FOLDER={"background":"backgrounds","character":"characters","animal":"animals","vehicle":"props","prop":"props","effect":"vfx","ui":"logos","audio":"audio"}
SUPPORTED={"background":{"background"},"static":ACTOR_TYPES|{"prop","vehicle","ui"},
           "legacy_actor":ACTOR_TYPES,"village_rig":{"character"},"stride_rig":{"character"},"domestic_rig":{"animal"},"wild_rig":{"animal"},"procedural_effect":{"effect"},
           "variant_rig":{"character"},"view_rig":{"character"},"skeleton_rig":{"character"},"procedural_audio":{"audio"},"unsupported":KINDS}
# V0.5.0 auto-rigged standardized characters: only the movements the shared
# skeleton library implements, never the village acting/prop actions.
SKELETON_VIEWS={"front","side","back","auto"}
# Actual implemented capabilities, not the aspirational master action list.
LEGACY_ACTIONS={
 "farmer":{"idle","walk","talk","gesture","nod","bend","pet"},
 "woman":{"idle","talk","gesture","nod"},"elder":{"idle","talk","nod"},
 "cow":{"idle","walk","nod"},"calf":{"idle","walk","nod"},"pigeon":{"idle","fly"},
}

class AssetPreflightError(ValueError):
    pass

LOOK_FOLDER="character_looks"   # V0.6.1a previews of looks (tools/character_look.py preview)

def skeleton_issues(a,root):
    """Reviewed rig and every hash-pinned part must be unchanged and loaded.
    A look (field "base") pins its base's rig and wardrobe instead."""
    from cartoon.skeleton import skeleton_rig as sk
    from cartoon.skeleton.standard_character import FOLDER
    if a.get("base"):return look_issues(a,root)
    i=a["id"];folder=Path(root)/FOLDER/i
    if not (folder/"rig.json").is_file():return ["rig.json is missing"]
    if sk.rig_sha(folder)!=a["rig_sha256"]:return ["rig changed after approval; run tools/rig_character.py rig and review again"]
    if i in sk.PROBLEMS:return [sk.PROBLEMS[i]]
    try:
        rig=sk.read_rig(folder);sk.verify_files(rig,folder)
    except (ValueError,KeyError,OSError) as exc:return [str(exc)]
    if rig.get("status")!="approved":return ["rig is not approved"]
    caps=rig["capabilities"]
    if not set(a["actions"])<=set(caps["actions"]) or not set(a["expressions"])<=set(caps["expressions"]):
        return ["registered movements exceed the rig's capabilities"]
    if i not in sk.RIGS:sk.install(rig,folder)
    return []

def look_issues(a,root):
    from cartoon.skeleton import looks, skeleton_rig as sk
    from cartoon.skeleton.standard_character import FOLDER, file_sha
    i,base=a["id"],a["base"];folder=Path(root)/FOLDER/base
    if not (folder/"rig.json").is_file():return [f"base {base} has no rig.json"]
    if sk.rig_sha(folder)!=a["rig_sha256"]:return [f"base {base} was rigged again after this look was approved; run tools/character_look.py refresh {i} and review"]
    if not (folder/looks.WARDROBE).is_file():return [f"base {base} has no {looks.WARDROBE}"]
    if file_sha(folder/looks.WARDROBE)!=a["wardrobe_sha256"]:return [f"{base}/{looks.WARDROBE} changed after this look was approved; run tools/character_look.py refresh {i} and review"]
    if base in sk.PROBLEMS:return [sk.PROBLEMS[base]]
    try:
        rig=sk.read_rig(folder);sk.verify_files(rig,folder)
        if rig.get("status")!="approved":return [f"base {base} is not approved"]
        if base not in sk.RIGS:sk.install(rig,folder)
        if i not in sk.RIGS:sk.install_look(i,base,a["look"])
    except (ValueError,KeyError,OSError) as exc:return [str(exc)]
    caps=rig["capabilities"]
    if not set(a["actions"])<=set(caps["actions"]) or not set(a["expressions"])<=set(caps["expressions"]):
        return ["registered movements exceed the base rig's capabilities"]
    return []

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def write_json(path,data):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def finite_number(x,low,high):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and low<=x<=high

class AssetRegistry:
    def __init__(self,manifest=DEFAULT_MANIFEST,assets_root=DEFAULT_ASSETS):
        self.manifest=Path(manifest);self.root=Path(assets_root).resolve()
        self.data=read_json(manifest);self.entries={};self.aliases={}
        if self.data.get("schema_version")!=1 or not isinstance(self.data.get("assets"),list):
            raise ValueError("Unsupported or invalid asset registry schema")
        for a in self.data["assets"]:
            if not isinstance(a,dict):raise ValueError("Asset entry must be an object")
            i=a.get("id");kind=a.get("type");mode=a.get("renderer")
            if not isinstance(i,str) or not ID_RE.fullmatch(i) or i in self.entries:
                raise ValueError(f"Invalid or duplicate asset ID: {i}")
            if kind not in KINDS or mode not in SUPPORTED or kind not in SUPPORTED[mode]:
                raise ValueError(f"{i}: invalid type/renderer")
            if a.get("status") not in {"planned","approved"}:raise ValueError(f"{i}: invalid status")
            if not isinstance(a.get("group"),str) or not ID_RE.fullmatch(a["group"]):
                raise ValueError(f"{i}: invalid asset group")
            for path in [a.get("file"),*a.get("dependencies",[])]:
                if path is not None:self.safe_path(path)
            if mode=="procedural_effect" and (i not in PROCEDURAL_EFFECTS or a.get("file") is not None):
                raise ValueError(f"{i}: unimplemented procedural effect")
            if mode=="legacy_actor":
                if a.get("legacy_actor") not in LEGACY_ACTORS or a.get("status")!="approved":
                    raise ValueError(f"{i}: invalid legacy actor")
                # The old renderer opens these exact source filenames internally.
                if a["file"]!=a["legacy_actor"]+".png":
                    raise ValueError(f"{i}: legacy actor file cannot be redirected")
                if not set(a.get("actions",[]))<=LEGACY_ACTIONS[a["legacy_actor"]]:
                    raise ValueError(f"{i}: unsupported legacy action")
            if mode=="village_rig":
                from cartoon.rigs.village_rig import ALL_PROFILES as PROFILES,capabilities,expressions
                if i not in PROFILES or a.get("status")!="approved" or a.get("file")!=PROFILES[i]["file"]:
                    raise ValueError(f"{i}: unknown or redirected village rig")
                if not set(a.get("actions",[]))<=capabilities(i) or not set(a.get("expressions",[]))<=expressions(i):
                    raise ValueError(f"{i}: unsupported village rig capabilities")
            if mode=="variant_rig":
                from cartoon.rigs.horror_cast import validate_look
                from cartoon.rigs.village_rig import ALL_PROFILES as PROFILES,capabilities
                if a.get("base") not in PROFILES or a["status"]!="approved" or a.get("file")!=PROFILES[a["base"]]["file"]:raise ValueError(f"{i}: a look needs an approved village rig base and its artwork")
                allowed=(capabilities(a["base"])&{"idle","talk","walk","gesture","nod"})|({"float"} if "spirit" in a.get("look",{}) else set())
                if "spirit" in a.get("look",{}):allowed-={"walk"}
                if not set(a.get("actions",[]))<=allowed or a.get("expressions")!=["neutral"]:raise ValueError(f"{i}: unsupported look capabilities")
                try:validate_look(a.get("look"))
                except (ValueError,TypeError,KeyError) as exc:raise ValueError(f"{i}: {exc}") from exc
            if mode=="view_rig":
                from cartoon.catalog.character_packs import load_approved
                packs=load_approved()
                if i not in packs or a["status"]!="approved" or a.get("file")!=packs[i]["views"]["front"]["file"] or not set(a.get("actions",[]))<={"idle","talk","walk"} or not set(a.get("expressions",[]))<={"neutral","scared"}:raise ValueError(f"{i}: invalid character pack entry")
            if mode=="skeleton_rig" and "base" in a:
                # V0.6.1a look: a standard base with changed clothes (skeleton/looks.py).
                sha=re.compile(r"[0-9a-f]{64}")
                if a.get("status")!="approved" or a.get("file")!=f"{LOOK_FOLDER}/{i}.png" or not isinstance(a.get("base"),str) or not isinstance(a.get("look"),dict) \
                        or not all(isinstance(a.get(k),str) and sha.fullmatch(a[k]) for k in ("rig_sha256","wardrobe_sha256")):
                    raise ValueError(f"{i}: a look needs approval, base, look, its preview {LOOK_FOLDER}/{i}.png and the base's rig and wardrobe hashes")
            elif mode=="skeleton_rig":
                from cartoon.skeleton.standard_character import FOLDER
                if a.get("status")!="approved" or a.get("file")!=f"{FOLDER}/{i}/preview.png" or not isinstance(a.get("rig_sha256"),str) or not re.fullmatch(r"[0-9a-f]{64}",a["rig_sha256"]):
                    raise ValueError(f"{i}: a skeleton rig entry needs approval, its preview and the reviewed rig hash")
            if mode=="skeleton_rig":
                from cartoon.skeleton.skeleton_motion import ACTIONS as SKELETON_ACTIONS
                if not set(a.get("actions",[]))<=set(SKELETON_ACTIONS) or not set(a.get("expressions",[]))<={"neutral","scared"}:
                    raise ValueError(f"{i}: unsupported skeleton rig capabilities")
            if mode=="procedural_audio":
                from cartoon.scene.sfx import MAKERS
                if i not in MAKERS or a.get("file") is not None:raise ValueError(f"{i}: unimplemented procedural sound")
            if "lighting" in a and (kind!="background" or a["lighting"]!="night"):raise ValueError(f"{i}: lighting supports night backgrounds only")
            if mode=="stride_rig":
                from cartoon.rigs.stride_rig import PROFILES as STRIDE_PROFILES,ART_SHA256 as STRIDE_SHA
                if i not in STRIDE_PROFILES or a["status"]!="approved" or a.get("file")!=STRIDE_PROFILES[i]["file"] or a.get("art_sha256")!=STRIDE_SHA[i] or set(a.get("actions",[]))!={"idle","walk"} or set(a.get("expressions",[]))!={"neutral"}:
                    raise ValueError(f"{i}: invalid or redirected stride rig")
            if mode=="domestic_rig":
                from cartoon.rigs.animal_rig import PROFILES,file
                if i not in PROFILES or a.get("status")!="approved" or a.get("file")!=file(i):
                    raise ValueError(f"{i}: unknown or redirected domestic rig")
                if not set(a.get("actions",[]))<={"idle","walk"} or set(a.get("expressions",[]))!={"neutral"}:
                    raise ValueError(f"{i}: unsupported domestic rig capabilities")
            if mode=="wild_rig":
                from cartoon.rigs.animal_rig import WILDLIFE,file
                from cartoon.rigs.rabbit_rig import FILE
                expected=({"idle","jump"} if i=="ani_rabbit" else {"idle","walk"})
                if (i not in WILDLIFE and i!="ani_rabbit") or a.get("status")!="approved" or a.get("file")!=(FILE if i=="ani_rabbit" else file(i)):
                    raise ValueError(f"{i}: unknown or redirected wildlife rig")
                if not set(a.get("actions",[]))<=expected or set(a.get("expressions",[]))!={"neutral"}:
                    raise ValueError(f"{i}: unsupported wildlife capabilities")
            if kind in ACTOR_TYPES:
                if not isinstance(a.get("actions"),list) or not a["actions"] or not set(a["actions"])<=ACTIONS:
                    raise ValueError(f"{i}: invalid actions")
                if not isinstance(a.get("expressions"),list) or not a["expressions"] or not set(a["expressions"])<=EXPRESSIONS:
                    raise ValueError(f"{i}: invalid expressions")
                if mode=="static" and (set(a["actions"])!={"idle"} or set(a["expressions"])!={"neutral"}):
                    raise ValueError(f"{i}: static actors support idle/neutral only; implement rig first")
            if i in FIXED_DEVOTIONAL_ICONS and a.get("status")=="approved" and (mode!="static" or a.get("idle_motion") is not None or a.get("rig_profile")!="fixed_devotional_icon"):
                raise ValueError(f"{i}: devotional statue/icon must stay fixed")
            if "idle_motion" in a and (a["idle_motion"]!="breathing" or kind not in ACTOR_TYPES or mode!="static"):
                raise ValueError(f"{i}: unsupported whole-cutout idle motion")
            if "prop_motion" in a:
                from cartoon.scene.ritual_prop_motion import PROFILES as MOTION_PROFILES
                if (a["prop_motion"]!="flame_flicker" or kind!="prop" or mode!="static" or a["status"]!="approved" or i not in MOTION_PROFILES or a.get("file")!=MOTION_PROFILES[i][0] or a.get("art_sha256")!=MOTION_PROFILES[i][-1]):
                    raise ValueError(f"{i}: unsupported or redirected prop motion")
            if "vehicle_motion" in a:
                from cartoon.scene.vehicle_motion import PROFILES as VEHICLE_PROFILES
                profile=VEHICLE_PROFILES.get(i)
                if (kind!="vehicle" or mode!="static" or a["status"]!="approved" or not profile or a.get("file")!=profile[0] or a.get("art_sha256")!=profile[-1] or a["vehicle_motion"]!=("rolling" if profile[2] else "translation")):
                    raise ValueError(f"{i}: unsupported or redirected vehicle motion")
            if a.get("gender") not in (None,"male","female"):raise ValueError(f"{i}: invalid voice gender")
            if "art_sha256" in a and (not isinstance(a["art_sha256"],str) or not re.fullmatch(r"[0-9a-f]{64}",a["art_sha256"])):
                raise ValueError(f"{i}: invalid reviewed artwork hash")
            self.entries[i]=a
        for i,a in self.entries.items():
            for alias in a.get("aliases",[]):
                if not isinstance(alias,str) or not ID_RE.fullmatch(alias) or alias in self.entries or alias in self.aliases:
                    raise ValueError(f"{i}: alias collision: {alias}")
                self.aliases[alias]=i
        self._install_looks()
        self._checks={}

    def _install_looks(self):
        """Looks are drawable as soon as the registry is read (render needs no
        preflight first). A missing or changed base is reported by inspect."""
        looks=[a for a in self.entries.values() if a["renderer"]=="skeleton_rig" and a.get("base")]
        if not looks:return
        from cartoon.skeleton import skeleton_rig as sk
        for a in looks:
            base=self.entries.get(a["base"])
            if not base or base["renderer"]!="skeleton_rig" or base.get("base"):
                raise ValueError(f"{a['id']}: base {a['base']} must be a registered standard character (not another look)")
            if a["base"] in sk.RIGS and a["id"] not in sk.LOOKS:
                try:sk.install_look(a["id"],a["base"],a["look"])
                except ValueError as exc:raise ValueError(f"{a['id']}: {exc}") from exc

    def safe_path(self,rel):
        if not isinstance(rel,str) or not rel or "\\" in rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError(f"Unsafe asset path: {rel}")
        p=(self.root/rel).resolve()
        if not p.is_relative_to(self.root):raise ValueError(f"Asset escapes root: {rel}")
        return p

    def resolve(self,name):
        if not isinstance(name,str):return None
        return self.entries.get(self.aliases.get(name,name))

    def entry(self,name):
        a=self.resolve(name)
        if a is None:raise AssetPreflightError(f"Unknown asset ID: {name}")
        return a

    def gender(self,name):
        return (self.resolve(name) or {}).get("gender","male")

    def install_dirs(self):
        dirs={self.safe_path(a["file"]).parent for a in self.entries.values() if a.get("file")}
        for d in dirs:d.mkdir(parents=True,exist_ok=True)
        return sorted(str(d.relative_to(self.root)) for d in dirs)

    def _file_issue(self,rel,transparent):
        path=self.safe_path(rel)
        if not path.is_file():return f"missing file: {rel}"
        if path.suffix.lower() not in IMAGE_EXT:return f"unsupported raster extension: {rel}"
        try:
            # verify full decoding, not just magic bytes; constrain dimensions.
            with Image.open(path) as im:
                if not 32<=im.width<=8192 or not 32<=im.height<=8192 or im.width*im.height>40_000_000:
                    return f"invalid dimensions: {rel}"
                im.verify()
            with Image.open(path) as im:
                im.load()
                if transparent:
                    lo,hi=im.convert("RGBA").getchannel("A").getextrema()
                    if lo!=0 or hi<128:return f"transparent cutout required: {rel}"
        except Exception as e:return f"invalid image: {rel} ({type(e).__name__})"
        return None

    def inspect(self,name):
        a=self.entry(name);i=a["id"]
        if i in self._checks:return self._checks[i]
        mode=a["renderer"];rel=a.get("file")
        if a["status"]!="approved":
            state="present_unapproved" if rel and self.safe_path(rel).is_file() else "planned"
            issues=["asset has not passed approval"]
        elif mode=="unsupported":
            state="not_implemented";issues=["renderer not implemented for this asset"]
        elif mode in ("procedural_effect","procedural_audio"):state="ready";issues=[]
        else:
            issues=["no registered file"] if not rel else []
            for p in ([rel] if rel else [])+a.get("dependencies",[]):
                issue=self._file_issue(p,a["type"]!="background")
                if issue:issues.append(issue)
            if a.get("art_sha256") and not issues and hashlib.sha256(self.safe_path(rel).read_bytes()).hexdigest()!=a["art_sha256"]:
                issues.append("art changed; explicit visual review and approval required")
            if mode=="village_rig" and not issues:
                from cartoon.rigs.village_rig import ART_SHA256
                if hashlib.sha256(self.safe_path(rel).read_bytes()).hexdigest()!=ART_SHA256[i]:
                    issues.append("art changed; measured rig must be re-registered and tested")
            if mode=="domestic_rig" and not issues:
                from cartoon.rigs.animal_rig import ART_SHA256
                if hashlib.sha256(self.safe_path(rel).read_bytes()).hexdigest()!=ART_SHA256[i]:
                    issues.append("art changed; measured animal gait must be re-registered")
            if mode=="wild_rig" and not issues:
                from cartoon.rigs.animal_rig import ART_SHA256
                from cartoon.rigs.rabbit_rig import ART_SHA256 as RABBIT_SHA256
                expected=RABBIT_SHA256 if i=="ani_rabbit" else ART_SHA256[i]
                if hashlib.sha256(self.safe_path(rel).read_bytes()).hexdigest()!=expected:
                    issues.append("art changed; wildlife motion must be re-registered")
            if mode=="skeleton_rig" and not issues:
                issues+=skeleton_issues(a,self.root)
            if i in HAND_PROP_SHA256 and not issues and hashlib.sha256(self.safe_path(rel).read_bytes()).hexdigest()!=HAND_PROP_SHA256[i]:
                issues.append("held prop art changed; grip socket must be re-registered")
            state="invalid" if issues else "ready"
        result={"id":i,"type":a["type"],"status":state,"file":rel,"renderer":mode,"issues":issues}
        self._checks[i]=result
        return result

    def stats(self):
        by_type={}
        for a in self.entries.values():
            row=by_type.setdefault(a["type"],{"registered":0,"ready":0,"planned":0,"present_unapproved":0,"invalid":0,"not_implemented":0})
            row["registered"]+=1
            row[self.inspect(a["id"])["status"]]+=1
        return {"project_version":self.data.get("project_version"),"registered":len(self.entries),
                "ready":sum(v["ready"] for v in by_type.values()),"not_ready":len(self.entries)-sum(v["ready"] for v in by_type.values()),"by_type":by_type}

    def prompt(self,a):
        i=a["id"];kind=a["type"];subject=i.split("_",1)[1].replace("_"," ")
        common=self.data["style"]
        if kind=="background":
            brief="Wide 16:9, detailed clean environment plate, no people/animals or text, grounded perspective, foreground/midground/background, leave room for story actors."
        elif kind in ACTOR_TYPES:
            brief="Original full-body isolated transparent PNG; neutral standing pose, all limbs visible, consistent 2D proportions, clean outlines, no text/no background. Also prepare separated body parts, reference views and correct rig joint anchors before approving non-idle actions."
        elif kind in {"prop","vehicle","ui"}:
            brief="Isolated transparent PNG, clean silhouette, perspective and palette consistent with the existing cartoon, no watermark or copyrighted logo; separate moving components if needed."
        elif kind=="audio":
            brief="Produce original or appropriately licensed WAV at a usable level; clean seamless ambience loop or isolated effect, no music/voice unless specified. Document license. Audio mixing is not implemented in V0.4.0."
        else:
            brief="Design a reusable 2D layer or deterministic procedural effect with transparent background and adjustable intensity; implement and validate renderer before approval."
        return {"id":i,"type":kind,"group":a["group"],"expected_file":a.get("file"),"description":a.get("description",""),
                "generation_prompt":f"{common} Subject: {subject}. {a.get('description','')} {brief}",
                "requires_manual_approval":True,"rig_profile":a.get("rig_profile")}

    def missing_prompts(self,report=None):
        required=None if report is None else {r["id"] for r in report["requirements"]}
        # Only emit actual artwork replacements for not-ready entries; capability
        # gaps in existing assets are separate engineering tasks.
        items=[self.prompt(a) for i,a in self.entries.items()
                if (required is None or i in required) and self.inspect(i)["status"]!="ready"]
        # A brand-new story request must not disappear from the production
        # queue merely because it was not in the original master list.
        if report:
            seen=set()
            for error in report["errors"]:
                i=error.get("asset")
                if error["code"]!="unknown_asset" or not isinstance(i,str) or not ID_RE.fullmatch(i) or i in seen:continue
                kind=PREFIX_KIND.get(i.split("_",1)[0])
                if not kind:continue
                seen.add(i)
                ext=".jpg" if kind=="background" else ".wav" if kind=="audio" else ".png"
                a={"id":i,"type":kind,"group":"custom","description":i.split("_",1)[1].replace("_"," "),
                   "file":f"{KIND_FOLDER[kind]}/custom/{i}{ext}"}
                item=self.prompt(a);item["registration_required"]=True;items.append(item)
        return items

    def approve(self,name,reviewed=False):
        """Explicit local approval for raster entries only after visual review.
        It never invents a rig or approves an unsupported renderer."""
        if not reviewed:raise ValueError("Manual asset review required; pass --reviewed after checking the artwork")
        entry=self.entry(name)
        if entry["renderer"] not in {"background","static"}:
            raise ValueError("Only new compatible raster assets can be approved by this command; other renderers need code/rig QA")
        if not entry.get("file"):raise ValueError("No registered media path")
        issues=[self._file_issue(p,entry["type"]!="background") for p in [entry["file"],*entry.get("dependencies",[])]]
        if any(issues):raise ValueError("; ".join(e for e in issues if e))
        digest=hashlib.sha256(self.safe_path(entry["file"]).read_bytes()).hexdigest()
        if entry["id"] in HAND_PROP_SHA256 and digest!=HAND_PROP_SHA256[entry["id"]]:
            raise ValueError("Held prop art changed; measure and QA its grip first")
        entry["art_sha256"]=digest
        entry["status"]="approved"
        # Write the same validated manifest without altering other entries.
        temp=self.manifest.with_suffix(self.manifest.suffix+".tmp")
        write_json(temp,self.data);temp.replace(self.manifest)
        self._checks.pop(entry["id"],None)
        return self.inspect(entry["id"])

    def preflight(self,story):
        if not isinstance(story,dict) or not isinstance(story.get("scenes"),list) or not story["scenes"]:
            raise AssetPreflightError("Story scenes must be a nonempty list")
        required={};errors=[];engineering=[]
        def issue(code,where,message,asset=None):
            e={"code":code,"location":where,"message":message}
            if asset is not None:e["asset"]=asset
            errors.append(e)
            if code in {"unsupported_action","unsupported_expression","unsupported_renderer","not_implemented"}:engineering.append(e)
        def need(name,kinds,where,action=None,expression=None):
            a=self.resolve(name)
            if a is None:
                issue("unknown_asset",where,f"Unknown asset ID: {name}",name);return None
            i=a["id"];r=required.setdefault(i,{**self.inspect(i),"uses":[]})
            r["uses"].append(where)
            if a["type"] not in kinds:issue("wrong_type",where,f"{i} is {a['type']}, expected {sorted(kinds)}",i)
            if r["status"]!="ready":issue(r["status"],where,f"{i}: {'; '.join(r['issues'])}",i)
            if action is not None and action not in a.get("actions",[]):
                issue("unsupported_action",where,f"{i}: action {action!r} is not implemented/approved",i)
            if expression is not None and expression not in a.get("expressions",[]):
                issue("unsupported_expression",where,f"{i}: expression {expression!r} is not implemented/approved",i)
            return a
        def prereqs(items,where):
            if not isinstance(items,list):issue("invalid_schema",where,"required_assets must be a list");return
            for j,name in enumerate(items):need(name,KINDS,f"{where}[{j}]")
        if "cast" in story or (isinstance(story.get("settings"), dict) and story["settings"].get("dialogueStaging") == "front"):
            from cartoon.story.cast import expand
            try:
                story = expand(story, self)
            except ValueError as exc:
                issue("invalid_cast", "cast", str(exc))
                story = {"scenes": []}
        prereqs(story.get("required_assets",[]),"required_assets")
        for si,s in enumerate(story["scenes"]):
            loc=f"scene[{si+1}]"
            if not isinstance(s,dict):issue("invalid_schema",loc,"Scene must be an object");continue
            need(s.get("background"),{"background"},loc+".background")
            if "minimum_duration" in s:
                if not finite_number(s["minimum_duration"],1.2,120) or not finite_number(s.get("duration"),s["minimum_duration"],120):
                    issue("invalid_duration",loc,"minimum_duration must be 1.2..duration seconds (up to 120)")
            if "camera" in s or "transition" in s:
                from cartoon.scene import camera
                try:
                    camera.validate(s, first=si == 0)
                except ValueError as exc:
                    issue("invalid_camera", loc, str(exc))
            from cartoon.voice.delivery import controls
            for line_no,line in enumerate(s.get("speech",[]) if isinstance(s.get("speech"),list) else []):
                if isinstance(line,dict):
                    try:controls(line)
                    except ValueError as exc:issue("invalid_voice",f"{loc}.speech[{line_no}]",str(exc))
            if "music" in s:
                from cartoon.voice.soundtrack import validate
                try:validate(s["music"])
                except ValueError as exc:issue("invalid_music",loc+".music",str(exc))
            if "sfx_duck" in s and not finite_number(s["sfx_duck"],0,1):
                issue("invalid_sfx",loc+".sfx_duck","sfx_duck must be 0..1")
            prereqs(s.get("required_assets",[]),loc+".required_assets")
            atmosphere=s.get("atmosphere",{})
            if "environment" in s:
                from cartoon.scene.environment import validate as validate_environment
                try:validate_environment(s["environment"],atmosphere)
                except ValueError as exc:issue("invalid_environment",loc+".environment",str(exc))
            if not isinstance(atmosphere,dict):
                issue("invalid_atmosphere",loc+".atmosphere","Atmosphere must be an object")
            else:
                for key,values in (("timeOfDay",TIME_OF_DAY),("weather",WEATHER),("theme",THEMES)):
                    if key in atmosphere and (not isinstance(atmosphere[key],str) or atmosphere[key] not in values):issue("invalid_atmosphere",loc+".atmosphere."+key,"Invalid value")
                if set(atmosphere)-{"timeOfDay","weather","theme"}:issue("invalid_atmosphere",loc+".atmosphere","Unknown atmosphere fields")
                weather=atmosphere.get("weather")
                weather_effect={"rain":"vfx_rain","fog":"vfx_heavy_fog_scroll","snow":"vfx_snow"}.get(weather) if isinstance(weather,str) else None
                if weather_effect:need(weather_effect,{"effect"},loc+".atmosphere.weather")
                if atmosphere.get("theme")=="horror":need("vfx_vignette_dark",{"effect"},loc+".atmosphere.theme")
            actors=s.get("actors",[])
            if not isinstance(actors,list):issue("invalid_schema",loc+".actors","actors must be a list");actors=[]
            from cartoon.story import conversation
            if "doorway" in s or "occluders" in s:
                from cartoon.scene import interaction
                try:
                    interaction.validate(s, actors)
                except (ValueError, TypeError, KeyError) as exc:
                    issue("invalid_interaction", loc, str(exc))
            try:
                conversation.validate(s, actors)
            except ValueError as exc:
                issue("invalid_conversation", loc, str(exc))
            for j,a in enumerate(actors):
                where=f"{loc}.actors[{j}]"
                if not isinstance(a,dict):issue("invalid_schema",where,"Actor must be an object");continue
                facial_mode=a.get("facial_animation",False)
                if not isinstance(facial_mode,bool):
                    issue("invalid_schema",where,"facial_animation must be true or false")
                    facial_mode=False
                ent=need(a.get("asset"),ACTOR_TYPES,where,a.get("action","idle"),None if facial_mode else a.get("expression","neutral"))
                skeleton=bool(ent) and ent["renderer"]=="skeleton_rig"
                view=a.get("character_view","side" if skeleton else "three_quarter")
                if facial_mode:
                    from cartoon.skeleton import facial, skeleton_rig as sk
                    if not skeleton or ent["id"] not in sk.RIGS:
                        issue("unsupported_expression",where,"facial_animation needs a standard skeleton rig")
                    else:
                        name=ent["id"]
                        views=sk.rig_of(name)["views"]
                        for side in (views if view=="auto" else [view]):
                            if side!="back" and side in views and not facial.compatible(sk.parts(name,side),side):
                                issue("unsupported_expression",where,f"{name}: incomplete facial layers in {side}",name)
                        ent={**ent,"expressions":list(facial.POSES)}
                        if a.get("expression","neutral") not in ent["expressions"] or view=="back":
                            issue("unsupported_expression",where,"Use a supported facial expression and a visible face",name)
                if ent and ent["renderer"]=="variant_rig":
                    if a.get("held_props") or s.get("prop_tracks"):issue("unsupported_action",where,"A horror look cannot hold props yet",ent["id"])
                    if a.get("action")=="float" and view=="auto":issue("unsupported_character_view",where,"Drifting spirits need an explicit view")
                    # Checks below describe the measured rig underneath the look.
                    ent={**self.entry(ent["base"]),"actions":ent["actions"],"expressions":ent["expressions"],"_spirit":"spirit" in ent["look"]}
                if "visibility" in a:
                    from cartoon.rigs.horror_cast import validate_visibility
                    try:
                        if not ent or "_spirit" not in ent:raise ValueError("visibility needs a horror look character")
                        validate_visibility(a["visibility"])
                    except (ValueError,TypeError) as exc:issue("invalid_visibility",where,str(exc))
                scared=a.get("expression")=="scared" or any(isinstance(b,dict) and b.get("expression")=="scared" for b in (a.get("beats") if isinstance(a.get("beats"),list) else []))
                if scared and view=="three_quarter":issue("unsupported_expression",where,"scared needs character_view front, side or auto",a.get("asset"))
                if ent and ent["renderer"]=="view_rig" and view=="three_quarter":issue("unsupported_character_view",where,"This character has front, side and back art only; set character_view")
                if skeleton:
                    try:
                        allowed=(set(ent.get("character_views",[]))|{"auto"})&SKELETON_VIEWS
                        if view not in allowed:raise ValueError(f"character_view must be one of {sorted(allowed)}")
                        if view=="auto" and not a.get("walk_path"):raise ValueError("Automatic direction requires walk_path")
                        if a.get("walk_quality") not in (None, "grounded"):
                            raise ValueError("Only grounded walk_quality is supported for standard rigs")
                    except ValueError as exc:issue("unsupported_character_view",where,str(exc))
                    # V0.5.1: posture, seat and per-view movement checks.
                    from cartoon.skeleton import skeleton_rig as sk; from cartoon.skeleton import seating
                    if ent["id"] in sk.RIGS:
                        for suffix,message in seating.story_issues(a,s,sk.rig_of(ent["id"])["capabilities"]):
                            issue("invalid_posture",where+suffix,message,ent["id"])
                        if a.get("posture","stand")!="stand" or any(isinstance(b,dict) and b.get("posture","stand")!="stand" for b in (a.get("beats") if isinstance(a.get("beats"),list) else [])):
                            for message in seating.check_art(self):issue("invalid_posture",where,message)
                if "character_view" in a and view!="three_quarter" and not skeleton:
                    from cartoon.views.character_views import PROFILES as TURNAROUND,validate_assets
                    try:
                        if view not in ("front","side","back","auto") or not ent or ent["id"] not in TURNAROUND or ent["renderer"] not in ("village_rig","view_rig"):
                            raise ValueError("Character view is not registered for this actor")
                        expected={k:{"file":v[0],"size":list(v[1]),"art_sha256":v[2]} for k,v in TURNAROUND[ent["id"]].items()}
                        if ent["renderer"]=="village_rig" and ent.get("turnaround_views")!=expected:raise ValueError("Turnaround registry metadata does not match measured profiles")
                        if a.get("action","idle") not in ("idle","walk","talk","float") or a.get("expression","neutral") not in ("neutral","scared") or any(a.get(k) for k in ("held_props","beats","performance")) or s.get("prop_tracks"):
                            raise ValueError("New views support only neutral/scared idle/talk/free walk, without props or acting cues")
                        if (a.get("action","idle")=="walk" or view=="auto") and not a.get("walk_path"):
                            raise ValueError("Multi-view walking/automatic direction requires walk_path")
                        if a.get("walk_quality") not in (None,"multi_view"):raise ValueError("Select multi_view quality for a turnaround, not a legacy walking rig")
                        validate_assets(ent["id"],self.root)
                    except (ValueError,TypeError,KeyError,OSError) as exc:issue("unsupported_character_view",where,str(exc))
                if "walk_quality" in a:
                    from cartoon.rigs.shoulder_profiles import SHOULDER_READY_IDS
                    from cartoon.rigs.village_rig import ARM_DEPTH_SIDES
                    from cartoon.rigs.village_shoulders import PROFILES as VILLAGE_SHOULDERS
                    from cartoon.rigs.village_gait import PROFILES as NATURAL_GAIT
                    quality=a["walk_quality"]
                    allowed=SHOULDER_READY_IDS|VILLAGE_SHOULDERS.keys() if quality=="full_shoulder" else SHOULDER_READY_IDS|ARM_DEPTH_SIDES.keys() if quality=="depth_layered" else NATURAL_GAIT.keys() if quality=="natural_gait" else ()
                    if quality=="grounded" and view=="side" and a.get("walk_path"):
                        from cartoon.skeleton.skeleton_rig import supports_grounded_walk
                        if skeleton and supports_grounded_walk(ent["id"]):
                            allowed={ent["id"]}
                    if quality=="multi_view":
                        from cartoon.views.character_views import PROFILES as TURNAROUND
                        allowed=TURNAROUND.keys() if view in ("front","side","back","auto") and a.get("walk_path") and a.get("action")=="walk" else ()
                    if not ent or ent["id"] not in allowed or "walk" not in ent.get("actions",[]) or (quality in ("full_shoulder","natural_gait") and ent["id"] in VILLAGE_SHOULDERS and (a.get("held_props") or s.get("prop_tracks") or a.get("action")!="walk")) or (quality=="natural_gait" and not a.get("walk_path")):
                        issue("unsupported_walk_quality",where,"grounded requires a side walk_path on char_std_man, char_std_kid_boy or their wardrobe looks; full_shoulder requires a verified shoulder rig; depth_layered requires a measured separate-arm depth rig; natural_gait requires a measured village gait with an unencumbered walk_path; multi_view requires a registered turnaround and free walk_path")
                if "walk_path" in a:
                    from cartoon.story.walk_path import validate as validate_walk_path
                    try:
                        if not ent or ent["type"]!="character" or ent["renderer"] not in ("stride_rig","village_rig","legacy_actor","view_rig","skeleton_rig") or "walk" not in ent.get("actions",[]):
                            raise ValueError("walk_path needs a verified human walking rig")
                        validate_walk_path(a)
                        if s.get("prop_tracks"):raise ValueError("walk_path cannot share a scene with prop_tracks until path-aware contact sockets are verified")
                    except (ValueError,TypeError,KeyError) as exc:issue("invalid_walk_path",where,str(exc))
                if "performance" in a:
                    from cartoon.rigs.village_rig import CONTINUOUS_HUMANS
                    supported = ent and (
                        (ent["renderer"] == "legacy_actor" and {"talk", "nod"} <= set(ent["actions"]))
                        or (ent["renderer"] == "village_rig" and ent["id"] in CONTINUOUS_HUMANS))
                    if a["performance"]!="natural" or not supported or a.get("held_props"):
                        issue("invalid_performance",where,"natural performance needs a supported person without held props")
                if ent and ent["id"] in DEVOTIONAL_ORIENTATION_LOCKED and a.get("facing","right")!="right":
                    issue("invalid_placement",where,"Devotional art has a locked original orientation; use the registered view",ent["id"])
                if ent and ent["renderer"] in {"static","stride_rig","domestic_rig","wild_rig"}:
                    if ent["renderer"]=="static" and a.get("end_x",a.get("x"))!=a.get("x"):issue("unsupported_action",where,"Static actor cannot translate as a walking rig",ent["id"])
                    actor_id=a.get("id",a.get("asset"))
                    for line in s.get("speech",[]):
                        if isinstance(line,dict) and (line.get("speaker")==actor_id or line.get("character")==actor_id or line.get("actor")==actor_id):
                            issue("unsupported_action",where,"Non-speaking actor cannot perform character dialogue",ent["id"])
                if ent and ent["renderer"] in {"village_rig","stride_rig","domestic_rig","wild_rig","skeleton_rig"} and a.get("end_x",a.get("x"))!=a.get("x") and a.get("action","idle") not in (("walk","float","run") if skeleton else ("walk","float")):
                    issue("unsupported_action",where,"Village rig translation requires a walk action",ent["id"])
                held=a.get("held_props",[])
                if not isinstance(held,list):issue("invalid_schema",where+".held_props","held_props must be a list");held=[]
                if skeleton and ent:
                    # V0.5.2: standardized characters hold any prop with an
                    # approved grip (assets/props/grips.json) in lead/other/both.
                    from cartoon.skeleton import prop_grip; from cartoon.skeleton import skeleton_rig as sk
                    held=[{**i,"asset":(self.entry(i.get("asset")) or {}).get("id",i.get("asset"))} if isinstance(i,dict) else i for i in held]
                    bl=[b for b in (a.get("beats") if isinstance(a.get("beats"),list) else []) if isinstance(b,dict)]
                    acts=sorted({a.get("action","idle")}|{b.get("action","idle") for b in bl})
                    kinds={a.get("posture","stand")}|{b.get("posture","stand") for b in bl}
                    from cartoon.skeleton.prop_handoff import tracks as skeleton_tracks
                    owner=any(isinstance(st,dict) and st.get("actor")==a.get("id",a.get("asset")) for _,tr in skeleton_tracks(s,self) for st in tr["states"])
                    if owner:
                        acts,kinds=[],{"stand"}   # V0.5.2b: free hands are checked beat by beat with the track props
                    if prop_grip.timed(held):   # V0.5.9: props held from one line until another
                        found=prop_grip.timed_held_issues(held,a,len(s.get("speech",[]) if isinstance(s.get("speech"),list) else []),not owner)
                    else:found=prop_grip.held_issues(held,acts,kinds)
                    for suffix,message in found:issue("invalid_prop",where+suffix,message,ent["id"])
                    if held and ent["id"] in sk.RIGS:
                        hv=sk.rig_of(ent["id"])["capabilities"].get("hold",[])
                        if not hv:issue("invalid_prop",where,"This rig predates hand props; run tools/rig_character.py rig and approve again",ent["id"])
                        elif view not in set(hv)|{"auto"}:issue("invalid_prop",where,f"Props are held in the {', '.join(hv)} views only",ent["id"])
                    if held:
                        for message in prop_grip.problems():issue("invalid_prop",where,message)
                    held=[]
                elif held and (not ent or ent["renderer"]!="village_rig" or "hold" not in ent.get("actions",[])):
                    issue("unsupported_action",where,"Hand attachments require an approved grip-capable village rig",a.get("asset"))
                used=set()
                for k,item in enumerate(held):
                    hp=f"{where}.held_props[{k}]"
                    if not isinstance(item,dict):issue("invalid_schema",hp,"Attachment must be an object");continue
                    prop=need(item.get("asset"),{"prop"},hp)
                    if prop and prop["id"] not in HAND_PROPS:issue("unsupported_action",hp,"Prop has no approved grip socket",prop["id"])
                    if "from" in item or "until" in item:issue("invalid_schema",hp,"from/until (held part of a scene) need a standardized character")
                    hand=item.get("hand")
                    if hand not in ("left","right") or hand in used:issue("invalid_placement",hp,"Unique left/right hand required")
                    else:used.add(hand)
                    if not finite_number(item.get("height"),.10,.40):issue("invalid_placement",hp,"Height must be .10 to .40 of actor height")
                beats=a.get("beats",[])
                if not isinstance(beats,list):issue("invalid_schema",where+".beats","beats must be a list");continue
                for k,b in enumerate(beats):
                    if not isinstance(b,dict):issue("invalid_schema",where+".beats","Beat must be an object");continue
                    if ent:
                        p=f"{where}.beats[{k}]"
                        if b.get("action","idle") not in ent.get("actions",[]):issue("unsupported_action",p,f"{ent['id']}: unsupported action {b.get('action')}",ent["id"])
                        if b.get("expression","neutral") not in ent.get("expressions",[]):issue("unsupported_expression",p,f"{ent['id']}: unsupported expression {b.get('expression')}",ent["id"])
                        if ent["renderer"]=="static" and b.get("end_x",a.get("x"))!=a.get("x"):issue("unsupported_action",p,"Static actor cannot move",ent["id"])
                        if ent["renderer"] in {"village_rig","stride_rig","domestic_rig","wild_rig","skeleton_rig"} and "end_x" in b and b.get("action","idle") not in (("walk","float","run") if skeleton else ("walk","float")):issue("unsupported_action",p,"Village rig beat destination requires walk",ent["id"])
            # Dynamic props are independently registered, not duplicated in
            # ordinary static/held props. Validate ownership and stage schema.
            from cartoon.story.prop_tracks import schema_errors,validate_contacts
            for field,message in schema_errors(s,self):issue("invalid_prop_track",loc+"."+field,message)
            tracks=s.get("prop_tracks",[])
            if isinstance(tracks,list):
                for j,tr in enumerate(tracks):
                    if isinstance(tr,dict):need(tr.get("asset"),{"prop"},f"{loc}.prop_tracks[{j}]")
            if tracks and not errors:
                try:validate_contacts(s,960,540,self)
                except (ValueError,KeyError,TypeError,IndexError) as exc:issue("prop_contact_mismatch",loc+".prop_tracks",str(exc))
            for field,kinds in (("props",{"prop","vehicle"}),("overlays",{"ui"}),("effects",{"effect"}),("sfx",{"audio"})):
                items=s.get(field,[])
                if not isinstance(items,list):issue("invalid_schema",loc+"."+field,field+" must be a list");continue
                for j,item in enumerate(items):
                    where=f"{loc}.{field}[{j}]"
                    name=item if isinstance(item,str) else item.get("asset") if isinstance(item,dict) else None
                    ent=need(name,kinds,where)
                    if field=="sfx":
                        from cartoon.scene.sfx import validate as validate_sfx
                        try:validate_sfx(item,s)
                        except (ValueError,TypeError) as exc:issue("invalid_sfx",where,str(exc))
                    if field in {"props","overlays"}:
                        if not isinstance(item,dict) or not all(finite_number(item.get(k),0,1) for k in ("x","y","height")) or item.get("height",0)<=0 or item.get("layer","behind") not in {"behind","front"}:
                            issue("invalid_placement",where,"x, y, height (0..1) required; layer behind/front")
                        if isinstance(item,dict) and "motion" in item:
                            m=item["motion"]
                            if field!="props" or not ent or ent.get("vehicle_motion") not in ("rolling","translation"):
                                issue("invalid_vehicle_motion",where,"motion requires an approved vehicle profile")
                            elif not isinstance(m,dict) or set(m)!={"end_x","start","end"} or not all(finite_number(m.get(k),0,1) for k in ("end_x","start","end")) or m["start"]>=m["end"] or not finite_number(item.get("x"),0,1) or m["end_x"]==item["x"]:
                                issue("invalid_vehicle_motion",where,"motion requires a different end_x and increasing start/end scene fractions in 0..1")
                            elif "facing" in item and item["facing"]!=("right" if m["end_x"]>item["x"] else "left"):
                                issue("invalid_vehicle_motion",where,"facing must match vehicle travel direction")
                    elif field=="effects" and isinstance(item,dict):
                        if set(item)-{"asset","intensity","region","window","layer"}:issue("invalid_effect",where,"Unknown effect fields")
                        if not finite_number(item.get("intensity",.6),0,1):issue("invalid_effect",where,"intensity must be 0..1")
                        layer=item.get("layer","front")
                        if layer not in ("behind","front"):issue("invalid_effect",where,"layer must be behind or front")
                        if "region" in item:
                            r=item["region"]
                            if not isinstance(r,list) or len(r)!=4 or not all(finite_number(x,0,1) for x in r) or r[2]<=0 or r[3]<=0 or r[0]+r[2]>1+1e-9 or r[1]+r[3]>1+1e-9:
                                issue("invalid_effect",where,"region must be [x,y,width,height] inside the canvas")
                        if "window" in item:
                            w=item["window"]
                            if not isinstance(w,list) or len(w)!=2 or not all(finite_number(x,0,1) for x in w) or w[0]>=w[1]:
                                issue("invalid_effect",where,"window must be increasing scene fractions in 0..1")
                        if ent and ent["id"] in DISTORTIONS and ("region" in item or layer!="front"):
                            issue("invalid_effect",where,"camera distortions only support full-frame front placement")
        return {**({"cast": story["_cast_report"]} if "_cast_report" in story else {}),
                "ready_to_render":not errors,"requirements":list(required.values()),"errors":errors,
                "engineering_tasks":engineering,"summary":{"unique_assets":len(required),"errors":len(errors),
                "ready_assets":sum(x["status"]=="ready" for x in required.values())}}

    def assert_ready(self,story):
        report=self.preflight(story)
        if not report["ready_to_render"]:
            messages=[f"{e['location']}: {e['message']}" for e in report["errors"]]
            raise AssetPreflightError("Asset preflight blocked render:\n"+"\n".join(messages)+"\nRun python asset_registry.py preflight STORY --report output/asset-preflight.json --prompts output/missing_assets_prompts.json")
        return report

@lru_cache(maxsize=1)
def registry():
    return AssetRegistry()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,default=DEFAULT_MANIFEST);p.add_argument("--assets-root",type=Path,default=DEFAULT_ASSETS)
    sub=p.add_subparsers(dest="cmd",required=True)
    stats=sub.add_parser("stats");stats.add_argument("--report",type=Path)
    sub.add_parser("init-folders")
    approve=sub.add_parser("approve");approve.add_argument("asset");approve.add_argument("--reviewed",action="store_true")
    pre=sub.add_parser("preflight");pre.add_argument("story",type=Path);pre.add_argument("--report",type=Path);pre.add_argument("--prompts",type=Path)
    exp=sub.add_parser("export-missing");exp.add_argument("--output",type=Path,required=True);exp.add_argument("--story",type=Path)
    args=p.parse_args();r=AssetRegistry(args.manifest,args.assets_root)
    if args.cmd=="stats":
        result=r.stats()
        if args.report:write_json(args.report,result)
    elif args.cmd=="init-folders":result={"directories":r.install_dirs()}
    elif args.cmd=="approve":result=r.approve(args.asset,args.reviewed)
    elif args.cmd=="preflight":
        result=r.preflight(read_json(args.story))
        if args.report:write_json(args.report,result)
        if args.prompts:write_json(args.prompts,r.missing_prompts(result))
    else:
        report=r.preflight(read_json(args.story)) if args.story else None
        items=r.missing_prompts(report);write_json(args.output,items);result={"exported":len(items),"output":str(args.output)}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if args.cmd=="preflight" and not result["ready_to_render"]:return 2
    return 0

if __name__=="__main__":sys.exit(main())
