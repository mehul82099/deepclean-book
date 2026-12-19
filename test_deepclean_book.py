import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import deepclean_book as db


def run(path, *argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = db.main(["--file", path] + list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "book.json")

    def r(self, *argv):
        return run(self.path, *argv)


class Parsing(unittest.TestCase):
    def test_amount(self):
        self.assertEqual(db.parse_amount("3500"), 350000)
        self.assertEqual(db.fmt_amount(350000), "Rs 3500.00")

    def test_amount_rejects(self):
        for bad in ("-1", "abc", "1.234"):
            with self.assertRaises(db.BookError):
                db.parse_amount(bad)

    def test_slug(self):
        self.assertEqual(db.slug("Kitchen (chimney + tiles)"), "kitchen-chimney-tiles")


class Jobs(Base):
    def test_add_job(self):
        code, out, _ = self.r("job", "Festival clean", "--provider", "Sparkle Co",
                              "--on", "2026-12-10", "--price", "3500")
        self.assertEqual(code, 0)
        self.assertIn("job festival-clean: Festival clean by Sparkle Co on 2026-12-10, Rs 3500.00", out)

    def test_duplicate_job(self):
        self.r("job", "Festival clean", "--provider", "Sparkle Co", "--on", "2026-12-10",
               "--price", "3500")
        code, _, err = self.r("job", "festival clean", "--provider", "X", "--on", "2026-12-11",
                              "--price", "100")
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)

    def test_line_on_unknown_job(self):
        code, _, err = self.r("line", "ghost", "kitchen", "degrease")
        self.assertEqual(code, 2)
        self.assertIn("add it first", err)


class Lines(Base):
    def setUp(self):
        super().setUp()
        self.r("job", "Festival clean", "--provider", "Sparkle Co", "--on", "2026-12-10",
               "--price", "3500")

    def test_line_ids(self):
        _, out1, _ = self.r("line", "Festival clean", "kitchen", "degrease tiles")
        _, out2, _ = self.r("line", "Festival clean", "bathroom 1", "descaling")
        self.assertIn("line l1 for festival-clean: kitchen, degrease tiles", out1)
        self.assertIn("line l2 for festival-clean: bathroom 1, descaling", out2)

    def test_check_and_duplicate_check(self):
        self.r("line", "Festival clean", "kitchen", "degrease tiles")
        code, out, _ = self.r("check", "l1", "--status", "done")
        self.assertEqual(code, 0)
        self.assertIn("line l1: kitchen degrease tiles marked done", out)
        code, _, err = self.r("check", "l1", "--status", "no")
        self.assertEqual(code, 2)
        self.assertIn("already checked as done", err)

    def test_check_unknown_line(self):
        code, _, err = self.r("check", "l9", "--status", "done")
        self.assertEqual(code, 2)
        self.assertIn("no scope line", err)

    def test_bad_status(self):
        self.r("line", "Festival clean", "kitchen", "degrease")
        code, _, _ = self.r("check", "l1", "--status", "maybe")
        self.assertEqual(code, 2)


class Report(Base):
    def setUp(self):
        super().setUp()
        self.r("job", "Festival clean", "--provider", "Sparkle Co", "--on", "2026-12-10",
               "--price", "4000")
        for room, task in [("kitchen", "degrease tiles"), ("kitchen", "chimney"),
                           ("bathroom 1", "descaling"), ("living room", "sofa vacuum"),
                           ("balcony", "floor scrub")]:
            self.r("line", "Festival clean", room, task)
        self.r("check", "l1", "--status", "done")
        self.r("check", "l2", "--status", "done")
        self.r("check", "l3", "--status", "partial", "--note", "taps skipped")
        self.r("check", "l4", "--status", "no", "--note", "sofa not touched")

    def test_counts_and_coverage(self):
        code, out, _ = self.r("report", "--as-of", "2026-12-12")
        self.assertEqual(code, 0)
        self.assertIn("scope lines: 5, done 2, partial 1, not done 1, unchecked 1", out)
        self.assertIn("coverage: 50% (a partial line counts as half)", out)

    def test_price_per_completed_line(self):
        _, out, _ = self.r("report", "--as-of", "2026-12-12")
        self.assertIn("price per completed line: Rs 2000.00", out)

    def test_missed_lines_listed(self):
        _, out, _ = self.r("report", "--as-of", "2026-12-12")
        self.assertIn("not done: l4 living room, sofa vacuum (sofa not touched)", out)
        self.assertIn("partial: l3 bathroom 1, descaling (taps skipped)", out)

    def test_flags(self):
        _, out, _ = self.r("report", "--as-of", "2026-12-12")
        self.assertIn("! NOT DONE: 1 line(s) were paid for and not done", out)
        self.assertIn("! PARTIAL: 1 line(s) only partly done", out)
        self.assertIn("! UNCHECKED: 1 line(s) have no result yet", out)

    def test_no_checks_flag(self):
        self.r("job", "Second clean", "--provider", "Other Co", "--on", "2026-12-11",
               "--price", "1000")
        self.r("line", "Second clean", "kitchen", "wipe")
        _, out, _ = self.r("report", "Second clean", "--as-of", "2026-12-12")
        self.assertIn("! NO CHECKS: nothing on this job has been inspected yet", out)

    def test_job_without_lines(self):
        self.r("job", "Empty job", "--provider", "X", "--on", "2026-12-11", "--price", "500")
        _, out, _ = self.r("report", "Empty job", "--as-of", "2026-12-12")
        self.assertIn("no scope lines recorded", out)

    def test_job_after_as_of_skipped(self):
        _, out, _ = self.r("report", "--as-of", "2026-12-01")
        self.assertNotIn("Festival clean", out)

    def test_empty_book(self):
        empty = os.path.join(self.dir.name, "empty.json")
        code, out, _ = run(empty, "report", "--as-of", "2026-12-12")
        self.assertEqual(code, 0)
        self.assertIn("no jobs yet", out)
        self.assertFalse(os.path.exists(empty))

    def test_report_is_read_only(self):
        with open(self.path, "rb") as fh:
            before = fh.read()
        self.r("report", "--as-of", "2026-12-12")
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(), before)


class Durability(Base):
    def test_failed_write_keeps_old_file(self):
        self.r("job", "A", "--provider", "X", "--on", "2026-12-10", "--price", "100")
        with open(self.path, "rb") as fh:
            before = fh.read()
        with mock.patch("os.replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                run(self.path, "job", "B", "--provider", "X", "--on", "2026-12-10", "--price", "100")
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(), before)
        leftovers = [n for n in os.listdir(self.dir.name) if n.startswith(".deepclean-book-")]
        self.assertEqual(leftovers, [])

    def test_corrupt_file(self):
        with open(self.path, "w") as fh:
            fh.write("{not json")
        code, _, err = self.r("report", "--as-of", "2026-12-12")
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_store_shape(self):
        self.r("job", "A", "--provider", "X", "--on", "2026-12-10", "--price", "100")
        self.r("line", "A", "kitchen", "wipe")
        with open(self.path) as fh:
            data = json.load(fh)
        self.assertEqual(data["lines"][0]["status"], "unchecked")
        self.assertEqual(data["next_line"], 2)

    def test_missing_required_arg_exit_2(self):
        self.assertEqual(self.r("job", "A")[0], 2)


if __name__ == "__main__":
    unittest.main()
