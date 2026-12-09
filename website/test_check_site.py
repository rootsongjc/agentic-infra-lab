"""Unit tests of check_site.py: what the comparison with the live site allows for.

    python3 -m unittest discover -s website -p 'test_*.py'
"""
import unittest

import re

import tempfile

import yaml
from pathlib import Path

from check_site import check_redirects, compare, expected_pages, patterns, redirected, redirects, search

BUILT = (b"<html><body><!--email_off--><p>npm i @deepseek-ai/dsh@0.2.2-rc.1</p>"
         b"<!--/email_off--></body></html>\n")
BEACON = (b'<script defer src="https://static.cloudflareinsights.com/beacon.min.js/v1" '
          b'data-cf-beacon=\'{"token": "x"}\'></script>\n')
UNMARKED = BUILT.replace(b"<!--email_off-->", b"").replace(b"<!--/email_off-->", b"")


class Compare(unittest.TestCase):
    def test_served_as_built(self):
        self.assertEqual(compare(BUILT, BUILT), ("", 0, 0))

    def test_proxy_removed_the_markers(self):
        self.assertEqual(len(BUILT) - len(UNMARKED), 33)
        self.assertEqual(compare(UNMARKED, BUILT), ("", 0, 2))

    def test_markers_removed_and_analytics_added(self):
        served = UNMARKED.replace(b"</body>", BEACON + b"</body>")
        self.assertEqual(compare(served, BUILT), ("", 1, 2))

    def test_other_difference_is_still_reported(self):
        obfuscated = UNMARKED.replace(b"@deepseek-ai/dsh@0.2.2-rc.1", b'<a href="/cdn-cgi/l/email-protection">x</a>')
        for served in (obfuscated, UNMARKED.replace(b"npm i", b"npm install"), BUILT + b"extra"):
            differs, _, _ = compare(served, BUILT)
            self.assertIn("is not what was built", differs)

    def test_only_one_marker_removed_is_reported(self):
        served = BUILT.replace(b"<!--/email_off-->", b"")
        self.assertIn("is not what was built", compare(served, BUILT)[0])



class Diagrams(unittest.TestCase):
    """The text inside a published diagram is searched; the logos embedded in it are not."""

    PATTERNS = [re.compile(p, re.IGNORECASE) for p in ("tailnet", "sk-[0-9a-f]{4}", "资源组")]

    def test_a_label_is_found(self):
        svg = '<svg><text x="1" y="2">over the tailnet</text></svg>'
        self.assertEqual(len(search("docs/assets/diagrams/a.svg", svg, self.PATTERNS)), 1)

    def test_a_label_behind_character_references_is_found(self):
        svg = "<svg><text>&#36164;&#28304;&#32452;</text><text>tail&#110;et</text></svg>"
        self.assertEqual(len(search("a.svg", svg, self.PATTERNS)), 2)

    def test_an_embedded_logo_is_not_text(self):
        svg = '<svg><image xlink:href="data:image/svg+xml;base64,AAtailnetAAsk-0123BB=="/><text>K3s</text></svg>'
        self.assertEqual(search("a.svg", svg, self.PATTERNS), [])

    def test_a_page_is_searched_as_it_is(self):
        page = '<p>src="data:image/png;base64,tailnet"</p>'
        self.assertEqual(len(search("index.html", page, self.PATTERNS)), 1)


class Event(unittest.TestCase):
    """The rules file itself: the event is neither named nor dated, in a page or a diagram."""
    RULES = [re.compile(p, re.IGNORECASE) for p in yaml.safe_load(
        (Path(__file__).parent / "public.yml").read_text(encoding="utf-8"))["forbidden"]]

    def test_the_name_and_the_date_are_caught(self):
        for text in ("at the AAIF Beijing Meetup", "on 2026-12-12", "December 12, 2026", "12 Dec",
                     "2026 年 12 月 12 日", "12月12日", "北京 Meetup", "Meetup 北京站"):
            self.assertTrue(search("demo/index.html", f"<p>{text}</p>", self.RULES), text)
        svg = "<svg><text>AA&#73;F</text><text>12 &#26376; 12 &#26085;</text></svg>"
        self.assertEqual(len(search("diagrams/a.svg", svg, self.RULES)), 2)

    def test_internal_labels_are_caught(self):
        for text in ("bare-metal server cp-0", "gpu-0 is tainted", "BASELINE OF EXPERIMENT 2", "实验 2 的基线",
                     "P0: the Local option", "profiles minimal, full", "optional (full profile)",
                     "profile：minimal、full", "see design.md"):
            self.assertTrue(search("diagrams/a.svg", f"<svg><text>{text}</text></svg>", self.RULES), text)
        for text in ("a control node and a GPU node", "baseline for comparison", "three experiments",
                     "make deploy PROFILE=local", "profiles/local/profile.yaml", "for every profile"):
            self.assertEqual(search("demo/index.html", f"<p>{text}</p>", self.RULES), [], text)

    def test_a_meetup_talk_is_allowed(self):
        for text in ("a live demo in a meetup talk", "一次 meetup 的分享", "Kubernetes 1.37.2", "12 checks"):
            self.assertEqual(search("demo/index.html", f"<p>{text}</p>", self.RULES), [], text)


class RepositoryLinks(unittest.TestCase):
    def test_repository_home_is_allowed_and_file_links_are_flagged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = "https://github.com/owner/project"
            (root / "mkdocs.yml").write_text(f"repo_url: {repo}\n", encoding="utf-8")
            rules = patterns({"repository_links": False}, root)

        self.assertEqual(search("index.html", f'<a href="{repo}">GitHub</a>', rules), [])
        self.assertTrue(search("index.html", f'<a href="{repo}/blob/main/README.md">File</a>', rules))


class Redirects(unittest.TestCase):
    RULES = redirects("# moved\n/docs/local/ /try-it/ 301\n/components/* /stack/ 301\n"
                      "/docs/assets/diagrams/* /diagrams/:splat 301\n")

    def site(self, *pages):
        root = Path(tempfile.mkdtemp())
        for page in pages:
            (root / page).mkdir(parents=True)
            (root / page / "index.html").write_text("x")
        return root

    def test_first_match_and_splat(self):
        self.assertEqual(redirected("/docs/local/", self.RULES), "/try-it/")
        self.assertEqual(redirected("/components/hami/", self.RULES), "/stack/")
        self.assertEqual(redirected("/docs/assets/diagrams/a.svg", self.RULES), "/diagrams/a.svg")
        self.assertIsNone(redirected("/docs/runbook/", self.RULES))

    def test_a_rule_may_not_match_an_excluded_page(self):
        site = self.site("try-it", "stack")
        self.assertEqual(check_redirects(self.RULES, site, ["docs/runbook/"]), [])
        caught = check_redirects(redirects("/docs/* / 301"), site, ["docs/runbook/"])
        self.assertTrue(any("must stay a 404" in line for line in caught))

    def test_a_rule_must_lead_to_a_built_page(self):
        found = check_redirects(self.RULES, self.site("stack"), [])
        self.assertEqual(len(found), 1)
        self.assertIn("/try-it/, which is not a page", found[0])


class Pages(unittest.TestCase):
    def test_only_the_pages_of_the_directory(self):
        root = Path(tempfile.mkdtemp())
        for name in ("index.md", "index.zh.md", "demo.md", "demo.zh.md"):
            (root / name).write_text("x")
        self.assertEqual(expected_pages(root, ["", "zh/"]), {"", "zh/", "demo/", "zh/demo/"})


if __name__ == "__main__":
    unittest.main()
