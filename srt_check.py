"""Offline SubRip checks and conservative, opt-in repairs."""

import argparse
import codecs
import json
import os
import re
import stat
import sys
import tempfile
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import NamedTuple

__version__ = "1.0.0"
CUE_NUMBER = re.compile(r"0*[1-9][0-9]*")
CLOCK = r"[0-9]{2}:[0-5][0-9]:[0-5][0-9],[0-9]{3}"
TIMING = re.compile(
    rf"({CLOCK})[ \t]*-->[ \t]*({CLOCK})"
    r"(?:[ \t]+X1:-?[0-9]+[ \t]+X2:-?[0-9]+"
    r"[ \t]+Y1:-?[0-9]+[ \t]+Y2:-?[0-9]+)?"
)
CLOCK_PREFIX = re.compile(r"[0-9]+:[0-9]+:[0-9]+[,.][0-9]+\s*-->")


@dataclass(frozen=True)
class Issue:
    line: int
    level: str
    code: str
    message: str


@dataclass
class Report:
    path: str
    cues: int = 0
    issues: list[Issue] = field(default_factory=list)
    repaired: list[int] = field(default_factory=list)
    backup: str | None = None

    def failed(self, strict: bool = False) -> bool:
        return any(i.level == "error" or strict for i in self.issues)

    def error(self, line: int, code: str, message: str) -> None:
        self.issues.append(Issue(line, "error", code, message))


class Cue(NamedTuple):
    start: int
    end: int
    line: int


def cue_blocks(text: str) -> Iterator[tuple[int, list[str]]]:
    first_line = 1
    block: list[str] = []
    for line_number, raw in enumerate(re.split(r"\r\n?|\n", text), start=1):
        line = raw.strip()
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


def timestamp(ms: int) -> str:
    seconds, millis = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"


def decode(data: bytes) -> tuple[str, str, bytes]:
    for bom, encoding in (
        (codecs.BOM_UTF8, "utf-8"),
        (codecs.BOM_UTF16_LE, "utf-16-le"),
        (codecs.BOM_UTF16_BE, "utf-16-be"),
    ):
        if data.startswith(bom):
            return data[len(bom) :].decode(encoding), encoding, bom
    return data.decode("utf-8"), "utf-8", b""


def analyze(text: str, path: str) -> tuple[Report, list[Cue]]:
    report = Report(path)
    seen: dict[str, int] = {}
    cues: list[Cue] = []
    for first, block in cue_blocks(text):
        report.cues += 1
        number = block[0].lstrip("0")
        if not CUE_NUMBER.fullmatch(block[0]):
            report.error(first, "number", "Expected a positive cue number.")
        elif number in seen:
            report.error(first, "duplicate", f"Cue number already used on line {seen[number]}.")
        else:
            seen[number] = first
        if len(block) == 1:
            report.error(first, "incomplete", "Cue is missing its timing line and text.")
            continue
        line = first + 1
        if len(block) == 2:
            report.error(line, "text", "Cue is missing subtitle text.")
        for index in range(2, len(block)):
            if CLOCK_PREFIX.match(block[index]):
                report.error(
                    first + index,
                    "separator",
                    "Timing inside text. Check for a missing blank line.",
                )
        timing = TIMING.fullmatch(block[1])
        if not timing:
            report.error(line, "timing", "Expected HH:MM:SS,mmm --> HH:MM:SS,mmm.")
            continue
        start, end = map(milliseconds, timing.groups())
        if end < start:
            report.error(line, "reversed", "End time precedes start time.")
        if end == start:
            report.error(line, "zero", "Cue has zero duration.")
        if cues and start < cues[-1].start:
            report.error(line, "order", "Start time is earlier than the preceding cue.")
        cues.append(Cue(start, end, line))
    if not report.cues:
        report.error(1, "empty", "File contains no subtitle cues.")

    farthest: Cue | None = None
    for cue in sorted(cues, key=lambda c: c.start):
        if cue.end <= cue.start:
            continue
        if farthest and cue.start < farthest.end:
            report.issues.append(
                Issue(
                    cue.line,
                    "warning",
                    "overlap",
                    f"Cue overlaps the cue timed on line {farthest.line}.",
                )
            )
        if not farthest or cue.end > farthest.end:
            farthest = cue
    report.issues.sort(key=lambda i: i.line)
    return report, cues


def repair_plan(text: str, report: Report, cues: list[Cue]) -> tuple[str, list[int]]:
    """Only fix a file when every zero has a safe, bounded interval."""
    if not report.issues or any(i.code != "zero" for i in report.issues):
        return text, []
    lines = re.split(r"(\r\n?|\n)", text)
    changed = []
    for n, cue in enumerate(cues):
        if cue.end != cue.start:
            continue
        if n + 1 == len(cues) or (n and cues[n - 1].end > cue.start):
            return text, []
        end = min(cue.start + 1000, cues[n + 1].start)
        if end <= cue.start:
            return text, []
        index = 2 * (cue.line - 1)
        raw = lines[index]
        match = TIMING.search(raw)
        if not match:
            return text, []
        lines[index] = raw[: match.start(2)] + timestamp(end) + raw[match.end(2) :]
        changed.append(cue.line)
    return "".join(lines), changed


