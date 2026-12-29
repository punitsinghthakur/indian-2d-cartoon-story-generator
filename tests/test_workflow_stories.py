import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import workflow_stories as workflow


class WorkflowStoriesTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        Path("scripts").mkdir()
        self.title = "गाँव में पिशाच का साया"
        for name in (workflow.DEFAULT, self.title+".txt", self.title+".json", "दूसरी.txt"):
            (Path("scripts")/name).touch()

    def push(self, *names):
        with patch.object(workflow, "changed_paths", return_value=["scripts/"+n for n in names]):
            return workflow.select("push")

    def test_txt_only_never_picks_stale_json(self):
        self.assertEqual(self.push(self.title+".txt"), [self.title+".txt"])
        self.assertEqual(self.push("notes.md", "folder/nested.txt"), [workflow.DEFAULT])

    def test_pair_prefers_directed_story(self):
        self.assertEqual(self.push(self.title+".txt", self.title+".json"), [self.title+".json"])
        self.assertEqual(self.push(self.title+".json"), [self.title+".json"])
        self.assertEqual(workflow.select("workflow_dispatch", self.title+".txt"), [self.title+".txt"])

    def test_invalid_manual_paths(self):
        for name in ("", "../story.txt", "a/b.json", "x.md", "missing.txt", "a\nb.txt"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                workflow.select("workflow_dispatch", name)

    def test_new_branch_uses_parent_and_nul_delimited_names(self):
        parent = "1"*40
        with patch.object(workflow.subprocess, "check_output", side_effect=[
                ("2"*40+" "+parent).encode(), ("scripts/"+self.title+".txt\0").encode()]) as git:
            self.assertEqual(workflow.select("push", before="0"*40), [self.title+".txt"])
            cmd = git.call_args.args[0]
            self.assertIn(parent, cmd)
            self.assertIn("--diff-filter=AMT", cmd)
            self.assertIn("-z", cmd)

    def test_multicommit_push_fetches_previous_tip(self):
        before = "a"*40
        with patch.object(workflow.subprocess, "run") as run, patch.object(
                workflow.subprocess, "check_output", return_value=b"") as diff:
            run.return_value.returncode = 1
            self.assertEqual(workflow.select("push", before=before), [workflow.DEFAULT])
            self.assertIn("fetch", run.call_args.args[0])
            self.assertEqual(diff.call_args.args[0][-4:], [before, "HEAD", "--", "scripts/"])

    def test_two_stories_share_manifest_but_not_outputs(self):
        paths = ["scripts/"+self.title+".txt", "scripts/दूसरी.txt"]
        with patch.dict(os.environ, GITHUB_EVENT_NAME="push", VOICE="indictts"), patch.object(
                workflow, "changed_paths", return_value=paths) as changed, patch.object(
                workflow.subprocess, "run") as run:
            workflow.main("preflight")
            workflow.main("render")
            changed.assert_called_once()
            names = json.loads(workflow.MANIFEST.read_text(encoding="utf-8"))
            calls = [c.args[0] for c in run.call_args_list if c.args[0][1] == "render.py"]
            self.assertEqual(len(calls), 4)
            self.assertEqual([c[2:5] for c in calls[:2]], [c[2:5] for c in calls[2:]])
            self.assertEqual([Path(c[2]).name for c in calls[:2]], names)
            self.assertNotEqual(calls[0][4], calls[1][4])
