"""Build a portable Tk application using only the standard library."""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w") as app:
        for name in ["srt_check.py", "srt_check_gui.py", "LICENSE"]:
            app.writestr(zipfile.ZipInfo(name), (ROOT / name).read_bytes())
        app.writestr(zipfile.ZipInfo("__main__.py"), b"from srt_check_gui import main\nmain()\n")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "SRT-Check.pyzw")
