"""Validate SubRip subtitle files without printing their contents."""

import argparse
import codecs
import re
import sys
from pathlib import Path
from typing import Iterator, NamedTuple


CUE_NUMBER = re.compile(r"0*[1-9][0-9]*")
CLOCK = r"[0-9]{2}:[0-5][0-9]:[0-5][0-9],[0-9]{3}"
TIMING = re.compile(
    rf"({CLOCK})[ \t]*-->[ \t]*({CLOCK})"
    r"(?:[ \t]+X1:-?[0-9]+[ \t]+X2:-?[0-9]+"
    r"[ \t]+Y1:-?[0-9]+[ \t]+Y2:-?[0-9]+)?"
)


class Issue(NamedTuple):
    line: int
    level: str
    message: str


class Cue(NamedTuple):
    start: int
    end: int
    line: int


def cue_blocks(text: str) -> Iterator[tuple[int, list[str]]]:
    first_line = 1
    block: list[str] = []
    for line_number, line in enumerate(text.split("\n"), start=1):
        line = line.strip()
        if line:
            if not block:
                first_line = line_number
            block.append(line)
        elif block:
            yield first_line, block
            block = []
    if block:
        yield first_line, block


def milliseconds(timestamp: str) -> int:
    hours, minutes, seconds, millis = map(int, re.split("[:,]", timestamp))
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis


def validate(path: Path) -> list[Issue]:
    try:
        data = path.read_bytes()
    except OSError as exc:
        return [Issue(1, "error", f"could not read file: {exc.strerror or type(exc).__name__}")]

    encoding = "utf-8-sig"
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError:
        return [Issue(1, "error", "could not decode file as UTF-8 or UTF-16 with a BOM")]

    if not text.strip():
        return [Issue(1, "error", "file contains no subtitle cues")]

    issues: list[Issue] = []
    cues: list[Cue] = []
    previous_start = -1
    for first_line, block in cue_blocks(text):
        timing_line = first_line + 1
        if not CUE_NUMBER.fullmatch(block[0]):
            issues.append(Issue(first_line, "error", "expected a positive cue number"))
        if len(block) == 1:
            issues.append(Issue(first_line, "error", "cue is missing its timing line and text"))
            continue
        if len(block) == 2:
            issues.append(Issue(timing_line, "error", "cue is missing subtitle text"))
        timing = TIMING.fullmatch(block[1])
        if timing is None:
            issues.append(Issue(timing_line, "error", "expected HH:MM:SS,mmm --> HH:MM:SS,mmm"))
            continue

        start, end = map(milliseconds, timing.groups())
        if end <= start:
            issues.append(Issue(timing_line, "error", "end time must be later than start time"))
        else:
            cues.append(Cue(start, end, timing_line))
        if start < previous_start:
            issues.append(Issue(timing_line, "error", "start time is earlier than the preceding cue"))
        previous_start = start

    farthest: Cue | None = None
    for cue in sorted(cues, key=lambda cue: cue.start):
        if farthest is not None and cue.start < farthest.end:
            issues.append(Issue(cue.line, "warning", f"cue overlaps the cue timed on line {farthest.line}"))
        if farthest is None or cue.end > farthest.end:
            farthest = cue

    return sorted(issues, key=lambda issue: issue.line)


def main() -> int:
    parser = argparse.ArgumentParser(prog="srt-check", description="Validate SubRip subtitle files.")
    parser.add_argument("--strict", action="store_true", help="Return a failure if any cue overlaps.")
    parser.add_argument("files", metavar="FILE", nargs="+", type=Path, help="Subtitle files to validate.")
    args = parser.parse_args()

    failed = False
    for path in args.files:
        issues = validate(path)
        if not issues:
            print(f"{path}: OK")
        for issue in issues:
            print(f"{path}:{issue.line}: {issue.level}: {issue.message}", file=sys.stderr)
            if issue.level == "error" or args.strict:
                failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
