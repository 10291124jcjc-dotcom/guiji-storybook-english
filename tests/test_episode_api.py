"""End-to-end offline checks for both formats and their video adapters."""
import io
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import episode, openrouter_models, video_api as api

ROOT = Path(__file__).resolve().parents[1]
RAIN = ROOT / "examples/rainy-cottage"
APPLE = ROOT / "examples/apple-stall"
MODELS = {"magi2": "magi-2", "magi2-cn": "magi-2", "kie": "magi-2/reference-to-video",
          "minimax": "MiniMax-H3", "openrouter": "bytedance/seedance-2.5"}


def client(provider, *options, base=RAIN):
    argv = ["api", "--provider", provider, "preview", "--model", MODELS[provider],
            "--episode", str(base / "episode.json"), "--image-map", str(base / "urls.example.json"),
            *options]
    with patch.object(sys, "argv", argv):
        args = api.arguments()
    return api.VideoAPI(api.load_profile(args), 60, 1), args


class EpisodeTests(unittest.TestCase):
    def setUp(self):
        self.data = episode.read_json(RAIN / "episode.json")

    def test_all_example_assets_and_urls(self):
        for base in [RAIN, APPLE]:
            data = episode.read_json(base / "episode.json")
            urls = episode.read_json(base / "urls.example.json")
            for key, name in episode.compile_episode(data)["images"].items():
                full = (base / name).resolve()
                self.assertTrue(full.is_file())
                self.assertEqual(urls[key].split("/main/")[1], full.relative_to(ROOT).as_posix())

    def test_active_references_and_timing(self):
        part = episode.compile_episode(self.data, "10:23")
        self.assertEqual(part["duration"], 13)
        self.assertEqual(list(part["images"]), ["guest", "host", "room", "props"])
        for value in ["0–3 秒", "10–13 秒", "衣钩", "参考图3·木屋室内", "Dry your hair."]:
            self.assertIn(value, part["prompt"])
        for value in ["Come inside", "快进来", "敲门", "雨夜屋外", "你学会了吗"]:
            self.assertNotIn(value, part["prompt"])

    def test_mcp_binding(self):
        ids = {"props": 81, "room": 72, "host": 63, "outside": 54, "guest": 45}
        plan = episode.compile_episode(self.data, ids=ids)
        task, = episode.mcp_task(plan, ids, "1080p")["tasks"]
        self.assertNotIn("resolution", episode.mcp_task(plan, ids)["tasks"][0])
        self.assertEqual([t["materialId"] for t in task["references"]], [45, 63, 54, 72, 81])
        self.assertEqual(task["duration"], 23)
        self.assertIn("@material:45 小红帽", task["prompt"])
        self.assertNotIn("参考图1", task["prompt"])
        for wrong in [dict(ids, props=45), dict(ids, room="12"), {}, dict(ids, wrong=10)]:
            with self.assertRaises(ValueError):
                episode.compile_episode(self.data, ids=wrong)

    def test_no_midshot_cut_or_unbound_speaker(self):
        for section in ["1:8", "10:6", "5:23"]:
            with self.assertRaises(ValueError):
                episode.compile_episode(self.data, section)
        self.data["shots"][1]["speaker"] = "narrator"
        with self.assertRaises(ValueError):
            episode.compile_episode(self.data)

    def test_both_remixes(self):
        for base, story, cast, expected, forbidden in [
            (RAIN, RAIN / "find-basket.json", None, "Where’s my basket?", "Dry your hair"),
            (APPLE, APPLE.parent / "sunny-scarf/story.json", APPLE.parent / "sunny-scarf/cast.json",
             "Where’s my scarf?", "苹果")]:
            data = episode.read_json(base / "episode.json")
            data.update(episode.read_json(story))
            if cast:
                data["refs"].update(episode.read_json(cast))
            plan = episode.compile_episode(data)
            self.assertIn(expected, plan["prompt"])
            self.assertNotIn(forbidden, plan["prompt"])
            self.assertEqual(len(plan["images"]), 4)


