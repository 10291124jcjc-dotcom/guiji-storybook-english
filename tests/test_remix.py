"""Offline remix checks. The base episode and its images are the only example inputs."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import episode, remix


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "examples/rainy-cottage/episode.json"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")
    return path


class RemixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Keep input and output on the temp volume, even if the checkout is elsewhere.
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.base = cls.root / "原集/episode.json"
        cls.source = episode.read_json(BASE)
        write(cls.base, cls.source)
        for ref in cls.source["refs"].values():
            dest = cls.base.parent / ref["image"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(BASE.parent / ref["image"], dest)

    def setUp(self):
        home = self.root / self._testMethodName
        self.story = home / "story.json"
        self.cast = home / "定妆/cast.json"
        self.output = home / "下一集/episode.json"
        self.guest = dict(name="访客", look="红斗篷", image="访客.png", voice="清亮童声")
        self.new_story = {
            "title": "找篮子", "sound": "保留脚步声", "ratio": "16:9",
            "shots": [{"end": 5, "action": "{guest}拿起{props}中的篮子。", "speaker": "guest",
                       "en": "Here it is!", "zh": "在这里！"}],
        }
        write(self.story, self.new_story)
        write(self.cast, {"guest": self.guest})
        shutil.copyfile(self.base.parent / "images/girl.png", self.cast.parent / "访客.png")

    def test_both_via_cli(self):
        subprocess.run([sys.executable, str(ROOT / "scripts/remix.py"), str(self.base),
                        "--story", str(self.story), "--cast", str(self.cast),
                        "--output", str(self.output)], check=True, capture_output=True)
        data = episode.read_json(self.output)
        self.assertEqual(data["shots"], self.new_story["shots"])
        self.assertEqual(data["look"], self.source["look"])
        self.assertEqual(data["ratio"], "16:9")
        plan = episode.compile_episode(data)
        self.assertEqual(plan["duration"], 5)
        self.assertIn("访客", plan["prompt"])
        self.assertNotIn("小红帽", plan["prompt"])
        self.assertEqual(set(plan["images"]), {"guest", "props"})
        for key, ref in data["refs"].items():
            original = self.base.parent / self.source["refs"][key]["image"]
            expected = self.cast.parent / "访客.png" if key == "guest" else original
            self.assertFalse(Path(ref["image"]).is_absolute())
            self.assertEqual((self.output.parent / ref["image"]).resolve(), expected.resolve())
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])
        self.assertEqual(episode.read_json(self.base), self.source)

    def test_story_only_and_no_overwrite(self):
        remix.remix_episode(self.base, self.output, story=self.story)
        self.assertEqual(episode.read_json(self.output)["title"], "找篮子")
        saved = self.output.read_bytes()
        with self.assertRaises(FileExistsError):
            remix.remix_episode(self.base, self.output, cast=self.cast)
        self.assertEqual(saved, self.output.read_bytes())

    def test_cast_only_preserves_script_and_allows_props_and_sets(self):
        write(self.cast, {key: dict(name=key, look="替换", image="访客.png")
                          for key in ("room", "outside", "props")})
        remix.remix_episode(self.base, self.output, cast=self.cast)
        data = episode.read_json(self.output)
        self.assertEqual(data["shots"], self.source["shots"])
        self.assertEqual(data["refs"]["room"]["look"], "替换")
        self.assertEqual(len(episode.compile_episode(data)["images"]), 5)

    def test_bad_replacements_leave_no_file(self):
        for cast in ({"typo": self.guest}, {"guest": dict(self.guest, image="missing.png")},
                     {"guest": {k: v for k, v in self.guest.items() if k != "voice"}},
                     {"host": {"name": "仅名字"}}, {}):
            with self.subTest(cast=cast), self.assertRaises(ValueError):
                remix.remix_episode(self.base, self.output, cast=write(self.cast, cast))
            self.assertFalse(self.output.exists())

    def test_story_requires_all_fields_and_valid_shots(self):
        for story in ({"title": "缺段落"}, dict(self.new_story, refs={}),
                      dict(self.new_story, shots=[{"end": 2, "action": "{unknown}"}])):
            with self.subTest(story=story), self.assertRaises(ValueError):
                remix.remix_episode(self.base, self.output, story=write(self.story, story))
        with self.assertRaises(ValueError):
            remix.remix_episode(self.base, self.output)
        self.assertFalse(self.output.exists())

    def test_cross_drive_error(self):
        with patch.object(remix.os.path, "relpath", side_effect=ValueError("different drives")):
            with self.assertRaisesRegex(ValueError, "--copy-images"):
                remix.remix_episode(self.base, self.output, cast=self.cast)
        self.assertFalse(self.output.exists())

    def test_copy_images_cli_across_drives_and_duplicate_basenames(self):
        # On Windows BASE and the temp directory may be on different drives.
        replacement = self.cast.parent / "props.png"
        shutil.copyfile(self.cast.parent / "访客.png", replacement)
        write(self.cast, {"guest": dict(self.guest, image=replacement.name)})
        subprocess.run([sys.executable, str(ROOT / "scripts/remix.py"), str(BASE),
                        "--story", str(self.story), "--cast", str(self.cast),
                        "--copy-images", "--output", str(self.output)], check=True, capture_output=True)
        data = episode.read_json(self.output)
        self.assertEqual(set(data["refs"]), {"guest", "props"})
        plan = episode.compile_episode(data)
        folder = self.output.parent / "episode-images"
        self.assertEqual(len(list(folder.iterdir())), 2)
        for key, source in (("guest", replacement), ("props", BASE.parent / "images/props.png")):
            image = Path(plan["images"][key])
            self.assertFalse(image.is_absolute())
            copied = self.output.parent / image
            self.assertEqual(copied.parent, folder)
            self.assertEqual(copied.read_bytes(), source.read_bytes())

    def test_copy_keeps_section_references_and_skips_relpath(self):
        self.new_story["shots"].append({"end": 10, "action": "{guest}微笑。", "resume": "{room}里。"})
        with patch.object(remix.os.path, "relpath", side_effect=ValueError("different drives")):
            remix.remix_episode(self.base, self.output, story=write(self.story, self.new_story),
                                copy_images=True)
        plan = episode.compile_episode(episode.read_json(self.output), section="5:10")
        self.assertTrue((self.output.parent / plan["images"]["room"]).is_file())

    def test_copy_rejects_existing_directory(self):
        folder = self.output.parent / "episode-images"
        folder.mkdir(parents=True)
        marker = folder / "original.txt"
        marker.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            remix.remix_episode(self.base, self.output, story=self.story, copy_images=True)
        self.assertEqual(list(folder.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"keep")
        self.assertFalse(self.output.exists())

    def test_copy_rolls_back_only_new_assets(self):
        with patch.object(remix.shutil, "copyfileobj", side_effect=[None, OSError("disk full")]):
            with self.assertRaisesRegex(OSError, "disk full"):
                remix.remix_episode(self.base, self.output, story=self.story, copy_images=True)
        self.assertFalse(self.output.exists())
        self.assertFalse((self.output.parent / "episode-images").exists())
        self.assertTrue((self.base.parent / "images/girl.png").is_file())
