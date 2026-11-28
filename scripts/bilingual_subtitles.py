#!/usr/bin/env python3
"""Write bilingual ASS captions and optionally burn them into an MP4."""

import argparse
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: English,{english_font},87,&H00FFFFFF,&H00FFFFFF,&H000C1112,&H80000000,-1,0,0,0,100,100,0,0,1,5.2,1.0,2,80,80,104,1
Style: Chinese,{chinese_font},68,&H00FFFFFF,&H00FFFFFF,&H000C1112,&H80000000,-1,0,0,0,108,100,0,0,1,4.2,0.9,2,80,80,39,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
PLAIN_TEXT = str.maketrans({"{": "｛", "}": "｝", "\\": "／"})


def time_value(value):
    try:
        seconds = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid time {value!r}") from exc
    if not seconds.is_finite():
        raise ValueError(f"Time must be finite, got {value!r}")
    return seconds


def centiseconds(seconds):
    return int((seconds * 100).to_integral_value(rounding=ROUND_HALF_UP))


def ass_time(centis):
    total_seconds, subsecond = divmod(centis, 100)
    total_minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours}:{minutes:02}:{seconds:02}.{subsecond:02}"


def clean_caption(value):
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value.translate(PLAIN_TEXT)).strip()


def ass_document(cues_file, duration, english_font, chinese_font):
    for font in (english_font, chinese_font):
        if not font.strip() or re.search(r"[,\x00-\x1f\x7f]", font):
            raise ValueError(f"Invalid ASS font family {font!r}")

    source = json.loads(cues_file.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    cues = source.get("cues") if isinstance(source, dict) else source
    if not isinstance(cues, list) or not cues:
        raise ValueError("Provide a non-empty list of reviewed subtitle cues")

    events = []
    previous_end = Decimal("0")
    for index, cue in enumerate(cues, start=1):
        if not isinstance(cue, dict) or not {"start", "end", "en", "zh"} <= cue.keys():
            raise ValueError(f"Cue {index} needs start, end, en, and zh fields")
        start, end = (time_value(cue[key]) for key in ("start", "end"))
        if not 0 <= start < end <= duration:
            raise ValueError(f"Cue {index} is outside 0–{duration} seconds or reversed")
        if start < previous_end:
            raise ValueError(f"Cue {index} overlaps the preceding cue or is out of order")
        previous_end = end
        start_cs, end_cs = centiseconds(start), centiseconds(end)
        if start_cs == end_cs:
            raise ValueError(f"Cue {index} is too short for ASS timestamp precision")

        english, chinese = (clean_caption(cue[key]) for key in ("en", "zh"))
        if not english or not chinese:
            raise ValueError(f"Cue {index} requires both English and Chinese text")
        timing = f"{ass_time(start_cs)},{ass_time(end_cs)}"
        events.append(f"Dialogue: 0,{timing},English,,0,0,0,,{english}")
        events.append(f"Dialogue: 1,{timing},Chinese,,0,0,0,,{chinese}")

    return ASS_HEADER.format(english_font=english_font, chinese_font=chinese_font) + "\n".join(events) + "\n"


def burn_video(document, source, destination, duration):
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not (ffmpeg and ffprobe):
        raise ValueError("MP4 rendering requires FFmpeg with libass and ffprobe on PATH")

    # This short, relative filter path avoids FFmpeg's Windows drive-colon escaping.
    with tempfile.TemporaryDirectory(prefix="storybook-subtitles-") as directory:
        stage = Path(directory)
        (stage / "captions.ass").write_text(document, encoding="utf-8")
        rendered = stage / "rendered.mp4"
        seconds = format(duration, "f")
        subprocess.run([
            ffmpeg, "-nostdin", "-v", "error", "-i", str(source),
            "-map", "0:v:0", "-map", "0:a:0?",
            "-vf", "setpts=PTS-STARTPTS,ass=captions.ass", "-t", seconds,
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(rendered),
        ], cwd=stage, check=True)
        measured = subprocess.check_output([
            ffprobe, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=duration,avg_frame_rate", "-of", "json", str(rendered),
        ], text=True)
        tracks = json.loads(measured).get("streams", [])
        if not tracks or "duration" not in tracks[0]:
            raise ValueError("Could not verify the rendered video track duration")
        actual = time_value(tracks[0]["duration"])
        numerator, denominator = map(Decimal, tracks[0]["avg_frame_rate"].split("/"))
        if abs(actual - duration) > denominator / numerator + Decimal("0.001"):
            raise ValueError(f"Rendered video lasts {actual}s, expected {duration}s. Check source length")
        with rendered.open("rb") as input_file, destination.open("xb") as output_file:
            shutil.copyfileobj(input_file, output_file)


def main():
    fonts = {
        "win32": ("Arial", "Microsoft YaHei"),
        "darwin": ("Arial", "PingFang SC"),
    }
    english, chinese = fonts.get(sys.platform, ("DejaVu Sans", "Noto Sans CJK SC"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cues", type=Path, help="JSON cues with start, end, en, and zh fields")
    parser.add_argument("output_ass", type=Path)
    parser.add_argument("--duration", default="17", help="Episode length in seconds (default: 17)")
    parser.add_argument("--english-font", default=english)
    parser.add_argument("--chinese-font", default=chinese)
    parser.add_argument("--video", type=Path, help="Source video to burn and trim")
    parser.add_argument("--output-video", type=Path, help="Output MP4 for --video")
    args = parser.parse_args()

    if bool(args.video) != bool(args.output_video):
        parser.error("--video and --output-video must be provided together")
    if args.output_video and args.output_video.suffix.lower() != ".mp4":
        parser.error("--output-video must end in .mp4")

    try:
        duration = time_value(args.duration)
        if duration <= 0:
            raise ValueError("Duration must be greater than zero")
        for destination in (args.output_ass, args.output_video):
            if destination and destination.exists():
                raise FileExistsError(f"Output already exists: {destination}")
        document = ass_document(args.cues, duration, args.english_font.strip(), args.chinese_font.strip())
        if args.video:
            burn_video(document, args.video.resolve(strict=True), args.output_video.resolve(), duration)
        with args.output_ass.open("x", encoding="utf-8") as output:
            output.write(document)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