class VideoTests(unittest.TestCase):
    def test_sand_and_kie(self):
        for name, host, key in [("magi2", "api.sand.ai", "SAND_API_KEY"),
                                ("magi2-cn", "api.sandai.cn", "SAND_CN_API_KEY")]:
            c, a = client(name)
            self.assertEqual(c.auth["env"], key)
            self.assertEqual(api.origin(c.submit["url"]), (host, 443))
            body = c.request_payload(a)
            self.assertEqual((body["duration"], body["aspectRatio"], body["generateAudio"]), (23, "9:16", True))
            self.assertEqual(len(body["parts"]), 6)
            self.assertEqual(body["parts"][0]["type"], "text")
            self.assertTrue(body["parts"][1]["image"]["url"].endswith("girl.png"))
            self.assertNotIn("https://", json.dumps(api.redacted(body)))
        c, a = client("kie", base=APPLE)
        body = c.request_payload(a)["input"]
        self.assertEqual(body["duration"], 17)
        self.assertEqual(len(body["reference_image_urls"]), 4)

    def test_demo_url_after_cast_change_is_rejected(self):
        c, a = client("magi2")
        data = episode.read_json(a.episode)
        for role, ref in data["refs"].items():
            ref["image"] = str(RAIN / ref["image"])
        data["refs"]["guest"]["image"] = str(RAIN / "images/grandma.png")
        with tempfile.TemporaryDirectory() as tmp:
            a.episode = Path(tmp) / "episode.json"
            a.episode.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(api.AdapterError, "guest"):
                c.request_payload(a)

    def test_minimax_reject_full_and_accept_two_parts(self):
        c, a = client("minimax", "--resolution", "768P")
        with self.assertRaisesRegex(api.AdapterError, "15"):
            c.request_payload(a)
        for section, seconds, count in [("0:10", 10, 5), ("10:23", 13, 4)]:
            c, a = client("minimax", "--section", section, "--resolution", "768P")
            body = c.request_payload(a)
            self.assertEqual((body["duration"], len(body["content"])), (seconds, count + 1))
            self.assertTrue(all(i["role"] == "reference_image" for i in body["content"][1:]))
            self.assertEqual(body["response_format"], "task")

    def test_preflight_on_openrouter_run_only(self):
        c, a = client("openrouter")
        with patch.object(openrouter_models, "check_request", side_effect=ValueError("catalog mismatch")) as check:
            body = c.request_payload(a)
            check.assert_not_called()
            self.assertEqual(len(body["input_references"]), 5)
            a.command = "run"
            with self.assertRaisesRegex(api.AdapterError, "catalog mismatch"):
                c.request_payload(a)
            check.assert_called_once_with(body, None)

    def test_single_first_frame_and_model_default_audio(self):
        c, a = client("openrouter", "--image-mode", "first-frame", "--model-default-audio")
        with self.assertRaises(api.AdapterError):
            c.request_payload(a)
        a.episode = a.image_map = None
        a.prompt_file = APPLE / "prompt.txt"
        a.image_url = ["https://example.org/frame.jpg"]
        body = c.request_payload(a)
        self.assertNotIn("generate_audio", body)
        self.assertNotIn("input_references", body)
        self.assertEqual(body["frame_images"][0]["frame_type"], "first_frame")

    def test_submit_poll_mock_responses(self):
        url = "https://example.org/clip.mp4"
        sand = [{"id": "54"}, {"status": "processing"}, {"status": "succeeded", "output": {"videoUrl": url}}]
        responses = {
            "magi2": sand, "magi2-cn": sand,
            "minimax": [{"task_id": "54"}, {"task": {"status": "running"}},
                        {"task": {"status": "succeeded", "content": {"url": url}}}],
            "openrouter": [{"id": "54"}, {"status": "in_progress"},
                           {"status": "completed", "unsigned_urls": [url]}],
            "kie": [{"code": 200, "data": {"taskId": "54"}}, {"code": 200, "data": {"state": "waiting"}},
                    {"code": 200, "data": {"state": "success", "resultJson": json.dumps({"resultUrls": [url]})}}],
        }
        for name, replies in responses.items():
            c, a = client(name, "--section", "0:10", "--resolution", "768P") if name == "minimax" else client(name)
            with patch.object(c, "request_json", side_effect=replies) as request, patch.object(time, "sleep"):
                deadline = time.monotonic() + 60
                job = c.submit_task(c.request_payload(a), {}, deadline)
                self.assertEqual(job, "54")
                self.assertEqual(c.wait_for_video(job, {}, deadline), url)
                self.assertEqual([len(call.args) for call in request.call_args_list], [4, 3, 3])

    def test_resume_never_submits_and_keeps_previous_output(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "clip.mp4"
            argv = ["api", "--provider", "magi2", "resume", "--task-id", "123", "--output", str(path)]
            with patch.object(sys, "argv", argv), patch.object(sys, "stdout", io.StringIO()), \
                 patch.object(sys, "stderr", io.StringIO()), patch.object(api.VideoAPI, "headers", return_value={}), \
                 patch.object(api.VideoAPI, "submit_task") as submit, \
                 patch.object(api.VideoAPI, "wait_for_video", return_value="https://example.org/clip") as wait, \
                 patch.object(api.VideoAPI, "download") as download:
                self.assertEqual(api.main(), 0)
                path.write_bytes(b"original")
                self.assertEqual(api.main(), 1)
                self.assertEqual(path.read_bytes(), b"original")
                submit.assert_not_called()
                wait.assert_called_once()
                download.assert_called_once()

    def test_authenticated_download_rejects_untrusted_destination(self):
        c, _ = client("openrouter")
        with self.assertRaises(api.AdapterError):
            c.download("https://example.org/api/v1/videos/id", Path("never.mp4"), time.monotonic()+5)

    def test_legacy_template(self):
        argv = ["script", "--config", str(ROOT / "references/kie-magi2.example.json"), "preview",
                "--model", MODELS["kie"], "--prompt-file", str(APPLE / "prompt.txt")]
        for value in episode.read_json(APPLE / "urls.example.json").values():
            argv.extend(["--image-url", value])
        with patch.object(sys, "argv", argv), patch.object(sys, "stdout", io.StringIO()) as stream:
            self.assertEqual(api.main(), 0)
            data = json.loads(stream.getvalue())
            self.assertEqual(data["input"]["aspect_ratio"], "16:9")
            self.assertEqual(data["input"]["duration"], 17)
