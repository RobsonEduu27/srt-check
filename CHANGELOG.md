# Changelog

## 1.0.0 · 2026-12-14

First packaged release.

- Check directories and nested folders, with structured JSON for automation.
- Review line numbers in a desktop interface in English or Brazilian Portuguese.
- Repair bounded zero-duration cues with explicit consent and an exclusive backup. Changed files are rechecked in memory before replacement.
- Flag repeated cue numbers and timing lines hidden inside subtitle text. Support CR, LF and CRLF line endings.
- Install from a wheel, run the desktop archive with Python or use the pre-commit hook.
- Cover detection, encoding, backup handling and the desktop confirmation flow with automated tests.

### For existing users

`python srt_check.py file.srt` and `--strict` remain available. Use `--json` if you parse the output. Human-readable diagnostics now include codes and a summary. The Python `Issue` object is a dataclass with a new `code` field. Read named attributes instead of unpacking a tuple.
