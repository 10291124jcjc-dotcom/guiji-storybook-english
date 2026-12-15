"""Reuse an episode's reference keys with a new story, cast or both, entirely offline."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import shutil

if __package__:
    from .episode import compile_episode, read_json, required_text
else:
    from episode import compile_episode, read_json, required_text


def read_object(path):
    data = read_json(path)
    if not isinstance(data, dict) or not data:
        raise ValueError(f"Expected a non-empty JSON object in {path}")
    return data


def remix_episode(episode, output, *, story=None, cast=None, copy_images=False):
    """Write a new episode, resolving each image relative to the file that supplied it."""
    if story is None and cast is None:
        raise ValueError("Choose --story, --cast or both")
    episode, output = Path(episode), Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output already exists: {output}")
    data = read_object(episode)
    refs = data.get("refs")
    if not isinstance(refs, dict) or not refs:
        raise ValueError("The base episode needs a non-empty refs object")

    if story is not None:
        changes = read_object(story)
        missing = {"title", "shots", "sound"} - changes.keys()
        unexpected = changes.keys() - {"title", "shots", "sound", "look", "ratio"}
        if missing or unexpected:
            raise ValueError(f"Story fields missing: {sorted(missing)}, unexpected: {sorted(unexpected)}")
        required_text(changes, "title")
        data.update(changes)  # Always replace the full shot list, including dialogue.

    replacements = read_object(cast) if cast is not None else {}
    for key, ref in replacements.items():
        if key not in refs:
            raise ValueError(f"Unknown reference key {key!r}. Choose from {list(refs)}")
        if not isinstance(ref, dict) or ref.keys() - {"name", "look", "image", "voice"}:
            raise ValueError(f"Supply name, look, image and optionally voice for {key}")
        # A replacement must never inherit another character's voice or appearance.
        refs[key] = ref

    used = set(compile_episode(data)["images"])
    if copy_images:
        # Full-episode compilation omits the initial state of standalone sections.
        # Keep those images too, so a copied project can still render a later cut.
        for shot in data["shots"]:
            if "resume" in shot:
                used.update(re.findall(r"\{([a-z][a-z0-9_]*)\}", required_text(shot, "resume")))
        if used - refs.keys():
            raise ValueError(f"Unknown section reference: {sorted(used - refs.keys())}")
        data["refs"] = {key: ref for key, ref in refs.items() if key in used}

    destination = output.parent.resolve()
    image_dir = destination / (output.stem + "-images")
    copies = {}
    for key, ref in data["refs"].items():
        folder = Path(cast).parent if key in replacements else episode.parent
        image = (folder / required_text(ref, "image")).resolve()
        if key in used and not image.is_file():
            raise ValueError(f"Missing local image for {key}: {image}")
        if copy_images:
            # Key-based filenames avoid collisions when two portraits share a basename.
            target = copies.setdefault(image, image_dir / f"{len(copies)+1:02}-{key}{image.suffix}")
            ref["image"] = target.relative_to(destination).as_posix()
            continue
        try:
            ref["image"] = Path(os.path.relpath(image, destination)).as_posix()
        except ValueError as exc:
            raise ValueError(f"Keep {key} image and output on the same drive or use --copy-images: {image}") from exc

    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Only roll back files created by this run. Never merge into existing assets.
    with ExitStack() as rollback:
        if copies:
            image_dir.mkdir()
            rollback.callback(image_dir.rmdir)
            for source, target in copies.items():
                with source.open("rb") as reader, target.open("xb") as writer:
                    rollback.callback(target.unlink)
                    shutil.copyfileobj(reader, writer)
        with output.open("x", encoding="utf-8") as stream:
            rollback.callback(output.unlink)
            stream.write(text + "\n")
        rollback.pop_all()
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path, help="Base episode JSON")
    parser.add_argument("--story", type=Path, help="New title, shots, sound and optional look or ratio")
    parser.add_argument("--cast", type=Path, help="Complete replacements keyed by existing role, prop or scene")
    parser.add_argument("--output", type=Path, required=True, help="New episode JSON")
    parser.add_argument("--copy-images", action="store_true",
                        help="Copy used images into a new <output-stem>-images folder, including across drives")
    args = parser.parse_args()
    try:
        path = remix_episode(args.episode, args.output, story=args.story, cast=args.cast,
                             copy_images=args.copy_images)
    except (OSError, ValueError, AttributeError, KeyError, TypeError) as exc:
        parser.exit(1, f"Remix: {exc}\n")
    print(path)


if __name__ == "__main__":
    main()
