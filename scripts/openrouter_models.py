#!/usr/bin/env python3
"""Discover OpenRouter video models and check image-based generation requests."""

import argparse
import json
import sys
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen


CATALOG_URL = "https://openrouter.ai/api/v1/videos/models"

# Frame roles in the catalog are NOT counts for input_references. Only enable
# image-only reference requests with documented bounds. See references/openrouter.md.
REFERENCE_LIMITS = {
    "alibaba/happywan": 50,
    "alibaba/happywan-prime": 50,
    "alibaba/wan-3.0": 10,
    "black-forest-labs/flux-3-1-video": 8,
    "bytedance/seedance-2.0": 9,
    "bytedance/seedance-2.0-fast": 9,
    "bytedance/seedance-2.0-mini": 9,
    "bytedance/seedance-2.5": 30,
    "bytedance/seedance-2.5-flash": 10,
    "google/gemini-omni-1.2-flash": 6,
    "google/veo-3.1": 3,
    "minimax/hailuo-3": 9,
    "x-ai/grok-imagine-video": 7,
    "x-ai/grok-imagine-video-1.5": 14,
}


def load_catalog(catalog=None):
    """Read the public catalog once, or stay offline with a JSON file/dict."""
    try:
        if catalog is None:
            with urlopen(CATALOG_URL, timeout=20) as response:
                raw = response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError("response exceeds 4 MiB")
            catalog = json.loads(raw)
        elif not isinstance(catalog, dict):
            catalog = json.loads(Path(catalog).read_text(encoding="utf-8-sig"))
    except (OSError, HTTPException, ValueError, TypeError) as exc:
        raise ValueError(f"Cannot read OpenRouter video catalog ({exc})") from None
    rows = catalog.get("data") if isinstance(catalog, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a non-empty OpenRouter video catalog data array")
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
            raise ValueError("Missing model ID in OpenRouter video catalog")
    return rows


def audio_supported(model, value):
    # The top-level field is the advertised default, not the toggle.
    if model.get("generate_audio") is value:
        return True
    outputs = model.get("output_modalities")
    for output in outputs if isinstance(outputs, list) else ():
        if not isinstance(output, dict) or output.get("type") != "video":
            continue
        params = output.get("supported_parameters")
        toggle = params.get("generate_audio") if isinstance(params, dict) else None
        if isinstance(toggle, dict) and toggle.get("type") == "boolean":
            return True
    return False


def first_frame_supported(model):
    roles = model.get("supported_frame_images")
    return isinstance(roles, list) and "first_frame" in roles


def choices(values):
    if not isinstance(values, list) or not values:
        return "unknown"
    if all(type(v) is int for v in values):
        values = sorted(v for v in values if v > 0)
        if not values:
            return "unknown"
        if len(values) > 2 and values[-1] - values[0] + 1 == len(values):
            return f"{values[0]}-{values[-1]}"
    return ",".join(map(str, values))


def problems(model, *, duration=None, ratio=None, resolution=None, images=None,
             image_mode="reference", audio=None):
    """List all mismatches for this skill's prompt + still image workflow."""
    errors = []
    tasks = model.get("supported_tasks")
    if tasks is not None and (not isinstance(tasks, list) or "generate" not in tasks):
        errors.append("no generate task")
    required = model.get("required_input_modalities")
    if not isinstance(required, list):
        errors.append("unknown required input modalities")
    elif any(kind not in ("text", "image") for kind in required):
        errors.append(f"requires extra input ({choices(required)})")
    for field, requested, key in (
        ("duration", duration, "supported_durations"),
        ("aspect_ratio", ratio, "supported_aspect_ratios"),
        ("resolution", resolution, "supported_resolutions"),
    ):
        if requested is None:
            continue
        values = model.get(key)
        if not isinstance(values, list) or requested not in values:
            errors.append(f"{field}={requested} unavailable (catalog: {choices(values)})")
    if audio is not None and not audio_supported(model, audio):
        errors.append(f"generate_audio={audio} unavailable or unknown")
    if images is None:
        return errors

    if image_mode == "first-frame":
        if not first_frame_supported(model):
            errors.append("first_frame not advertised")
        return errors

    inputs = model.get("input_modalities")
    if not isinstance(inputs, list) or not any(
        isinstance(item, dict) and item.get("type") == "image" for item in inputs
    ):
        errors.append("image input not advertised")
    model_id = model["id"]
    limit = REFERENCE_LIMITS.get(model_id)
    if limit is None:
        errors.append("input_references limit unverified (check --image-mode first-frame --images 1)")
    elif images > limit:
        errors.append(f"{images} reference images exceed the verified limit of {limit}")

    # Some reference-specific limits are tighter than the catalog's general values.
    if model_id == "google/veo-3.1" and duration not in (None, 8):
        errors.append("Veo 3.1 reference mode requires duration=8")
    if model_id in {"x-ai/grok-imagine-video", "x-ai/grok-imagine-video-1.5"}:
        if resolution not in (None, "480p", "720p"):
            errors.append("Grok reference mode supports up to 720p")
        if model_id == "x-ai/grok-imagine-video" and duration and duration > 10:
            errors.append("Grok reference mode supports up to 10 seconds on this model")
    return errors


def check_request(body, catalog=None):
    """Return the matching catalog row or raise ValueError before a paid POST."""
    if not isinstance(body, dict) or not isinstance(body.get("model"), str) or not body["model"]:
        raise ValueError("Missing OpenRouter model ID")
    if type(body.get("duration")) is not int or body["duration"] < 1:
        raise ValueError("Expected a positive integer duration")
    for key in ("aspect_ratio", "resolution"):
        if not isinstance(body.get(key), str) or not body[key]:
            raise ValueError(f"Missing {key}")
    if "generate_audio" in body and type(body["generate_audio"]) is not bool:
        raise ValueError("Expected a boolean generate_audio setting")
    if ("frame_images" in body) == ("input_references" in body):
        raise ValueError("Choose either input_references or frame_images")
    first = "frame_images" in body
    items = body["frame_images" if first else "input_references"]
    if not isinstance(items, list) or not items or not all(
        isinstance(x, dict) and x.get("type") == "image_url"
        and isinstance(x.get("image_url"), dict)
        and isinstance(x["image_url"].get("url"), str) and x["image_url"]["url"].strip()
        for x in items
    ):
        raise ValueError("Expected image_url references only")
    if first and (len(items) != 1 or items[0].get("frame_type") != "first_frame"):
        raise ValueError("Use exactly one first_frame image")

    for model in load_catalog(catalog):
        if model["id"] == body["model"]:
            errors = problems(model, duration=body["duration"], ratio=body["aspect_ratio"],
                              resolution=body["resolution"], audio=body.get("generate_audio"),
                              images=len(items), image_mode="first-frame" if first else "reference")
            if errors:
                raise ValueError(f"{model['id']}: " + " / ".join(errors))
            return model
    raise ValueError(f"Model not found in OpenRouter video catalog: {body['model']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, help="Read a saved /videos/models JSON offline")
    parser.add_argument("--model", help="Check one exact model ID and explain any mismatch")
    parser.add_argument("--duration", type=int)
    parser.add_argument("--ratio")
    parser.add_argument("--resolution")
    parser.add_argument("--images", type=int, help="Number of input images")
    parser.add_argument("--image-mode", choices=("reference", "first-frame"), default="reference")
    parser.add_argument("--audio", action="store_true", default=None, help="Require native audio")
    parser.add_argument("--json", action="store_true", help="Print matched catalog rows as JSON")
    args = parser.parse_args(argv)
    for value in (args.duration, args.images):
        if value is not None and value < 1:
            parser.error("--duration and --images must be positive")
    if args.image_mode == "first-frame":
        if args.images not in (None, 1):
            parser.error("first-frame mode takes exactly one image")
        args.images = 1
    try:
        rows = load_catalog(args.catalog)
    except ValueError as exc:
        parser.error(str(exc))
    matches = []
    for model in rows:
        if args.model and model["id"] != args.model:
            continue
        errors = problems(model, duration=args.duration, ratio=args.ratio, resolution=args.resolution,
                          audio=args.audio, images=args.images, image_mode=args.image_mode)
        if args.model and errors:
            parser.error(f"{args.model}: " + " / ".join(errors))
        if not errors:
            matches.append(model)
    if not matches:
        if args.model:
            parser.error(f"Model not found in OpenRouter video catalog: {args.model}")
        parser.error("No verified match. Use --model ID for specific reasons.")
    if args.json:
        print(json.dumps({"data": matches}, indent=2))
        return 0
    print("Model | seconds | resolution | ratio | audio | first frame | reference limit")
    for model in matches:
        print(" | ".join([
            model["id"], choices(model.get("supported_durations")),
            choices(model.get("supported_resolutions")), choices(model.get("supported_aspect_ratios")),
            "yes" if audio_supported(model, True) else "no/unknown",
            "yes" if first_frame_supported(model) else "no/unknown",
            str(REFERENCE_LIMITS.get(model["id"], "unverified")),
        ]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
