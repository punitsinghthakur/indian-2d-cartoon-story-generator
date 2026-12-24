"""V0.5.0 auto-rig quality gate: every approved standardized character, plus
synthetic figures of very different proportions, re-inferred and posed in
every movement of the V0.5.1 action library, seated and lying included, and
(V0.5.2) holding every approved hand prop in the movements it is for."""
from cartoon.paths import PROJECT_ROOT
import argparse, json, math, shutil, sys, tempfile
from pathlib import Path

ROOT = PROJECT_ROOT
sys.path.insert(0, str(ROOT / 'tools'))
from cartoon.skeleton import auto_rig
from cartoon.skeleton import skeleton_rig as sk
from cartoon.skeleton import standard_character as sc
from synthetic_character import make_character

SYNTHETIC = (('char_qa_child', 'legs', dict(height=360, head=.30, upper_arm=.14, forearm=.12, thigh=.18, shin=.17)),
             ('char_qa_tall', 'legs', dict(height=600, head=.15, upper_arm=.19, forearm=.17, thigh=.26, shin=.24)),
             ('char_qa_sari', 'long_garment', dict(height=480)))


def audit():
    report = {'approved': {}, 'synthetic': {}}
    approved = sk.load_approved()
    assert not sk.PROBLEMS, sk.PROBLEMS
    assert approved, 'no approved standardized character'
    for name, rig in sorted(approved.items()):
        folder = sk.RIGS[name][1]
        assert auto_rig.build(folder) == {k: v for k, v in rig.items() if k != 'qa'} | {'status': 'draft'}, f'{name}: rig no longer matches its parts'
        qa = sk.qa_sweep(name)
        assert not qa['problems'], (name, qa['problems'])
        props, _ = sk.qa_props(name)
        assert not props['problems'], (name, props['problems'])
        report['approved'][name] = {**qa, 'prop_poses': props['poses']}
    tmp = Path(tempfile.mkdtemp())
    try:
        for name, body, kw in SYNTHETIC:
            folder, truth = make_character(tmp, name, body, accessory=True, **kw)
            rig = auto_rig.build(folder)
            auto_rig.write_json(folder / 'rig.json', rig)
            err = max(math.dist(rig['views'][v]['joints'][j], p) for v, js in truth.items() for j, p in js.items()
                      if j != 'neck' and not (j.startswith('ankle') and body == 'long_garment'))
            assert err <= 4, (name, err)
            sk.install(rig, folder)
            try:
                qa = sk.qa_sweep(name)
                props, _ = sk.qa_props(name)
            finally:
                sk.uninstall(name)
            assert not qa['problems'], (name, qa['problems'])
            assert not props['problems'], (name, props['problems'])
            report['synthetic'][name] = {'max_limb_joint_error_px': round(err, 2), **qa, 'prop_poses': props['poses']}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--report', type=Path)
    a = ap.parse_args()
    r = audit()
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text(json.dumps(r, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: {n: {x: v[x] for x in ('poses', 'prop_poses', 'min_overlap', 'max_foot_slip_px', 'min_connected')} for n, v in g.items()} for k, g in r.items()}, indent=1))
