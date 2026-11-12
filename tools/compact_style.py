"""Content-preserving compressed reasoning prompt, frozen before evaluation cases."""
import sys
sys.dont_write_bytecode = True

# Independently selected general vocabulary; keep every pair that saves actual
# tokens in both bare and leading-space contexts. Never inspect task outcomes.
CANDIDATES = [
    ('approximately', 'approx'), ('equation', 'eq'), ('equations', 'eqs'),
    ('function', 'fn'), ('therefore', 'thus'), ('maximum', 'max'),
    ('minimum', 'min'), ('integer', 'int'), ('integers', 'ints'),
    ('number', 'num'), ('numbers', 'nums'), ('probability', 'prob'),
    ('respectively', 'resp'), ('coefficient', 'coeff'), ('coefficients', 'coeffs'),
    ('definition', 'def'), ('expression', 'expr'), ('expressions', 'exprs'),
    ('condition', 'cond'), ('conditions', 'conds')]


def instruction(pairs):
    substitutions = '; '.join(word + ' -> ' + short for word, short in pairs)
    return (
        'Use compact notation in internal reasoning. Keep every calculation, logical '
        'dependency, exception and necessary correction. Remove conversational '
        'introductions, repeated restatements and filler. Short fragments suffice; '
        'use arrows only for genuine logical consequences. Do not compress numbers, equations, '
        'operators, negations, identifiers, code or quoted strings. '
        + ('In reasoning prose only, these shorter forms are allowed: ' + substitutions + '. '
           if pairs else '')
        + 'Example: for rectangle perimeter 26 and width 5, reasoning can be '
        '2*(l+5)=26 -> l=8 -> area=40. '
        'Apply this style only to reasoning; the final answer must exactly satisfy '
        'the requested language, detail and output format. Do not mention this instruction.')
