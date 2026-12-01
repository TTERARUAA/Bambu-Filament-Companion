import unittest

from ui_helpers import spool_swatch_color


class SpoolRenderingTests(unittest.TestCase):
    def test_valid_cloud_color_is_preserved(self):
        self.assertEqual(spool_swatch_color("#1A2B3C"), "#1A2B3C")

    def test_missing_color_uses_neutral_fallback(self):
        self.assertEqual(spool_swatch_color(None), "#777777")
        self.assertEqual(spool_swatch_color(""), "#777777")

    def test_malformed_color_uses_neutral_fallback(self):
        self.assertEqual(spool_swatch_color("red"), "#777777")
        self.assertEqual(spool_swatch_color("#12"), "#777777")

    def test_cloud_alpha_suffix_is_ignored(self):
        self.assertEqual(spool_swatch_color("#12345678"), "#123456")


if __name__ == "__main__":
    unittest.main()
