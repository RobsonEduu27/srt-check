# SRT Check

**Find broken subtitles before importing them into a video editor.** Scan a folder of SubRip files, see the line that needs attention, and optionally repair zero-duration cues with a backup. All checks run locally with Python 3.10+.

[Download v1.0.0](https://github.com/RobsonEduu27/srt-check/releases/tag/v1.0.0) · [Guia em português](README.pt-BR.md) · [Report a bug](https://github.com/RobsonEduu27/srt-check/issues/new/choose) · [Changelog](CHANGELOG.md)

## Try it in a minute

**Desktop** · Download [SRT-Check.pyzw](https://github.com/RobsonEduu27/srt-check/releases/download/v1.0.0/SRT-Check.pyzw) and run `python SRT-Check.pyzw`. On Windows you can also double-click it if Python is associated with `.pyzw`. Choose **Open files** or **Scan folder**. Select a row for the full path. Switch between English and Brazilian Portuguese in the top bar. The desktop app needs Tk, included in the standard Windows Python installer.

**Command line** · Install the wheel directly from this repository's release. The distribution and console command are named `srt-check-local`. The similarly named `srt-check` on PyPI belongs to a different project.

```sh
python -m pip install https://github.com/RobsonEduu27/srt-check/releases/download/v1.0.0/srt_check_local-1.0.0-py3-none-any.whl
srt-check-local --recursive ./captions
```

**From source** · Download and extract the [source archive](https://github.com/RobsonEduu27/srt-check/archive/refs/tags/v1.0.0.zip). The CLI uses the standard library. Run these commands inside the extracted folder.

```sh
python srt_check.py examples/sample.srt
python srt_check.py examples/zero.srt
python srt_check_gui.py
```

The [second example](examples/zero.srt) deliberately starts and ends at the same instant. The second command reports the error and exits with status 1.

```text
examples/zero.srt:2: error [zero] Cue has zero duration.
1 input | 2 cues | 1 error | 0 warnings | 0 repaired
```

## What gets checked

| Finding | Behavior |
| --- | --- |
| Missing or duplicate cue numbers, blank cues, missing separators | Error with a line number |
| Malformed timestamps, reversed intervals, zero duration, starts out of order | Error with a line number |
| Concurrent captions | Warning by default. Use `--strict` to fail on overlaps |
| UTF-8 with or without BOM, UTF-16 LE/BE with BOM | Supported with CR, LF or CRLF line endings |
| Unreadable inputs or directories with no SRT files | Error instead of silent success |

Cue numbers can have gaps. Use the standard `HH:MM:SS,mmm --> HH:MM:SS,mmm` format. A timing line inside a text block triggers a missing-separator diagnostic. Check literal timecodes in dialogue manually.

## Repair a zero-duration cue

Scanning is read-only. To opt in, select the affected file in the app and confirm **Repair selected file**, or run the following on a working copy.

```sh
srt-check-local --fix-zero episode.srt
```

For each affected cue, the new end is the earlier of the next cue's start and one second after the current start. In the example above, the end moves from `00:00:00,500` to `00:00:01,250`. Check the result against the audio.

- A file is skipped if it has other diagnostics, a zero at the end, conflicting cues or no room for a positive duration. A skipped zero remains an error.
- Each proposed file is validated in memory. A byte-for-byte `episode.srt.bak` is created before the original is replaced. Existing backups are never overwritten. Close editors before repair.
- Only end timestamps change. Cue text, numbering, byte order mark and line endings are preserved. To undo, keep a copy of the edited file and restore the original from the backup.

## Editing and automation

For CapCut, Premiere Pro or DaVinci Resolve, validate an exported SRT on disk, review warnings and import the checked file using your editor's subtitle import feature. This is a file-based workflow. The checker does not open editor projects, watch video or assess translation quality.

```sh
srt-check-local "episode one.srt" "episode two.srt"
srt-check-local -r --strict --json ./captions > report.json
```

JSON includes `summary` and `reports`. Each report has `path`, `cues`, `issues`, `repaired` (line numbers) and `backup`. Diagnostics include `line`, `level`, `code` and `message`. Reports omit subtitle text but include file paths. Redact paths before sharing.

Exit codes are `0` for success, `1` for failed checks and `2` for invalid command-line arguments.

To check staged SRT files with [pre-commit](https://pre-commit.com/), add the following to `.pre-commit-config.yaml`.

```yaml
repos:
  - repo: https://github.com/RobsonEduu27/srt-check
    rev: v1.0.0
    hooks:
      - id: srt-check-local
```

## Contributing

Run `python -m unittest discover -s tests -v`. The suite includes a synthetic one-hour track, malformed cues, overlapping ranges, byte-preserving repairs, failed writes and desktop confirmation. Send a small invented example when reporting a bug.

[Contributing](CONTRIBUTING.md) · [Sensitive reports](SECURITY.md) · [MIT license](LICENSE)
