"""Run from the repository root with python -m unittest discover -s tests."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bilingual_subtitles as subtitles


APPLE = ROOT / "examples/apple-stall/subtitle-cues.json"
COTTAGE = ROOT / "examples/rainy-cottage/subtitle-cues.json"
SINGLE = {"start": 0.005, "end": 1.10, "en": "come in", "zh": "进来"}


def events(document):
    return [line.split(",", 9) for line in document.splitlines() if line.startswith("Dialogue:")]


class SubtitleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def render(self, cues, **options):
        path = self.work / "cues.json"
        path.write_text(json.dumps(cues), encoding="utf-8")
        return subtitles.ass_document(path, 23, **options)

    def test_original_horizontal_example(self):
        doc = subtitles.ass_document(APPLE, 17, "Arial", "Microsoft YaHei")
        self.assertIn("PlayResX: 1920\nPlayResY: 1080", doc)
        rows = events(doc)
        self.assertEqual(len(rows), 16)
        self.assertEqual(rows[0][1:4], ["0:00:01.14", "0:00:03.03", "English"])
        self.assertEqual(rows[-1][-1], "谢谢！")

    def test_cinematic_example(self):
        doc = subtitles.ass_document(COTTAGE, 23)
        self.assertIn("PlayResX: 1080\nPlayResY: 1920", doc)
        rows = events(doc)
        self.assertEqual([row[3] for row in rows],
                         ["English", "Chinese", "Word"] * 3 + ["EndEnglish", "EndChinese"])
        self.assertEqual(rows[0][1:3], ["0:00:03.56", "0:00:05.28"])
        self.assertIn("teɪk ɔːf", rows[5][-1])
        self.assertTrue(rows[5][-1].endswith("脱下"))
        self.assertEqual(rows[-1][1:3], ["0:00:20.64", "0:00:22.84"])
        self.assertTrue(rows[-1][-1].endswith("你学会了吗？"))

    def test_style_override_and_position(self):
        cue = dict(SINGLE, en_y=1210, en_size=135, offset_y=50)
        rows = events(self.render({"style": "storybook", "cues": [cue]}, style="cinematic"))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][1], "0:00:00.01")
        self.assertIn(r"\pos(540,1260)\fs135", rows[0][-1])
        self.assertIn(r"\pos(540,1445)", rows[1][-1])

    def test_ipa_font_and_literal_text(self):
        cue = dict(SINGLE, word="come", ipa="[kʌm]", meaning=r"来{\pos(1,2)}")
        row = events(self.render([cue], style="cinematic", ipa_font="DejaVu Sans"))[2][-1]
        self.assertIn(r"\fnDejaVu Sans", row)
        self.assertIn("kʌm", row)
        self.assertEqual(row.count("["), 1)
        self.assertNotIn(r"\pos(1,2)", row)
        with self.assertRaises(ValueError):
            self.render([cue], style="cinematic", ipa_font=r"Arial}\N")

    def test_invalid_cues(self):
        for cue in (dict(SINGLE, end=24), dict(SINGLE, start=1.099),
                    dict(SINGLE, ipa="kʌm"), dict(SINGLE, kind="question", word="come"),
                    dict(SINGLE, offset_y=600), dict(SINGLE, en_y=1380),
                    dict(SINGLE, zh_size="100"), dict(SINGLE, en_size=True)):
            with self.subTest(cue=cue), self.assertRaises(ValueError):
                self.render([cue], style="cinematic")
        with self.assertRaises(ValueError):
            self.render([SINGLE, SINGLE])

    def test_cli_does_not_overwrite(self):
        dest = self.work / "out.ass"
        cmd = [sys.executable, str(ROOT / "scripts/bilingual_subtitles.py"), str(COTTAGE),
               str(dest), "--style", "cinematic", "--duration", "23"]
        subprocess.run(cmd, check=True)
        self.assertEqual(dest.read_text(encoding="utf-8"), subtitles.ass_document(COTTAGE, 23))
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required for raster check")
    def test_cinematic_cues_render_only_at_speech(self):
        (self.work / "test.ass").write_text(subtitles.ass_document(COTTAGE, 23), encoding="utf-8")
        result = subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi",
            "-i", "color=black:s=270x480:r=1:d=24", "-vf", "ass=test.ass",
            "-pix_fmt", "gray", "-f", "rawvideo", "-",
        ], cwd=self.work, capture_output=True)
        if b"No such filter" in result.stderr:
            self.skipTest("FFmpeg built without libass")
        self.assertEqual(result.returncode, 0, result.stderr)
        frame = 270 * 480
        shown = [t for t in range(24) if max(result.stdout[t*frame:(t+1)*frame]) > 40]
        self.assertEqual(shown, [4, 5, 7, 8, 9, 14, 15, 16, 21, 22])


if __name__ == "__main__":
    unittest.main()
