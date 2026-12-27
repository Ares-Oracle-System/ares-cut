"""Integration tests only generate synthetic media in a temporary directory."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from arescut import compile_job, render
from arescut.media import probe

ROOT = Path(__file__).resolve().parents[1]


def cli(*args, ok=True):
    p = subprocess.run([sys.executable, "-B", "-X", "utf8", "-m", "arescut", *args],
                       cwd=ROOT, capture_output=True, timeout=180, encoding="utf-8")
    if (p.returncode == 0) != ok:
        raise AssertionError((p.returncode, p.stdout, p.stderr))
    return p


class Agent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.demo = cls.root/"private project"
        cls.result = json.loads(cli("demo", "-o", cls.demo).stdout)
        cls.brief = cls.demo/"brief.json"
        cls.data = json.loads(cls.brief.read_text(encoding="utf-8"))

    def save(self, data, name="other.json"):
        path = self.demo/name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_demo_export_and_replay(self):
        self.assertEqual(self.result["frames"], 282)
        result = probe(self.demo/"edit.mp4")
        self.assertEqual((result.width, result.height, result.rate, result.audio), (360, 640, "30/1", False))
        self.assertEqual(result.duration, 9.4)
        report = json.loads((self.demo/"report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["timeline"], compile_job(self.brief).summary()["timeline"])
        cli("demo", "-o", self.demo, ok=False)

    def test_decision_render(self):
        decision = ROOT/"examples"/"decision.json"
        dest = self.root/"other edit"
        p = cli("render", self.brief, "--decision", decision, "-o", dest, "--width", "360")
        self.assertEqual(json.loads(p.stdout)["frames"], 150)
        self.assertEqual(probe(dest/"edit.mp4").duration, 5)
        self.assertEqual(self.data, json.loads(self.brief.read_text(encoding="utf-8")))

    def test_summary_is_closed_vocabulary(self):
        path = self.save(dict(self.data, title="SECRET", needs=["SECRET"],
                              captions=[dict(start=.2, end=1, text="SECRET")]))
        p = cli("summary", path)
        reply = json.loads(p.stdout)
        self.assertEqual(reply["route"], "review")
        self.assertFalse(reply["can_decide"])
        self.assertEqual(reply["timeline"][3], [120, 54, [2, 0, 1]])
        self.assertEqual(reply["clips"][0], [0, 0, 2400, 1])
        for word in ("SECRET", "private", "media", ".mp4", str(self.root)):
            self.assertNotIn(word, p.stdout + p.stderr)
        error = cli("summary", self.root/"SECRET.json", ok=False)
        self.assertNotIn("SECRET", error.stdout + error.stderr)

    def test_decisions_cannot_add_files_commands_or_override_locks(self):
        shot = {"clips": [0], "frames": 20}
        for bad in [{"shots": [shot], "voice": "other.wav"}, {"shots": [shot], "needs": []},
                    {"shots": [dict(shot, command="external")]}, {"shots": [dict(shot, clips=[True])]},
                    {"shots": [dict(shot, clips=[7])]}, {"shots": []}, {"shots": [dict(shot, frames=5)]},
                    {"shots": [dict(shot, transition="push")]}, {"shots": [dict(shot, look="unknown")]},
                    {"shots": [dict(shot, frames=900)]*5}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compile_job(self.brief, decision=self.save(bad))
        decision = self.save({"shots": [shot]}, "decision.json")
        for lock in ({"cut_at": [1, 2, 3, 4, 5, 6]}, {"shots": [shot]}):
            path = self.save(dict(self.data, **lock))
            self.assertFalse(compile_job(path).compact()["can_decide"])
            with self.assertRaisesRegex(ValueError, "locked"):
                compile_job(path, decision=decision)
        path = self.save(dict(self.data, needs=["tracking"]))
        with self.assertRaisesRegex(ValueError, "review"):
            render(path, self.root/"blocked", 360, decision=decision)
        self.assertFalse((self.root/"blocked").exists())

    def test_duplicate_fields_and_file_limit(self):
        path = self.root/"test.json"
        for text in ('{"shots":[],"shots":[]}', " "*256001, "["*2000 + "]"*2000):
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                compile_job(self.brief, decision=path)

    def test_batch_continues_after_invalid_brief(self):
        path = self.save(dict(clips=["media/0.mp4"], template="paper",
                              shots=[dict(clips=[0], frames=12, look="cover")]))
        dest = self.root/"group"
        p = cli("batch", self.root/"absent.json", path, "-o", dest, "--width", "360", ok=False)
        self.assertEqual([json.loads(line)["ok"] for line in p.stdout.splitlines()], [False, True])
        self.assertEqual(probe(dest/"02-other"/"edit.mp4").frames, 12)
