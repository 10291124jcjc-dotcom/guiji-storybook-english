"""Hermetic OpenRouter catalog tests. No image, credential, or paid call needed."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import openrouter_models as models


def row(model_id="bytedance/seedance-2.5", **extra):
    return {
        "id": model_id,
        "supported_tasks": None,
        "supported_durations": [-1, *range(4, 31)],
        "supported_resolutions": ["480p", "720p", "1080p"],
        "supported_aspect_ratios": ["16:9", "9:16"],
        "supported_frame_images": ["first_frame", "last_frame"],
        "required_input_modalities": ["text"],
        "input_modalities": [
            {"type": "text"},
            {"type": "image", "supported_inputs": {"role": {
                "type": "enum", "values": ["first_frame", "last_frame"]
            }}},
        ],
        "generate_audio": True,
        **extra,
    }


def body(model_id="bytedance/seedance-2.5", images=5, first=False, **extra):
    items = [
        {"type": "image_url", "image_url": {"url": f"https://example.org/{i}.jpg"}}
        for i in range(images)
    ]
    if first:
        for image in items:
            image["frame_type"] = "first_frame"
    return {
        "model": model_id, "duration": 23, "resolution": "1080p",
        "aspect_ratio": "9:16", "prompt": "Please come in.", "generate_audio": True,
        "frame_images" if first else "input_references": items,
        **extra,
    }


class CatalogTests(unittest.TestCase):
    def test_get_has_no_credentials_or_body(self):
        reply = io.BytesIO(json.dumps({"data": [row()]}).encode())
        with patch.object(models, "urlopen", return_value=reply) as get:
            self.assertEqual(models.check_request(body()), row())
            get.assert_called_once_with("https://openrouter.ai/api/v1/videos/models", timeout=20)

    def test_bad_catalog_and_unreachable_endpoint_stop(self):
        for catalog in ({}, {"data": []}, {"data": [{}]}, {"data": [None]}):
            with self.subTest(catalog=catalog), self.assertRaises(ValueError):
                models.check_request(body(), catalog)
        with patch.object(models, "urlopen", side_effect=TimeoutError):
            with self.assertRaisesRegex(ValueError, "Cannot read"):
                models.check_request(body())
        with self.assertRaisesRegex(ValueError, "not found"):
            models.check_request(body("unknown"), {"data": [row()]})

    def test_matching_is_per_model_and_preserves_discrete_durations(self):
        catalog = {"data": [row("other"), row(supported_durations=[6, 8])]}
        with self.assertRaises(ValueError) as error:
            models.check_request(body(duration=7, resolution="4K", aspect_ratio="1:1"), catalog)
        for field in ("duration=7", "resolution=4K", "aspect_ratio=1:1"):
            self.assertIn(field, str(error.exception))

    def test_missing_capabilities_are_not_wildcards(self):
        for field in ("supported_durations", "supported_resolutions", "supported_aspect_ratios",
                      "required_input_modalities", "input_modalities", "generate_audio"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                models.check_request(body(), {"data": [row(**{field: None})]})

    def test_audio_default_and_toggle_are_different(self):
        toggle = {"type": "video", "supported_parameters": {"generate_audio": {"type": "boolean"}}}
        model = row(generate_audio=False, output_modalities=[toggle])
        self.assertEqual(models.check_request(body(), {"data": [model]}), model)
        with self.assertRaisesRegex(ValueError, "generate_audio"):
            models.check_request(body(), {"data": [row(generate_audio=False)]})
        with self.assertRaisesRegex(ValueError, "generate_audio"):
            models.check_request(body(generate_audio=False), {"data": [row()]})

    def test_non_generation_tasks_or_required_audio_video_are_rejected(self):
        for invalid in (row(supported_tasks=["edit"]), row(required_input_modalities=["audio"]),
                        row(required_input_modalities=["text", "video"])):
            with self.assertRaises(ValueError):
                models.check_request(body(), {"data": [invalid]})

    def test_frame_metadata_does_not_infer_reference_count(self):
        model = row("example/frame-only")
        catalog = {"data": [model]}
        self.assertEqual(models.check_request(body(model["id"], 1, first=True), catalog), model)
        with self.assertRaisesRegex(ValueError, "unverified"):
            models.check_request(body(model["id"], 1), catalog)
        with self.assertRaisesRegex(ValueError, "first_frame"):
            models.check_request(body(images=1, first=True), {"data": [row(supported_frame_images=None)]})

    def test_mixed_roles_extra_frames_and_bad_items_are_rejected_locally(self):
        for invalid in (body(first=True), body(images=0), body(frame_images=[]),
                        body(input_references=[{"type": "audio_url"}]),
                        body(first=True, frame_images=[{"type": "image_url", "frame_type": "last_frame",
                                                       "image_url": {"url": "https://example.org/last.jpg"}}])):
            with self.assertRaises(ValueError):
                models.check_request(invalid, {"data": [row()]})

    def test_image_count_is_not_the_combined_image_video_audio_cap(self):
        models.check_request(body(images=30), {"data": [row()]})
        with self.assertRaisesRegex(ValueError, "limit of 30"):
            models.check_request(body(images=31), {"data": [row()]})

    def test_provider_reference_limits(self):
        gemini = "google/gemini-omni-1.2-flash"
        veo = "google/veo-3.1"
        grok = "x-ai/grok-imagine-video"
        catalog = {"data": [row(gemini), row(veo), row(grok)]}
        self.assertEqual(models.check_request(body(gemini, 6, duration=12), catalog)["id"], gemini)
        for invalid in (body(gemini, 7, duration=12), body(veo, 3, duration=6),
                        body(veo, 4, duration=8), body(grok, 3, duration=11, resolution="720p"),
                        body(grok, 3, duration=8)):
            with self.assertRaises(ValueError):
                models.check_request(invalid, catalog)
        models.check_request(body(veo, 1, first=True, duration=6, resolution="720p"), catalog)

    def test_cli_offline_filters_and_explains(self):
        with TemporaryDirectory() as temp, patch.object(models, "urlopen") as get:
            file = Path(temp) / "catalog.json"
            rows = [row(), row("other", supported_durations=[6, 8])]
            file.write_text(json.dumps({"data": rows}), encoding="utf-8-sig")
            args = ["--catalog", str(file), "--images", "5", "--duration", "23",
                    "--ratio", "9:16", "--resolution", "1080p", "--audio"]
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(models.main(args + ["--json"]), 0)
            self.assertEqual(json.loads(output.getvalue()), {"data": [rows[0]]})
            errors = io.StringIO()
            with redirect_stderr(errors), self.assertRaises(SystemExit):
                models.main(args + ["--model", "other"])
            self.assertIn("duration=23", errors.getvalue())
            self.assertEqual(models.check_request(body(), file), rows[0])
            get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
