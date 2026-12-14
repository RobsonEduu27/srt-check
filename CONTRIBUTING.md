# Contributing to SRT Check

A report with two invented cues and the expected result is usually enough to reproduce a parsing problem. Include your operating system, Python version and encoding. Use [GitHub Issues](https://github.com/RobsonEduu27/srt-check/issues) for ordinary bugs and [the reporting policy](SECURITY.md) for sensitive issues.

## Run the suite

Use Python 3.10 or later. The validator and tests use the standard library.

```sh
python -m unittest discover -s tests -v
python srt_check.py examples/sample.srt
python srt_check.py --json examples/zero.srt
```

The last command intentionally exits with status 1. The desktop tests need Tk and a display. They skip if either is unavailable. Run them locally with a display to exercise the language switch, file selection and repair confirmation.

For changes to parsing or repair, include a minimal synthetic regression test. Preserve the byte order mark, line endings and cue text. Check both success and refusal cases. Avoid new runtime dependencies and avoid logging caption text.

## Package locally

From a clean checkout with the `build` package installed, run the following.

```sh
python -m build
python tools/build_desktop.py
```

The desktop archive is a Python zip application. To inspect it, use `python -m zipfile -l dist/SRT-Check.pyzw`. Install the generated wheel in an empty virtual environment and test the command from outside the repository. Keep real project files out of the build and issue tracker.
