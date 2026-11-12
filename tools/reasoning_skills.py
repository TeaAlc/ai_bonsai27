"""Frozen prompt-only procedural retrieval, without labels or generated queries."""
import sys
sys.dont_write_bytecode = True
import collections
import json
import math
import re
from pathlib import Path

LIBRARY = Path(__file__).resolve().parents[1] / 'data/research/strategic-20261112/independent-skill-library.json'
INSTRUCTION = ('Optional procedural reference. Apply it only when its assumptions match '
               'the task; ignore conflicting or irrelevant advice. Preserve the user\'s '
               'requested answer and format.\n')


def words(text):
    return re.findall(r'[a-z]+', text.lower())


def retrieve(prompt, library=None):
    """Return one audited lexical match; never inspect answers, tests or IDs."""
    cards = (library or json.loads(LIBRARY.read_text()))['cards']
    documents = [collections.Counter(words(card['triggers'])) for card in cards]
    average = sum(sum(doc.values()) for doc in documents) / len(documents)
    query = set(words(prompt))
    frequency = collections.Counter(word for doc in documents for word in doc)
    matches = []
    for card, doc in zip(cards, documents):
        overlap = sorted(query.intersection(doc))
        if len(overlap) < 2:
            continue
        length = sum(doc.values())
        score = sum(math.log(1 + (len(cards)-frequency[word]+0.5)/(frequency[word]+0.5))
                    * doc[word] * 2.2 / (doc[word] + 1.2*(0.25+0.75*length/average))
                    for word in overlap)
        matches.append(dict(card_id=card['id'], text=card['text'],
                            matched_words=overlap, score=score))
    return min(matches, key=lambda item: (-item['score'], item['card_id'])) if matches else None


def augment(request):
    """Use only a sole public user text. Otherwise preserve the request unchanged."""
    messages = request.get('messages')
    if (not isinstance(messages, list) or len(messages) != 1
            or messages[0].get('role') != 'user'
            or not isinstance(messages[0].get('content'), str)):
        return dict(applied=False, reason='Unsupported public message structure')
    match = retrieve(messages[0]['content'])
    if match is None:
        return dict(applied=False, reason='No two-trigger lexical match')
    request['messages'].insert(0, dict(role='system', content=INSTRUCTION+match['text']))
    return dict(applied=True, **match)
