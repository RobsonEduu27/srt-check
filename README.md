# SRT Check

SRT Check validates SubRip (`.srt`) subtitles before you import them into a video editor or upload them with a video. It reports the file and line number for each issue. Subtitle files stay on your computer.

## Usage

Clone or download this repository. From its root, run the script with Python 3.10 or newer. It uses only the Python standard library.

```sh
python srt_check.py examples/sample.srt
python srt_check.py "episode one.srt" "episode two.srt"
python srt_check.py --strict "episode one.srt"
```

The validator checks cue numbers, timestamps, missing text, reversed or zero-length intervals, and cues whose start times are out of order. It also warns about overlapping cues. Overlaps can be intentional, so use `--strict` when your workflow requires them to fail validation.

Save subtitle files as UTF-8 (with or without a BOM) or UTF-16 with a BOM. The tool reads each file without modifying it. A check exits with status `0` on success, `1` if a file fails validation, or `2` for invalid command-line arguments.

## Em português

Use o SRT Check para conferir suas legendas antes de importar no editor ou publicar o vídeo. Rode `python srt_check.py "minhas legendas.srt"` e veja o arquivo e a linha de cada problema. Use `--strict` se a sua entrega exigir legendas sem sobreposição.

## License

SRT Check is released under the [MIT License](LICENSE).
