"""No external network or credentials. One test uses a temporary loopback server."""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from arescut import api, compile_job, render
from arescut.media import ff, probe, run, _media_env

ROOT = Path(__file__).resolve().parents[1]
EDIT = {"shots": [{"clips": [0], "frames": 30}]}
USAGE = {"prompt_tokens": 222, "completion_tokens": 24, "total_tokens": 246}


def answer(content=None, finish="stop", usage=USAGE, **extra):
    message = {"role": "assistant", "content": content if content is not None else json.dumps(EDIT)}
    message.update(extra)
    return json.dumps({"choices": [{"finish_reason": finish, "message": message}],
                       "usage": usage}).encode()


def cli(*args, env):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", "-m", "arescut", *args],
                          cwd=ROOT, capture_output=True, encoding="utf-8", timeout=90, env=env)


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.clip = "private-product.mp4"
        run([*ff(), "-f", "lavfi", "-i", "testsrc2=size=180x320:rate=30:d=1.6",
             "-c:v", "libx264", "-threads", "2", cls.root/cls.clip])
        run([*ff(), "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "1.5",
             cls.root/"private-voice.wav"])

    def setUp(self):
        secrets = {"OPENAI_API_KEY": "test-official", "ARESCUT_API_KEY": "test-gateway",
                   "ARESCUT_MODEL": "test-model", "ARESCUT_BASE_URL": api.OPENAI}
        env = patch.dict(os.environ, secrets)
        env.start()
        self.addCleanup(env.stop)
        transport = patch("arescut.api.http.client.HTTPSConnection")
        self.https = transport.start()
        self.addCleanup(transport.stop)
        self.reply = self.https.return_value.getresponse.return_value
        self.reply.status = 200
        self.reply.read.return_value = answer()
        self.brief = self.root/"private-brief.json"
        self.write()

    def write(self, **extras):
        data = {"clips": [{"file": self.clip, "label": "secret-label", "start": 0}],
                "title": "secret-title", **extras}
        self.brief.write_text(json.dumps(data), encoding="utf-8")

    def test_preview_has_no_paths_text_or_secrets(self):
        self.write(voice="private-voice.wav", captions=[dict(start=.2, end=.5, text="secret-cue")])
        preview = api.suggest(self.brief, pace="brisk", seconds=2, dry_run=True)
        self.assertEqual(preview["requests"], 0)
        self.assertEqual((preview["host"], preview["key_env"]), ("api.openai.com", "OPENAI_API_KEY"))
        payload = preview["request"]
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        data = json.loads(payload["messages"][1]["content"])
        self.assertEqual(data, dict(compile_job(self.brief).compact(), pace="brisk", target_frames=60))
        for item in ("private", "secret-", "test-official", "test-gateway", ".mp4", ".wav"):
            self.assertNotIn(item, json.dumps(preview))
        self.https.assert_not_called()
        self.assertNotIn("ARESCUT_API_KEY", _media_env())
        self.assertNotIn("OPENAI_API_KEY", _media_env())

    def test_preflight_blocks_invalid_or_fixed_briefs_and_short_audio(self):
        for data in (EDIT, {"cut_at": [1, 2]}, {"needs": ["tracking"]},
                     {"voice": "private-voice.wav"},
                     {"captions": [{"start": 0, "end": 1.5, "text": "secret"}]}):
            self.write(**data)
            with self.subTest(data=data), self.assertRaises(api.PlanningError):
                api.suggest(self.brief, seconds=1)
        self.write()
        for kwargs in ({"model": "bad\nid"}, {"seconds": 0}, {"seconds": True},
                       {"seconds": 121}, {"pace": "nonstandard"}, {"timeout": 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(api.PlanningError):
                api.suggest(self.brief, **kwargs)
        self.https.assert_not_called()

    def test_key_routing_and_exact_decision(self):
        result = api.suggest(self.brief, seconds=1)
        self.assertEqual(result["decision"], EDIT)
        self.assertEqual(result["usage"], USAGE)
        self.assertEqual(result["frames"], 30)
        call = self.https.return_value.request.call_args
        self.assertEqual(call.args, ("POST", "/v1/chat/completions"))
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer test-official")
        self.assertEqual(json.loads(call.kwargs["body"])["max_completion_tokens"], 2048)
        os.environ["ARESCUT_BASE_URL"] = "https://provider.example/custom/v1/"
        self.reply.read.return_value = answer(usage={"secret": 1, "prompt_tokens": "x",
                                                      "total_tokens": True})
        self.assertIsNone(api.suggest(self.brief)["usage"])
        call = self.https.return_value.request.call_args
        self.assertEqual(call.args, ("POST", "/custom/v1/chat/completions"))
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer test-gateway")
        self.assertEqual(json.loads(call.kwargs["body"])["max_tokens"], 2048)
        self.assertEqual(self.https.return_value.request.call_count, 2)

    def test_no_key_fallback_or_insecure_remote(self):
        os.environ.pop("ARESCUT_API_KEY")
        for url in ("https://provider.example", "https://api.openai.com:8080/v1",
                    "http://provider.example", "http://localhost.example/v1",
                    "https://user:pass@provider.example", "https://provider.example/?key=secret",
                    "https://provider.example/#fragment", "https://test:invalid", "file:///secret",
                    "http://[::1]:0/v1", "https://example.org/v1/chat/completions"):
            os.environ["ARESCUT_BASE_URL"] = url
            with self.subTest(url=url), self.assertRaises(api.PlanningError):
                api.suggest(self.brief)
        os.environ["ARESCUT_BASE_URL"] = api.OPENAI
        os.environ.pop("OPENAI_API_KEY")
        with self.assertRaisesRegex(api.PlanningError, "OPENAI_API_KEY"):
            api.suggest(self.brief)
        self.https.assert_not_called()

    def test_single_attempt_and_sanitized_failures(self):
        self.reply.read.return_value = b"private-server-message"
        for status in (301, 307, 401, 429, 503):
            self.reply.status = status
            with self.assertRaisesRegex(api.PlanningError, str(status)) as err:
                api.suggest(self.brief)
            self.assertNotIn("private", str(err.exception))
        self.reply.read.assert_not_called()
        self.https.return_value.request.side_effect = TimeoutError("test-official")
        with self.assertRaisesRegex(api.PlanningError, "timed out") as err:
            api.suggest(self.brief)
        self.assertNotIn("test-official", str(err.exception))
        self.assertEqual(self.https.return_value.request.call_count, 6)

    def test_untrusted_replies_never_become_commands_or_files(self):
        invalid = [b"[]", b"{}", b"bad", b"\xff", b"x"*(api.MAX_REPLY+1),
                   answer(finish="length"), answer(refusal="private"),
                   answer(tool_calls=[{"function": "private"}]), answer("private-brief.json"),
                   answer('{"shots":[],"shots":[{"clips":[0],"frames":30}]}'),
                   answer('{"shots":[{"clips":[0],"frames":30,"command":"private"}]}'),
                   answer('{"shots":[{"clips":[5],"frames":30}]}'),
                   answer('{"shots":[{"clips":[0],"frames":31}]}'),
                   answer('{"shots":[{"clips":[0],"frames":30}],"voice":"private.wav"}')]
        for raw in invalid:
            self.reply.read.return_value = raw
            with self.subTest(size=len(raw)), self.assertRaises(api.PlanningError) as err:
                api.suggest(self.brief, seconds=1)
            self.assertNotIn("private", str(err.exception))
        self.assertEqual(err.exception.usage, USAGE)

    def test_loopback_cli_to_verified_mp4(self):
        received = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                received.append((self.path, self.headers.get("Authorization"), json.loads(body)))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(answer() if len(received) == 1 else answer("private-server-error"))

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05})
            worker.start()
            try:
                env = dict(os.environ, ARESCUT_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1")
                decision = self.root/"output.json"
                original = self.brief.read_bytes()
                args = ("api", self.brief, "--seconds", "1", "--pace", "brisk")
                dry = cli(*args, "--dry-run", env=env)
                self.assertEqual(dry.returncode, 0, dry.stderr)
                self.assertIsNone(json.loads(dry.stdout)["key_env"])
                self.assertEqual(received, [])
                proc = cli(*args, "-o", decision, env=env)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(received, [("/v1/chat/completions", None, json.loads(dry.stdout)["request"])])
                self.assertEqual(json.loads(proc.stdout)["usage"], USAGE)
                self.assertEqual(json.loads(decision.read_text()), EDIT)
                self.assertEqual(self.brief.read_bytes(), original)
                render(self.brief, self.root/"local", 360, decision=decision)
                self.assertEqual(probe(self.root/"local/edit.mp4").frames, 30)
                for dest in (decision, self.brief, self.root/"not-json.txt"):
                    self.assertNotEqual(cli(*args, "-o", dest, env=env).returncode, 0)
                self.assertEqual(len(received), 1)
                invalid = self.root/"rejected.json"
                proc = cli(*args, "-o", invalid, env=env)
                self.assertNotEqual(proc.returncode, 0)
                self.assertFalse(invalid.exists())
                self.assertEqual(json.loads(proc.stderr)["usage"], USAGE)
                self.assertNotIn("private", proc.stderr + proc.stdout)
                self.assertEqual(len(received), 2)
            finally:
                server.shutdown()
                worker.join()

    def test_python_decision_and_default_caption_length(self):
        self.write(captions=[dict(start=0, end=.5, text="private")])
        before = compile_job(self.brief)
        preview = api.suggest(self.brief, dry_run=True)
        data = json.loads(preview["request"]["messages"][1]["content"])
        self.assertEqual(data["target_frames"], before.frames)
        self.reply.read.return_value = answer(usage=None)
        result = api.suggest(self.brief, seconds=1)
        self.assertIsNone(result["usage"])
        out = self.root/"from-python"
        report = render(self.brief, out, 360, decision=result["decision"])
        self.assertEqual(report["frames"], 30)
        self.assertTrue((out/"captions.srt").is_file())
        self.https.return_value.request.assert_called_once()
