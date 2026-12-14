"""Desktop smoke tests. A machine without Tk or a display can still run the CLI suite."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

try:
    import srt_check_gui as gui
except ImportError:
    gui = None


@unittest.skipIf(gui is None, "Tk not installed")
class Desktop(unittest.TestCase):
    def setUp(self):
        try:
            self.root = gui.tk.Tk()
        except gui.tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.view = gui.Viewer(self.root)
        self.addCleanup(self.view.worker.shutdown)
        self.examples = Path(__file__).resolve().parents[1] / "examples"

    def test_folder_and_language(self):
        self.view.results = gui.scan([self.examples])
        self.view.refresh()
        self.assertEqual(len(self.view.table.get_children()), 2)
        before = self.view.files.cget("text")
        self.view.switch()
        self.assertNotEqual(before, self.view.files.cget("text"))

    def test_cancel_and_confirm(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "sample.srt"
            src = (self.examples / "zero.srt").read_bytes()
            dest.write_bytes(src)
            self.view.results = gui.scan([dest])
            self.view.refresh()
            self.view.table.selection_set("0-0")
            self.view.selected()
            with patch.object(gui.messagebox, "askyesno", return_value=False):
                self.view.repair()
            self.assertEqual(dest.read_bytes(), src)
            with (
                patch.object(gui.messagebox, "askyesno", return_value=True),
                patch.object(gui.messagebox, "showinfo") as done,
            ):
                self.view.repair()
                done.assert_called_once()
            self.assertEqual((Path(tmp) / "sample.srt.bak").read_bytes(), src)
            self.assertFalse(self.view.results[0].issues)
