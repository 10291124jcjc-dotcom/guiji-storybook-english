#!/usr/bin/env python3
"""Write bilingual storybook (16:9) or cinematic (9:16) ASS captions and optionally burn an MP4."""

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
CINEMATIC_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: English,{english_font},198,&H0014C0FE,&H0014C0FE,&H00171BB0,&H00171BB0,-1,0,0,0,100,100,0,0,1,0,7,5,45,45,0,1
Style: Chinese,{chinese_font},185,&H0014C0FE,&H0014C0FE,&H00171BB0,&H00171BB0,-1,0,0,0,100,100,0,0,1,0,5,5,45,45,0,1
Style: Word,{english_font},88,&H00FFFFFF,&H00FFFFFF,&H00050403,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,5,45,45,0,1
Style: EndEnglish,{english_font},119,&H00FFFFFF,&H00FFFFFF,&H00050403,&H80000000,-1,0,0,0,100,106,0,0,1,6,2,5,45,45,0,1
Style: EndChinese,{chinese_font},118,&H00FFFFFF,&H00FFFFFF,&H00050403,&H80000000,-1,0,0,0,100,100,1,0,1,6,2,5,45,45,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
PLAIN_TEXT = str.maketrans({"{": "｛", "}": "｝", "\\": "／"})
STYLES = ("storybook", "cinematic")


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