def replace_with_backup(path: Path, before: bytes, after: bytes) -> Path:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or path.suffix.lower() != ".srt":
        raise ValueError("Repair requires a regular, unlinked .srt file.")
    backup = path.with_name(path.name + ".bak")
    temp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    staging = Path(temp.name)
    try:
        with temp:
            temp.write(after)
            temp.flush()
            os.fsync(temp.fileno())
        staging.chmod(stat.S_IMODE(info.st_mode) & 0o777)
        if path.read_bytes() != before:
            raise ValueError("The file changed during validation. Run the check again.")
        # Exclusive creation prevents a second run from overwriting an earlier backup.
        with open(backup, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as saved:
            saved.write(before)
            saved.flush()
            os.fsync(saved.fileno())
        if backup.read_bytes() != before or path.is_symlink() or path.read_bytes() != before:
            raise ValueError("Backup or source changed. Original left in place.")
        os.replace(staging, path)
    finally:
        staging.unlink(missing_ok=True)
    return backup


def check_file(path: Path, *, fix_zero: bool = False) -> Report:
    report = Report(str(path))
    try:
        if not path.is_file():
            report.error(1, "read", "Expected an existing regular file.")
            return report
        data = path.read_bytes()
        text, encoding, bom = decode(data)
    except UnicodeDecodeError:
        report.error(1, "encoding", "Expected UTF-8 or UTF-16 with a BOM.")
        return report
    except OSError as exc:
        report.error(1, "read", f"Could not read file: {exc.strerror or type(exc).__name__}.")
        return report
    report, cues = analyze(text, str(path))
    if not fix_zero:
        return report
    updated, changed = repair_plan(text, report, cues)
    if not changed:
        return report
    verified, _ = analyze(updated, str(path))
    if verified.issues or verified.cues != report.cues:
        report.error(1, "repair", "The proposed change failed validation.")
        return report
    try:
        backup = replace_with_backup(path, data, bom + updated.encode(encoding))
    except FileExistsError:
        report.error(1, "backup", "Backup already exists. Preserve it before retrying.")
    except (OSError, ValueError) as exc:
        report.error(
            1,
            "repair",
            str(exc)
            if isinstance(exc, ValueError)
            else f"Could not save repair: {exc.strerror or type(exc).__name__}.",
        )
    else:
        verified.repaired = changed
        verified.backup = str(backup)
        return verified
    return report


def validate(path: Path) -> list[Issue]:
    """Return diagnostics without writing to the input."""
    return check_file(path).issues


def is_link(path: Path) -> bool:
    """Skip symlinks and Windows junctions while traversing directories."""
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def discover(paths: list[Path], recursive: bool = False) -> tuple[list[Path], list[Report]]:
    files: dict[str, Path] = {}
    errors: list[Report] = []

    def unreadable(exc: OSError) -> None:
        item = Report(str(exc.filename or "directory"))
        item.error(1, "directory", "Could not read directory.")
        errors.append(item)

    def add(path: Path) -> None:
        files.setdefault(os.path.normcase(os.path.abspath(path)), path)

    for path in paths:
        if not path.is_dir():
            add(path)
            continue
        found = False
        for folder, dirs, names in os.walk(path, onerror=unreadable):
            dirs[:] = sorted(d for d in dirs if not is_link(Path(folder) / d))
            for name in sorted(names):
                target = Path(folder) / name
                if target.suffix.lower() == ".srt" and not is_link(target):
                    found = True
                    add(target)
            if not recursive:
                break
        if not found:
            item = Report(str(path))
            item.error(1, "directory", "No .srt files found. Use --recursive for subfolders.")
            errors.append(item)
    return list(files.values()), errors


def summary(reports: list[Report]) -> dict[str, int]:
    return {
        "inputs": len(reports),
        "cues": sum(r.cues for r in reports),
        "errors": sum(i.level == "error" for r in reports for i in r.issues),
        "warnings": sum(i.level == "warning" for r in reports for i in r.issues),
        "repaired": sum(len(r.repaired) for r in reports),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="srt-check-local", description="Check SubRip subtitles offline."
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--strict", action="store_true", help="Fail on overlaps as well as errors.")
    parser.add_argument("-r", "--recursive", action="store_true", help="Search subfolders.")
    parser.add_argument("--json", action="store_true", help="Write one JSON report to stdout.")
    parser.add_argument(
        "--fix-zero",
        action="store_true",
        help="Repair bounded zero-duration cues in place with a .srt.bak backup.",
    )
    parser.add_argument("files", metavar="PATH", nargs="+", type=Path, help="File or directory.")
    args = parser.parse_args(argv)
    paths, reports = discover(args.files, args.recursive)
    reports.extend(check_file(p, fix_zero=args.fix_zero) for p in paths)
    stats = summary(reports)
    if args.json:
        print(json.dumps({"summary": stats, "reports": [asdict(r) for r in reports]}))
    else:
        for report in reports:
            if report.repaired:
                print(f"{report.path}: repaired lines {report.repaired}, backup: {report.backup}")
            if not report.issues:
                unit = "cue" if report.cues == 1 else "cues"
                print(f"{report.path}: OK ({report.cues} {unit})")
            for i in report.issues:
                print(f"{report.path}:{i.line}: {i.level} [{i.code}] {i.message}", file=sys.stderr)
        print(
            " | ".join(
                f"{n} {name.removesuffix('s') if n == 1 else name}" for name, n in stats.items()
            )
        )
    return int(any(r.failed(args.strict) for r in reports))


if __name__ == "__main__":
    sys.exit(main())
