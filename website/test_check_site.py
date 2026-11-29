"""Unit tests of check_site.py: what the comparison with the live site allows for.

    python3 -m unittest discover -s website -p 'test_*.py'
"""
import unittest

from check_site import compare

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


if __name__ == "__main__":
    unittest.main()
