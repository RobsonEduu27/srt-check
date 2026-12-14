import codecs
import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import srt_check as s

A = "1\n00:00:00,500 --> 00:00:01,000\nPrivate text."
B = "2\n00:00:01,000 --> 00:00:03,000\nCafé."
ZERO = A.replace("01,000", "00,500")
GOOD = A + "\n\n" + B
BAD = ZERO + "\n\n" + B
OVERLAP = GOOD.replace("01,000 -->", "00,850 -->")


class Validation(unittest.TestCase):
    def codes(self, text):
        return [(i.line, i.code) for i in s.analyze(text, "synthetic.srt")[0].issues]

    def test_line_endings(self):
        for nl in ("\n", "\r", "\r\n"):
            with self.subTest(nl=nl):
                self.assertEqual(self.codes(GOOD.replace("\n", nl)), [])

    def test_blank_file(self):
        self.assertEqual(self.codes("\t\n  "), [(1, "empty")])

    def test_multiline_text_and_coordinates(self):
        text = A.replace("01,000", "01,000 X1:-1 X2:2 Y1:0 Y2:10")
        self.assertEqual(self.codes(text + "\n42\nA --> B\n\n" + B), [])

    def test_nonconsecutive_numbers_allowed(self):
        self.assertEqual(self.codes(GOOD.replace("\n2\n", "\n42\n")), [])

    def test_duplicate_with_leading_zeros(self):
        self.assertEqual(self.codes(GOOD.replace("\n2\n", "\n001\n")), [(5, "duplicate")])

    def test_missing_separator_cannot_hide_next_timestamp(self):
        malformed = A + "\n" + B.replace("03,000", "00,100")
        self.assertEqual(self.codes(malformed), [(5, "separator")])

    def test_invalid_number(self):
        self.assertEqual(self.codes("0" + A[1:]), [(1, "number")])

    def test_missing_cue_body(self):
        self.assertEqual(self.codes("1"), [(1, "incomplete")])
        self.assertEqual(self.codes(A.rsplit("\n", 1)[0]), [(2, "text")])

    def test_bad_time(self):
        for bad in ["00:60:00,000", "00:00:60,000", "00:00:00.000", "00:00:00,12"]:
            self.assertEqual(self.codes(A.replace("00:00:00,500", bad)), [(2, "timing")])

    def test_reversed_or_zero(self):
        self.assertEqual(self.codes(ZERO), [(2, "zero")])
        self.assertEqual(self.codes(A.replace("01,000", "00,200")), [(2, "reversed")])

    def test_order(self):
        self.assertEqual(self.codes(B + "\n\n" + A), [(6, "order")])

    def test_nested_overlaps(self):
        long = A.replace("01,000", "10,000")
        third = "3\n00:00:04,000 --> 00:00:06,000\nC"
        report, _ = s.analyze("\n\n".join((long, B, third)), "test")
        self.assertEqual([i.line for i in report.issues], [6, 10])
        self.assertFalse(report.failed())
        self.assertTrue(report.failed(True))

    def test_clock_roundtrip(self):
        for ms in (0, 1, 59999, 60000, 3600000, 359999999):
            self.assertEqual(s.milliseconds(s.timestamp(ms)), ms)


