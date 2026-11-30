"""Unit tests of hooks.py: the source notes of the short pages.

    cd website && ../.out/docs-venv/bin/python -m unittest
"""
import tempfile
import unittest
from pathlib import Path

from hooks import check_sources


class SourceNotes(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "long.md").write_text("A job took 17.5 to\n21 s, measured on an idle Mac.\n")

    def test_a_note_that_holds_is_removed_from_the_page(self):
        page = 'About 20 seconds.\n\n<!-- source: long.md "took 17.5 to 21 s" -->\n\nNext.\n'
        self.assertEqual(check_sources(page, "p.md", self.root), ("About 20 seconds.\n\n\nNext.\n", []))

    def test_a_figure_that_changed_in_the_long_document_is_reported(self):
        _, problems = check_sources('<!-- source: long.md "took 8 to 12 s" -->\n', "p.md", self.root)
        self.assertEqual(len(problems), 1)
        self.assertIn("long.md no longer contains", problems[0])

    def test_a_missing_file_or_a_malformed_note_is_reported(self):
        _, missing = check_sources('<!-- source: gone.md "x" -->\n', "p.md", self.root)
        _, malformed = check_sources("<!-- source: long.md took 17.5 -->\n", "p.md", self.root)
        self.assertIn("does not exist", missing[0])
        self.assertIn("not of the form", malformed[0])


if __name__ == "__main__":
    unittest.main()
