"""Compile one reusable episode or a shot-aligned section. No network calls."""
import argparse
import json
import re
import sys
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def required_text(obj, key):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing text for {key}")
    if "@material:" in value or re.search(r"@Image\d", value, re.I):
        raise ValueError("Use {role} placeholders, not previous material IDs or numbers")
    return value.strip()


def compile_episode(data, section=None, ids=None):
    """Return local timing, reference order and prompt. Trim only on storyboard cuts."""
    shots, refs = data["shots"], data["refs"]
    if not isinstance(shots, list) or not shots or not isinstance(refs, dict) or not refs:
        raise ValueError("Provide shots and a map of references")
    for key, ref in refs.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", key):
            raise ValueError(f"Invalid reference name {key}")
        for field in ("name", "look", "image"):
            required_text(ref, field)
    boundary = 0
    cuts = [0]
    for shot in shots:
        end = shot["end"]
        if type(end) not in (float, int) or not boundary < end <= 3600:
            raise ValueError("Shot end times must increase, in seconds")
        cuts.append(end)
        boundary = end
    start, stop = 0, boundary
    if section is not None:
        if not re.fullmatch(r"\d+:\d+", section):
            raise ValueError("Use whole-second cuts, e.g. 10:23")
        start, stop = map(int, section.split(":"))
        if start not in cuts or stop not in cuts or stop <= start:
            raise ValueError(f"Choose increasing shot boundaries from {cuts}")
    if not float(stop - start).is_integer():
        raise ValueError("The selected job duration must be in whole seconds")
    selected = shots[cuts.index(start):cuts.index(stop)]
    used = set()
    def tags(line):
        keys = set(re.findall(r"\{([a-z][a-z0-9_]*)\}", line))
        if re.search("[{}]", re.sub(r"\{[a-z][a-z0-9_]*\}", "", line)) or not keys <= refs.keys():
            raise ValueError(f"Invalid or unknown reference in {line}")
        used.update(keys)
        return keys

    opening = ""
    if start:
        opening = required_text(selected[0], "resume")
        tags(opening)
    lines = []
    last = start
    for shot in selected:
        action = required_text(shot, "action")
        visible = tags(action)
        if not visible:
            raise ValueError("Mark the visible references in each action with {role}")
        if any(k in shot for k in ("speaker", "en", "zh", "speak_zh")):
            role = required_text(shot, "speaker")
            if role not in visible:
                raise ValueError(f"Speaker {role} needs a matching reference in the action")
            required_text(refs[role], "voice")
            en, zh = required_text(shot, "en"), required_text(shot, "zh")
            if type(shot.get("speak_zh", False)) is not bool:
                raise ValueError("speak_zh must be a boolean")
            speech = f"“{en}”"
            if shot.get("speak_zh"):
                speech += f" 稍停半拍，再用普通话说“{zh}”"
            dialogue = f" 只让{refs[role]['name']}说{speech}。"
        else:
            dialogue = ""
        lines.append((f"{last-start:g}–{shot['end']-start:g} 秒　", action, dialogue))
        last = shot["end"]
    keys = [k for k in refs if k in used]
    if ids is not None:
        if not isinstance(ids, dict) or set(ids) != used or any(
            type(i) is not int or i <= 0 for i in ids.values()
        ) or len(set(ids.values())) != len(ids):
            raise ValueError(f"Provide unique positive material IDs for exactly {keys}")
    labels = {k: (f"@material:{ids[k]} " if ids else f"参考图{i}·") + refs[k]["name"]
              for i, k in enumerate(keys, 1)}
    def bind(line):
        return re.sub(r"\{([a-z][a-z0-9_]*)\}", lambda m: labels[m[1]], line)
    duration = int(stop-start)
    ratio = required_text(data, "ratio")
    prompt = [f"{duration} 秒，{ratio}。{required_text(data, 'look')}"]
    for key in keys:
        ref = refs[key]
        voice = " 声音为" + required_text(ref, "voice") + "。" if ref.get("voice") else ""
        prompt.append(f"{labels[key]}　{ref['look']}{voice}")
    if opening:
        prompt.append("开场状态　" + bind(opening))
    prompt.extend(time + bind(action) + dialogue for time, action, dialogue in lines)
    prompt.append(required_text(data, "sound"))
    return dict(duration=duration, ratio=ratio, prompt="\n".join(prompt),
                images={key: refs[key]["image"] for key in keys})


def mcp_task(plan, ids, resolution=None):
    if not 4 <= plan["duration"] <= 30 or len(plan["images"]) > 10 or len(plan["prompt"]) > 15000:
        raise ValueError("Check MAGI-2 duration (4–30 s), 10 image and 15,000 character limits")
    if plan["ratio"] not in ("21:9", "16:9", "4:3", "1:1", "3:4", "9:16"):
        raise ValueError("Unsupported MAGI-2 ratio")
    return {"tasks": [{"kind": "video", "model": "magi-2-cn", "skillId": "director",
                       "duration": plan["duration"], "ratio": plan["ratio"],
                       **({"resolution": resolution} if resolution else {}),
                       "prompt": plan["prompt"], "references": [
                           {"materialId": ids[k], "role": "reference_image"} for k in plan["images"]]}]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--section", help="Whole-second shot boundaries, e.g. 0:10")
    parser.add_argument("--mcp-ids", type=Path, help="JSON mapping of reference names to current Renoise IDs")
    parser.add_argument("--resolution", help="Explicit user-selected Renoise resolution, e.g. 1080p")
    parser.add_argument("--output", type=Path, help="New JSON file (default: print)")
    args = parser.parse_args()
    try:
        ids = read_json(args.mcp_ids) if args.mcp_ids else None
        if args.mcp_ids and ids is None:
            raise ValueError("Missing material map")
        plan = compile_episode(read_json(args.episode), args.section, ids)
        for role, name in plan["images"].items():
            if not (args.episode.parent / name).is_file():
                raise ValueError(f"Missing local image for {role}: {name}")
        if args.resolution and not args.mcp_ids:
            raise ValueError("--resolution only applies to Renoise with --mcp-ids")
        result = mcp_task(plan, ids, args.resolution) if ids else plan
        text = json.dumps(result, indent=2, ensure_ascii=False)
        if args.output:
            with args.output.open("x", encoding="utf-8") as out:
                out.write(text + "\n")
        else:
            print(text)
    except (KeyError, OSError, ValueError, TypeError, AttributeError) as exc:
        parser.exit(1, f"Episode: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
