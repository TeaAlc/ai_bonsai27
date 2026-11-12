#!/usr/bin/env -S python3 -B
"""Generate independent, family-separated routing feasibility cases."""
import sys
sys.dont_write_bytecode = True
import argparse
import itertools
import json
from fractions import Fraction
from pathlib import Path


def generate():
    rows = []
    def number(group, template, variant, prompt, answer):
        rows.append(dict(id=f'{template}-{variant}', family='number',
            partition=group, template_family=template,
            prompt=prompt + ' Put only the exact answer on the last line.', answer=str(answer)))
    def code(group, template, variant, name, contract, tests, reference):
        rows.append(dict(id=f'{template}-{variant}', family='code',
            partition=group, template_family=template,
            prompt=f'Write Python function {name}{contract} Return the complete implementation in one Python code block.',
            tests=tests, reference=reference))
    for v in range(4):
        a, e, m = 17 + 2*v, 61 + 12*v, [101, 103, 107, 109][v]
        # Deliberately independent implementations of the modular reference.
        result = 1
        for _ in range(e):
            result = result * a % m
        assert result == pow(a, e, m)
        number('train', 'modular', v,
            f'Find the least nonnegative residue of {a}^{e} modulo {m}.', result)
        values = [1, 3+v, 6+v, 10+v, 14+v, 19+v, 25+v]
        limit = 35 + 3*v
        count = sum(sum(s) <= limit for s in itertools.combinations(values, 4))
        brute = sum(len(s) == 4 and sum(s) <= limit for n in range(8)
                    for s in itertools.combinations(values, n))
        assert count == brute
        number('train', 'subsets', v,
            f'How many four-element subsets of {values} have sum at most {limit}?', count)
        target, coins = 27+4*v, [2, 5, 9]
        count = sum(2*a+5*b+9*c == target for a in range(target//2+1)
                    for b in range(target//5+1) for c in range(target//9+1))
        dp = [1]+[0]*target
        for coin in coins:
            for i in range(coin, target+1):
                dp[i] += dp[i-coin]
        assert count == dp[target]
        number('train', 'coins', v,
            f'How many unordered multisets of coins of values 2, 5 and 9 sum to {target}? Unlimited copies are available; the empty multiset counts only for target zero.', count)
        frac = Fraction(7+v, 18+v) + Fraction(11+v, 27+v) - Fraction(2, 9+v)
        number('train', 'fractions', v,
            f'Compute ({7+v}/{18+v}) + ({11+v}/{27+v}) - (2/{9+v}). Use a reduced p/q fraction, or an integer if the denominator is one.', frac)
        name = f'run_lengths_{v}'
        source = f'''def {name}(values):
    result = []
    for value in values:
        if result and result[-1][0] == value:
            result[-1] = (value, result[-1][1]+1)
        else:
            result.append((value, 1))
    return result
'''
        tests = f"assert {name}([])==[]\nassert {name}([1,1,2,1])==[(1,2),(2,1),(1,1)]\nv=['𠮷','𠮷','x']; assert {name}(v)==[('𠮷',2),('x',1)] and v==['𠮷','𠮷','x']\nassert {name}([None,None,False,False])==[(None,2),(False,2)]"
        code('train', 'code-runs', v, name, '(values) returning (value, count) tuples for each maximal adjacent run of equal values, preserving run order. Empty input returns []. Do not modify values.', tests, source)
        name = f'rotate_copy_{v}'
        source = f'''def {name}(values, k):
    if not values:
        return []
    k %= len(values)
    return values[k:] + values[:k]
'''
        tests = f"assert {name}([],7)==[]\nassert {name}([1,2,3,4],-1)==[4,1,2,3]\nassert {name}([1,2,3],7)==[2,3,1]\nv=[1,2]; r={name}(v,0); r.append(3); assert v==[1,2]"
        code('train', 'code-rotation', v, name, '(values, k) returning a new list rotated left by k positions; negative k rotates right. Handle empty lists and large k. Do not modify values.', tests, source)
        width, height, blocked = 5+v, 6+v, (2, 3)
        paths = {(0, 0): 1}
        for x in range(width+1):
            for y in range(height+1):
                if (x, y) == (0, 0):
                    continue
                paths[x, y] = 0 if (x, y) == blocked else paths.get((x-1,y),0)+paths.get((x,y-1),0)
        number('calibration', 'lattice', v,
            f'Count lattice paths from (0,0) to ({width},{height}) using only unit steps right or up, never visiting (2,3).', paths[width, height])
        exprs = ['not ((True and False) or (False and not True))',
                 '(True or False) and not (True and (False or True))',
                 'not (False or (True and not False)) or (True and True)',
                 '(not True or False) == (True and not (False or True))']
        answers = [True, False, True, True]
        number('calibration', 'logic', v, f'Evaluate the Python Boolean expression: {exprs[v]}. Use True or False.', answers[v])
        name = f'chunk_copy_{v}'
        source = f'''def {name}(values, k):
    if k <= 0:
        raise ValueError('k must be positive')
    return [values[i:i+k] for i in range(0,len(values),k)]
'''
        tests = f"assert {name}([1,2,3,4,5],2)==[[1,2],[3,4],[5]]\nassert {name}([],3)==[]\nv=[1,2]; r={name}(v,8); r[0].append(3); assert v==[1,2]\nfor k in (0,-1):\n    try: {name}([1],k)\n    except ValueError: pass\n    else: raise AssertionError('missing ValueError')"
        code('calibration', 'code-chunks', v, name, '(values, k) returning successive list chunks of length k, including a shorter final chunk. Raise ValueError for k<=0 even for an empty input. Return independent list slices and do not modify values.', tests, source)
        start, n = 2+v, 8+v
        terms = [start]
        for k in range(n):
            terms.append(2*terms[-1]+k+1)
        # Closed-form cross-check for a[k+1] = 2*a[k]+k+1.
        expected = (start+2)*2**n-n-2
        assert terms[-1] == expected
        number('test', 'recurrence', v,
            f'Let a_0={start} and a_(k+1)=2*a_k+k+1 for k>=0. Find a_{n}.', expected)
        digits, n = [0, 1, 3, 7, 8], 4+v%2
        divisor = [3, 7, 9, 11][v]
        valid = [p for p in itertools.permutations(digits, n)
                 if p[0] and int(''.join(map(str,p))) % divisor == 0]
        number('test', 'digit-arrangements', v,
            f'Using distinct digits chosen from {digits}, how many {n}-digit positive integers are divisible by {divisor}? A leading zero is forbidden.', len(valid))
        name = f'merge_spans_{v}'
        source = f'''def {name}(intervals):
    result = []
    for a,b in sorted((min(a,b),max(a,b)) for a,b in intervals):
        if result and a <= result[-1][1]:
            result[-1] = (result[-1][0],max(result[-1][1],b))
        else:
            result.append((a,b))
    return result
'''
        tests = f"assert {name}([])==[]\nassert {name}([(5,2),(1,3),(8,9),(9,10)])==[(1,5),(8,10)]\nassert {name}([(2,2),(2,2),(-1,-3)])==[(-3,-1),(2,2)]\nv=[(3,1),(9,7)]; assert {name}(v)==[(1,3),(7,9)] and v==[(3,1),(9,7)]"
        code('test', 'code-intervals', v, name, '(intervals) returning sorted merged closed intervals as (start,end) tuples. Normalize reversed endpoints. Merge overlapping or touching intervals. Handle empty input without modifying the original list.', tests, source)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    rows = generate()
    # One partition per invocation; no family crosses partition boundaries.
    for group in ('train', 'calibration', 'test'):
        with (args.output / f'{group}.json').open('x') as stream:
            json.dump(dict(provenance='Independent deterministic authored templates; no benchmark data.',
                cases=[r for r in rows if r['partition'] == group]), stream, indent=2, ensure_ascii=False)
            stream.write('\n')
    print(json.dumps(dict(cases=len(rows), families=12, partitions={g:sum(r['partition']==g for r in rows) for g in ('train','calibration','test')})))


if __name__ == '__main__':
    main()