class Files(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.path = self.root / "clip é.srt"
        self.backup = self.root / "clip é.srt.bak"
        self.path.write_bytes(BAD.encode())

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = s.main(list(map(str, args)))
        return rc, out.getvalue(), err.getvalue()

    def test_default_never_writes(self):
        self.assertEqual(s.validate(self.path)[0].code, "zero")
        self.assertEqual(self.run_cli(self.path)[0], 1)
        self.assertEqual(self.path.read_bytes(), BAD.encode())
        self.assertFalse(self.backup.exists())

    def test_json_omits_text(self):
        rc, out, err = self.run_cli("--json", self.path)
        self.assertEqual((rc, err), (1, ""))
        self.assertNotIn("Private", out)
        data = json.loads(out)
        self.assertEqual(data["summary"]["cues"], 2)
        self.assertEqual(data["reports"][0]["issues"][0]["line"], 2)

    def test_exit_codes(self):
        self.path.write_bytes(OVERLAP.encode())
        self.assertEqual(self.run_cli(self.path)[0], 0)
        self.assertEqual(self.run_cli("--strict", self.path)[0], 1)
        with self.assertRaises(SystemExit) as caught:
            self.run_cli("--strict")
        self.assertEqual(caught.exception.code, 2)

    def test_large_track_and_multiple_fixes(self):
        # Two deliberately empty intervals inside a one-hour synthetic track.
        blocks = []
        for n in range(3600):
            start = s.timestamp(n * 1000)
            end = start if n in (15, 3518) else s.timestamp(n * 1000 + 750)
            blocks.append(f"{n + 1}\n{start} --> {end}\nCaption {n}")
        self.path.write_bytes("\n\n".join(blocks).encode())
        rc, out, _ = self.run_cli("--json", "--fix-zero", self.path)
        data = json.loads(out)
        self.assertEqual(rc, 0)
        self.assertEqual(data["summary"]["cues"], 3600)
        self.assertEqual(data["summary"]["repaired"], 2)
        self.assertEqual(data["reports"][0]["repaired"], [62, 14074])
        self.assertEqual(s.validate(self.path), [])

    def test_encoding_error_and_missing_file(self):
        self.path.write_bytes(b"\xff\x80")
        self.assertEqual(s.validate(self.path)[0].code, "encoding")
        self.assertEqual(s.validate(self.root / "missing.srt")[0].code, "read")

    def test_recursive_discovery_deduplicates_and_filters(self):
        nested = self.root / "sub"
        nested.mkdir()
        other = nested / "two.SRT"
        other.write_bytes(GOOD.encode())
        (nested / "ignore.txt").write_bytes(BAD.encode())
        self.assertEqual(s.discover([self.root]), ([self.path], []))
        self.assertEqual(s.discover([self.root, self.path], True), ([self.path, other], []))
        rc, out, _ = self.run_cli("-r", "--json", self.root)
        self.assertEqual(rc, 1)
        self.assertEqual(json.loads(out)["summary"]["inputs"], 2)

    def test_empty_directory_fails(self):
        empty = self.root / "empty"
        empty.mkdir()
        self.assertEqual(self.run_cli(empty)[0], 1)

    def test_repair_preserves_bom_and_line_endings(self):
        for encoding, bom in [
            ("utf-8", b""),
            ("utf-8", codecs.BOM_UTF8),
            ("utf-16-le", codecs.BOM_UTF16_LE),
            ("utf-16-be", codecs.BOM_UTF16_BE),
        ]:
            for nl in ("\n", "\r\n", "\r"):
                with self.subTest(encoding=encoding, nl=nl):
                    before = bom + BAD.replace("\n", nl).encode(encoding)
                    after = bom + GOOD.replace("\n", nl).encode(encoding)
                    self.path.write_bytes(before)
                    report = s.check_file(self.path, fix_zero=True)
                    self.assertEqual(report.repaired, [2])
                    self.assertEqual(self.backup.read_bytes(), before)
                    self.assertEqual(self.path.read_bytes(), after)
                    self.assertEqual(s.validate(self.path), [])
                    self.backup.unlink()

    def test_preserves_whitespace_and_coordinates(self):
        before = BAD.replace("--> 00:00:00,500", "-->\t00:00:00,500 X1:1 X2:2 Y1:3 Y2:4  ")
        self.path.write_bytes(before.encode())
        self.assertEqual(self.run_cli("--fix-zero", self.path)[0], 0)
        self.assertEqual(
            self.path.read_bytes(),
            before.replace("-->\t00:00:00,500", "-->\t00:00:01,000").encode(),
        )

    def test_repair_caps_duration(self):
        self.path.write_bytes(BAD.replace("01,000 -->", "02,000 -->").encode())
        self.assertEqual(s.check_file(self.path, fix_zero=True).issues, [])
        self.assertIn(b"--> 00:00:01,500", self.path.read_bytes())

    def test_unsafe_repairs_skipped(self):
        for unsafe in [
            ZERO,
            BAD.replace("01,000 -->", "00,500 -->"),
            BAD.replace("\n2\n", "\n1\n"),
            BAD.replace("03,000", "01,000"),
            BAD.replace("03,000", "00,400"),
            OVERLAP + "\n\n3\n00:00:05,000 --> 00:00:05,000\nC",
            A + "\n\n" + ZERO.replace("1\n", "3\n") + "\n\n" + B,
        ]:
            self.path.write_bytes(unsafe.encode())
            self.assertFalse(s.check_file(self.path, fix_zero=True).repaired)
            self.assertEqual(self.path.read_bytes(), unsafe.encode())
            self.assertFalse(self.backup.exists())

    def test_existing_backup_never_overwritten(self):
        self.backup.write_bytes(b"keep")
        report = s.check_file(self.path, fix_zero=True)
        self.assertEqual(report.issues[-1].code, "backup")
        self.assertEqual(self.backup.read_bytes(), b"keep")
        self.assertEqual(self.path.read_bytes(), BAD.encode())

    def test_skip_non_srt(self):
        other = self.root / "file.txt"
        other.write_bytes(BAD.encode())
        self.assertTrue(s.check_file(other, fix_zero=True).failed())
        self.assertEqual(other.read_bytes(), BAD.encode())

    def test_hard_link_is_not_repaired(self):
        alias = self.root / "linked.srt"
        try:
            os.link(self.path, alias)
        except OSError:
            self.skipTest("Hard links unavailable here")
        self.assertTrue(s.check_file(alias, fix_zero=True).failed())
        self.assertEqual(alias.read_bytes(), BAD.encode())

    def test_concurrent_edit_is_preserved(self):
        self.path.write_bytes(b"newer")
        with self.assertRaises(ValueError):
            s.replace_with_backup(self.path, BAD.encode(), GOOD.encode())
        self.assertEqual(self.path.read_bytes(), b"newer")
        self.assertFalse(self.backup.exists())

    def test_failed_replace_preserves_source_and_backup(self):
        with patch("srt_check.os.replace", side_effect=PermissionError("locked")):
            self.assertTrue(s.check_file(self.path, fix_zero=True).failed())
        self.assertEqual(self.path.read_bytes(), BAD.encode())
        self.assertEqual(self.backup.read_bytes(), BAD.encode())
        self.assertEqual(set(self.root.iterdir()), {self.path, self.backup})

    def test_idempotent_run(self):
        first = s.check_file(self.path, fix_zero=True)
        second = s.check_file(self.path, fix_zero=True)
        self.assertEqual(first.backup, str(self.backup))
        self.assertFalse(second.repaired)
        self.assertFalse(second.issues)
        self.assertEqual(self.backup.read_bytes(), BAD.encode())


if __name__ == "__main__":
    unittest.main()
