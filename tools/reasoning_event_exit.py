"""Conservative exact-paragraph loop detector; no answers or task labels."""
import sys
sys.dont_write_bytecode = True
import re

VERSION = 1
MIN_REASONING_CHARACTERS = 1024
WINDOW_CHARACTERS = 4096
MIN_PARAGRAPH_CHARACTERS = 128
REPETITIONS = 3


def detect_loop(reasoning, visible_answer=''):
    """Only complete paragraphs count. CRLF is the sole normalization.

    Offsets refer to normalized received Unicode characters, never tokens or
    server-side generation positions. A partial paragraph at the left window
    boundary does not count. A model may still legitimately repeat itself.
    """
    if visible_answer:
        return None
    text = reasoning.replace('\r\n', '\n')
    if len(text) < MIN_REASONING_CHARACTERS:
        return None
    window_start = max(0, len(text) - WINDOW_CHARACTERS)
    occurrences = {}
    start = 0
    for delimiter in re.finditer('\n\n', text):
        end = delimiter.start()
        paragraph = text[start:end]
        if (start >= window_start and len(paragraph) >= MIN_PARAGRAPH_CHARACTERS
                and paragraph.strip()):
            matches = occurrences.setdefault(paragraph, [])
            matches.append([start, end])
            if len(matches) == REPETITIONS:
                return {'version': VERSION, 'received_normalized_characters': len(text),
                        'window_start': window_start, 'paragraph': paragraph,
                        'occurrences': matches}
        start = delimiter.end()
    return None
