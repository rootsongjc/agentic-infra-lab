"""Unit tests of the documentation build hooks.

    cd website && ../.out/docs-venv/bin/python -m unittest
"""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from mkdocs.exceptions import PluginError
from selectolax.lexbor import LexborHTMLParser

from hooks import _state, _write_search_indexes, check_sources, on_page_content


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


class DiagramCaptions(unittest.TestCase):
    def render(self, markup):
        page = SimpleNamespace(file=SimpleNamespace(src_uri="stack.md"))
        with patch.dict(_state, repo_links=True):
            return LexborHTMLParser(on_page_content(markup, page, None, None))

    def test_caption_preserves_the_accessible_name_as_text(self):
        tree = self.render('<p><img src="lab.svg" alt="K3s &amp; OrbStack"></p>')
        figure = tree.css_first("figure.doc-figure")
        self.assertEqual(figure.css_first("img").attributes["alt"], "K3s & OrbStack")
        self.assertEqual(figure.css_first("figcaption").text(), "K3s & OrbStack")

    def test_missing_description_names_the_image_and_source_page(self):
        with self.assertRaisesRegex(PluginError, r"stack.md:.*lab.svg"):
            self.render('<p><img src="lab.svg"></p>')


class LanguageSearch(unittest.TestCase):
    def test_each_index_contains_only_its_own_translated_pages_and_sections(self):
        locales = [SimpleNamespace(locale=lang, default=lang == "en", build=True) for lang in ("en", "zh")]
        locations = ["", "faq/", "faq/#test", "guide/", "zh/", "zh/faq/", "zh/faq/#test", "zh/guide/#test"]
        config = {"lang": ["en", "zh"], "separator": " "}
        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory)
            relative = Path("search/search_index.json")
            (site / relative).parent.mkdir()
            (site / relative).write_text(json.dumps({"config": config, "docs": [{"location": p} for p in locations]}))
            _write_search_indexes(site, locales, {"zh/guide/"})
            for prefix, lang, expected in [
                ("", "en", ["", "faq/", "faq/#test", "guide/"]),
                ("zh", "zh", ["", "faq/", "faq/#test"]),
            ]:
                index = json.loads((site / prefix / relative).read_text())
                self.assertEqual(index["config"], {**config, "lang": [lang]})
                self.assertEqual([item["location"] for item in index["docs"]], expected)


if __name__ == "__main__":
    unittest.main()
