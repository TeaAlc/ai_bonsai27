#!/usr/bin/env -S python3 -B
"""Ensure the descriptive repetition logger distinguishes real repeats and short text."""
import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from trace_diagnostics import features


class TraceFeaturesTests(unittest.TestCase):
    def test_short_unicode_and_empty_text(self):
        self.assertEqual(features('')['repeated_window_fraction'], 0)
        self.assertEqual(features('𠮷 Zürich')['characters'], 8)
        self.assertEqual(features('Checkmate perhapsX')['verification_lexicon_matches'], 0)
        self.assertEqual(features('Checkmate perhapsX')['uncertainty_lexicon_matches'], 0)

    def test_repeated_paragraph_and_windows_are_observable(self):
        paragraph=' '.join(str(i) for i in range(20))
        unique=features(paragraph)
        repeated=features(paragraph+'\n\n'+paragraph)
        self.assertEqual(unique['repeated_16_unit_windows'], 0)
        self.assertEqual(repeated['repeated_paragraphs'], 1)
        self.assertGreater(repeated['repeated_16_unit_windows'], 0)


if __name__=='__main__':unittest.main()
