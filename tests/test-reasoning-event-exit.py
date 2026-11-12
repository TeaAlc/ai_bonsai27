#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_event_exit import detect_loop


class EventExitTests(unittest.TestCase):
    def setUp(self):
        self.paragraph = 'A synthetic repeated derivation must preserve the same symbols and conditions. ' * 2
        self.prefix = 'An independent setup line. ' * 35 + '\n\n'

    def test_exact_three_complete_paragraphs_across_chunk_shapes(self):
        text = self.prefix + (self.paragraph + '\n\n') * 3
        for width in (1, 3, 17, 127, len(text)):
            received = ''
            trigger = None
            for i in range(0, len(text), width):
                received += text[i:i + width]
                trigger = detect_loop(received)
                if trigger:
                    break
            self.assertIsNotNone(trigger)
            self.assertEqual(trigger['paragraph'], self.paragraph)
            self.assertEqual(len(trigger['occurrences']), 3)
            self.assertTrue(all(received[a:b] == self.paragraph for a, b in trigger['occurrences']))

    def test_no_early_partial_short_or_visible_trigger(self):
        for text in (self.prefix + (self.paragraph + '\n\n') * 2,
                     self.prefix + (self.paragraph + '\n\n') * 2 + self.paragraph,
                     self.prefix + ('A legitimate short paragraph.\n\n') * 3,
                     (self.paragraph + '\n\n') * 3):
            self.assertIsNone(detect_loop(text))
        self.assertIsNone(detect_loop(self.prefix + (self.paragraph + '\n\n') * 3, 'Answer started'))

    def test_correction_is_not_exact_and_window_drops_old_paragraphs(self):
        corrected = self.paragraph.replace('same symbols', 'corrected symbols')
        self.assertIsNone(detect_loop(self.prefix + (self.paragraph + '\n\n') * 2 + corrected + '\n\n'))
        self.assertIsNone(detect_loop(self.prefix + self.paragraph + '\n\n' + 'x' * 4200 + '\n\n' + (self.paragraph + '\n\n') * 2))

    def test_only_crlf_is_normalized(self):
        text = self.prefix + (self.paragraph + '\n\n') * 3
        self.assertEqual(detect_loop(text), detect_loop(text.replace('\n', '\r\n')))
        changed_case = self.paragraph.upper()
        self.assertIsNone(detect_loop(self.prefix + (self.paragraph + '\n\n') * 2 + changed_case + '\n\n'))


if __name__ == '__main__':
    unittest.main()