def cinematic_events(cue, index, timing, english, chinese, chinese_font, ipa_font):
    """Place each line by its centre in a 1080x1920 frame. Positive offset_y moves down."""
    def number(key, default, low, high):
        value = cue.get(key, default)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Cue {index}: {key} must be an integer from {low} to {high}")
        return value

    kind = cue.get("kind", "lesson")
    if kind not in ("lesson", "question"):
        raise ValueError(f"Cue {index}: use kind 'lesson' or 'question'")
    question = kind == "question"
    word, ipa, meaning = (clean_caption(cue.get(key)) for key in ("word", "ipa", "meaning"))
    ipa = ipa.strip("[] ")
    if (ipa or meaning) and not word:
        raise ValueError(f"Cue {index}: ipa and meaning need a word")
    if question and word:
        raise ValueError(f"Cue {index}: a question has only English and Chinese lines")

    offset = number("offset_y", 0, -1920, 1920)
    previous_bottom = 60

    def line(style, key, y, size, text, x=540, scale_y=100, shadow=None):
        nonlocal previous_bottom
        center = number(key + "_y", y, 0, 1920) + offset
        # Guard against obviously overlapping or clipped rows, including overridden positions.
        half = size * scale_y / 300
        if center - half < previous_bottom or center + half > 1780:
            raise ValueError(f"Cue {index}: check {key}_y, line sizes and offset_y for safe placement")
        previous_bottom = center + half
        tags = rf"\pos({x},{center})\fs{size}\fscy{scale_y}"
        if shadow is not None:
            tags += rf"\shad{shadow}"
        return f"Dialogue: 0,{timing},{style},,0,0,0,,{{{tags}}}{text}"

    # Short lesson phrases can fill the frame. For longer lines start smaller,
    # then fine-tune after checking the actual font and the speaker's mouth.
    en_size = number("en_size", min(119 if question else 198, 2100 // len(english)), 36, 240)
    zh_size = number("zh_size", min(118 if question else 170, 950 // len(chinese)), 36, 200)
    if question:
        yield line("EndEnglish", "en", 1307, en_size, english, scale_y=106)
        # Compensate for the full-width Chinese question mark's right bearing.
        yield line("EndChinese", "zh", 1444, zh_size, r"{\fscx97}" + chinese,
                   x=556 if chinese.endswith("？") else 540)
        return

    yield line("English", "en", 1245, en_size, english,
               scale_y=number("en_scale_y", 100, 75, 125), shadow=number("shadow", 7, 0, 12))
    yield line("Chinese", "zh", 1395, zh_size, chinese, shadow=number("shadow", 5, 0, 12))
    if word:
        size = number("word_size", 88, 28, 110)
        text = word
        if ipa:
            ipa_size = number("ipa_size", round(size * 0.73), 20, 100)
            text += rf":[{{\fn{ipa_font}\b0\fs{ipa_size}}}{ipa}{{\rWord\fs{size}}}]"
        if meaning:
            zh = number("meaning_size", size - 2, 24, 110)
            text += rf" {{\fn{chinese_font}\fs{zh}}}{meaning}"
        yield line("Word", "word", 1512, size, text)


def ass_document(cues_file, duration, english_font=None, chinese_font=None, style=None, ipa_font="Arial"):
    source = json.loads(cues_file.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    if style is None:
        style = source.get("style", "storybook") if isinstance(source, dict) else "storybook"
    if style not in STYLES:
        raise ValueError(f"Unknown subtitle style {style!r}")
    if style == "cinematic":
        defaults = ("Noto Serif SC", "Noto Serif SC")
        header = CINEMATIC_HEADER
    else:
        defaults = {
            "win32": ("Arial", "Microsoft YaHei"),
            "darwin": ("Arial", "PingFang SC"),
        }.get(sys.platform, ("DejaVu Sans", "Noto Sans CJK SC"))
        header = ASS_HEADER
    english_font = defaults[0] if english_font is None else english_font.strip()
    chinese_font = defaults[1] if chinese_font is None else chinese_font.strip()
    for font in (english_font, chinese_font, ipa_font):
        if not font.strip() or re.search(r"[,{}\\\x00-\x1f\x7f]", font):
            raise ValueError(f"Invalid ASS font family {font!r}")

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
        if style == "cinematic":
            events.extend(cinematic_events(cue, index, timing, english, chinese, chinese_font, ipa_font))
        else:
            events.append(f"Dialogue: 0,{timing},English,,0,0,0,,{english}")
            events.append(f"Dialogue: 1,{timing},Chinese,,0,0,0,,{chinese}")

    return header.format(english_font=english_font, chinese_font=chinese_font) + "\n".join(events) + "\n"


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
        filters = ["setpts=PTS-STARTPTS"]
        if "YCbCr Matrix: TV.709" in document.split("[Events]", 1)[0]:
            # The HD cottage master has no matrix tag. Give libass and players
            # the same HD default, leaving explicitly tagged sources alone.
            info = subprocess.check_output([
                ffprobe, "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=height,color_space", "-of", "json", str(source),
            ], text=True)
            streams = json.loads(info).get("streams", [])
            if (streams and streams[0].get("height", 0) >= 720
                    and streams[0].get("color_space", "unknown") == "unknown"):
                filters.append("setparams=colorspace=bt709")
        filters.append("ass=captions.ass")
        subprocess.run([
            ffmpeg, "-nostdin", "-v", "error", "-i", str(source),
            "-map", "0:v:0", "-map", "0:a:0?",
            "-vf", ",".join(filters), "-t", seconds,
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cues", type=Path, help="JSON cues with start, end, en, and zh fields")
    parser.add_argument("output_ass", type=Path)
    parser.add_argument("--duration", default="17", help="Episode length in seconds (default: 17)")
    parser.add_argument("--style", choices=STYLES, help="Override JSON style (default: storybook)")
    parser.add_argument("--english-font", help="English family (cinematic default: Noto Serif SC)")
    parser.add_argument("--chinese-font", help="Chinese family (cinematic default: Noto Serif SC)")
    parser.add_argument("--ipa-font", default="Arial", help="Phonetic alphabet family (default: Arial)")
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
        if args.output_video and args.output_ass.resolve() == args.output_video.resolve():
            raise ValueError("Use distinct ASS and MP4 output paths")
        for destination in (args.output_ass, args.output_video):
            if destination and destination.exists():
                raise FileExistsError(f"Output already exists: {destination}")
        document = ass_document(args.cues, duration, args.english_font, args.chinese_font,
                                style=args.style, ipa_font=args.ipa_font.strip())
        if args.video:
            burn_video(document, args.video.resolve(strict=True), args.output_video.resolve(), duration)
        with args.output_ass.open("x", encoding="utf-8") as output:
            output.write(document)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
