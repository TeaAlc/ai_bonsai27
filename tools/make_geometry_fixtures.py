#!/usr/bin/env -S python3 -B
"""Author a fixed independent teacher-trace geometry fixture; no benchmark inputs."""
import sys
sys.dont_write_bytecode = True
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fixtures():
    rows = []
    for split, n in [('fit', 7), ('test', 11)]:
        math = [
            (f'Compute {n} boxes times 13 items per box, minus 19 items sold.',
             str(n*13-19), f'The initial count is {n}*13={n*13}.',
             f'Subtract 19 to obtain {n*13-19}.',
             f'Multiplying by the number of boxes counts each item exactly once; there are {n} equal boxes and 13 items in each, hence {n*13} initially.',
             'Selling an item removes it from the inventory, rather than adding to it.',
             f'An initial temptation is to add the 19 sold items, giving {n*13+19}. That sign is wrong: sold items leave the stock.'),
            (f'Find the least nonnegative residue of {n}^5 modulo 17.',
             str(pow(n,5,17)), f'{n}^2 mod 17={pow(n,2,17)}; square again to get {pow(n,4,17)}.',
             f'Multiply by {n} and reduce modulo 17: {pow(n,5,17)}.',
             'A fifth power is the product of a fourth power and the original base. Modular reduction after each product preserves the residue.',
             'There is no need to construct the full large power before applying the modulus.',
             f'The representative must be in 0..16; any negative representative must have 17 added until it is nonnegative.'),
            (f'How many two-element subsets does a set of {n} distinct elements have?',
             str(n*(n-1)//2), f'There are {n}*{n-1} ordered choices of two distinct elements.',
             f'Each unordered pair occurs twice, giving {n*(n-1)//2}.',
             'One may choose the first element and then choose another distinct element. This lists both possible orders of each pair.',
             'A subset does not retain order, and the two choices have no repeated element.',
             f'The ordered total {n*(n-1)} would overcount: (a,b) and (b,a) denote the same subset. Divide by two.'),
            (f'A sequence has a0={n} and a(k+1)=3*a(k)+1. Compute a3.',
             str(27*n+13), f'Starting at {n}, a1={3*n+1} and a2={9*n+4}.', f'Then a3=3*{9*n+4}+1={27*n+13}.',
             'Apply the same recurrence once for every increment of the index. The initial value is at index zero, not one.',
             'The update multiplies the previous value by three and then adds one.',
             f'There are three updates from a0 to a3. Stopping at {9*n+4} would give a2 and is an off-by-one error.'),
            (f'How many shortest paths go {n} steps right and 2 steps up on a grid?',
             str((n+2)*(n+1)//2), f'A shortest path has {n+2} moves, exactly two of them up.',
             f'Choose the two up positions: C({n+2},2)={(n+2)*(n+1)//2}.',
             'Every shortest path must use the prescribed right and up moves; extra detours cannot belong to a shortest path.',
             'Once the upward move positions are fixed, every other move is right, so each choice identifies exactly one path.',
             'The two up moves are indistinguishable. Ordered choices would count each path twice; use combinations.'),
            (f'Compute 1/{n}+1/({n}+2) as a reduced fraction.',
             str(Fraction(1,n)+Fraction(1,n+2)), f'A common denominator is {n*(n+2)}, giving numerator {2*n+2}.',
             f'Reduce to {Fraction(1,n)+Fraction(1,n+2)}.',
             'Fractions can be added by placing them over a common denominator and adding the rescaled numerators.',
             'The denominator remains the common denominator during addition; only after summing do we cancel common factors.',
             f'Adding denominators directly would give 2/{2*n+2}, which is not the sum. Cross-multiplication gives {2*n+2}/{n*(n+2)}.'),
        ]
        for i, (prompt, answer, a, b, va, vb, correction) in enumerate(math):
            rows.append(dict(id=f'{split}-math-{i}', split=split, domain='math',
                prompt=prompt+' Give the exact result.', answer=answer,
                traces={'direct':[a,b], 'verbose':[va+' '+a,vb+' '+b],
                        'necessary':[correction+' '+a,b+' This resolves the stated pitfall.']}))
        codes = [
            ('rotate', 'Return a new list rotated right by k; accept negative k and an empty list.',
             'def NAME(xs, k):\n    if not xs: return []\n    k %= len(xs)\n    return xs[-k:] + xs[:-k] if k else list(xs)',
             "assert NAME([1,2,3],1)==[3,1,2]; assert NAME([],4)==[]; assert NAME([1,2,3],-1)==[2,3,1]",
             'Handle the empty list before taking a modulus; normalize k by the length.',
             'Join the final k values to the remaining prefix, returning a copy for k=0.',
             'Taking k modulo len(xs) first would divide by zero on empty input. The empty case must precede normalization.'),
            ('runs', 'Return a list of (value,count) pairs for consecutive equal runs in a list; an empty list returns [].',
             'def NAME(xs):\n    out=[]\n    for x in xs:\n        if out and out[-1][0]==x: out[-1]=(x,out[-1][1]+1)\n        else: out.append((x,1))\n    return out',
             "assert NAME([2,2,3,2])==[(2,2),(3,1),(2,1)]; assert NAME([])==[]",
             'Scan left to right, keeping the current run in the final output pair.',
             'Increment its count on equality; otherwise append a fresh pair. An empty scan returns [].',
             'A dictionary of total counts would merge nonconsecutive equal values, violating the run contract; preserve run order.'),
            ('group', 'Group input integers by parity into {0: even_values, 1: odd_values}, preserving order and both keys.',
             'def NAME(xs):\n    out={0:[],1:[]}\n    for x in xs: out[x%2].append(x)\n    return out',
             "assert NAME([-3,2,7,0])=={0:[2,0],1:[-3,7]}; assert NAME([])=={0:[],1:[]}",
             'Initialize both parity buckets, then scan the input in order.',
             'Append each value to bucket x%2 and return both buckets.',
             'Creating buckets only when first encountered would omit a required key on empty or single-parity input. Initialize both.'),
            ('unique', 'Return the first occurrence of each integer, preserving order, without changing the input.',
             'def NAME(xs):\n    seen=set(); out=[]\n    for x in xs:\n        if x not in seen:\n            seen.add(x); out.append(x)\n    return out',
             "assert NAME([3,1,3,2,1])==[3,1,2]; assert NAME([])==[]; a=[1,1]; NAME(a); assert a==[1,1]",
             'Keep a membership set and a separate output list.',
             'Append only unseen integers while scanning left to right; do not modify the input.',
             'Converting a set back to a list would not satisfy the first-occurrence ordering requirement. The separate output list is necessary.'),
            ('transpose', 'Transpose a rectangular list of lists. Return [] for zero rows or rows of length zero. Return new lists.',
             'def NAME(rows):\n    if not rows: return []\n    return [[row[j] for row in rows] for j in range(len(rows[0]))]',
             "assert NAME([[1,2],[3,4]])==[[1,3],[2,4]]; assert NAME([])==[]; assert NAME([[],[]])==[]",
             'For each column index, collect that entry from every row.',
             'Return [] if there are no rows; a zero-width rectangular input naturally yields no columns.',
             'Accessing rows[0] before the empty-row-list check would fail. Distinguish no rows from rows with zero width.'),
            ('prefix', 'Return cumulative sums of a list of integers, without adding an initial zero or modifying the input.',
             'def NAME(xs):\n    total=0; out=[]\n    for x in xs:\n        total+=x; out.append(total)\n    return out',
             "assert NAME([2,-4,7])==[2,-2,5]; assert NAME([])==[]; a=[1,2]; NAME(a); assert a==[1,2]",
             'Start with running total zero and an empty output list.',
             'Add each value before appending the total, producing one output per input value.',
             'Appending before adding would produce exclusive prefixes and an unwanted initial zero. The contract requires inclusive sums.'),
        ]
        for i, (name, spec, reference, tests, a,b,correction) in enumerate(codes):
            name=f'{name}_{n}'
            rows.append(dict(id=f'{split}-code-{i}',split=split,domain='code',
                prompt=f'Write Python function {name}. {spec}',
                reference=reference.replace('NAME',name),tests=tests.replace('NAME',name),
                traces={'direct':[a,b],
                        'verbose':['Consider how the requested transformation works on a list. '+a,
                                   'The result must obey the original public input and output contract. '+b],
                        'necessary':[correction+' '+a,b+' This avoids the stated boundary-case failure.']}))
    return rows


if __name__ == '__main__':
    target=ROOT/'data/research/strategic-20261112/independent-geometry-cases.json'
    if target.exists(): raise SystemExit('Refusing to overwrite frozen geometry data')
    target.write_text(json.dumps({'scope':'Teacher-authored representation feasibility only; no model-generated trajectories, weight training, active projection or efficacy claim.',
        'fixed_layer_zero_based':24,'pca_dimensions':10,'cases':fixtures()},indent=2)+'\n')
