#!/usr/bin/env -S python3 -B
"""Bounded exact arithmetic tree interpreter; no generated code execution."""
import sys
sys.dont_write_bytecode = True
from fractions import Fraction
import json
import math

MAX_BITS = 4096
MAX_NODES = 64
MAX_DEPTH = 12
MAX_OUTPUT_BYTES = 2048


class CalculationError(ValueError):
    pass


def calculate(tree):
    """Evaluate integers or {op, args} trees with explicit resource bounds."""
    visited = 0

    def bounded(value):
        value = Fraction(value)
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
            raise CalculationError('Intermediate exceeds 4096-bit bound')
        return value

    def integer(value):
        if value.denominator != 1:
            raise CalculationError('Operation requires integer operands')
        return value.numerator

    def visit(node, depth):
        nonlocal visited
        visited += 1
        if visited > MAX_NODES or depth > MAX_DEPTH:
            raise CalculationError('Expression exceeds node/depth bound')
        if type(node) is int:
            return bounded(node)
        if not isinstance(node, dict) or set(node) != {'op', 'args'}:
            raise CalculationError('Expected integer or exact op/args object')
        operation, arguments = node['op'], node['args']
        if not isinstance(operation, str) or not isinstance(arguments, list):
            raise CalculationError('Invalid operation/arguments')
        arity = 1 if operation == 'neg' else 2
        if operation not in ('neg', 'add', 'sub', 'mul', 'div', 'mod', 'pow', 'gcd', 'choose') or len(arguments) != arity:
            raise CalculationError('Unknown operation or incorrect arity')
        values = [visit(child, depth + 1) for child in arguments]
        a = values[0]
        b = values[1] if arity == 2 else None
        if operation == 'neg':
            result = -a
        elif operation == 'add':
            result = a + b
        elif operation == 'sub':
            result = a - b
        elif operation == 'mul':
            result = a * b
        elif operation == 'div':
            if b == 0:
                raise CalculationError('Division by zero')
            result = a / b
        elif operation == 'mod':
            modulus = integer(b)
            if modulus <= 0:
                raise CalculationError('Modulus must be positive')
            result = integer(a) % modulus
        elif operation == 'pow':
            exponent = integer(b)
            if not 0 <= exponent <= 1024:
                raise CalculationError('Exponent outside 0..1024')
            if max(a.numerator.bit_length(), a.denominator.bit_length()) * exponent > MAX_BITS:
                raise CalculationError('Power exceeds conservative bit bound')
            result = a ** exponent
        elif operation == 'gcd':
            result = math.gcd(integer(a), integer(b))
        else:
            n, k = integer(a), integer(b)
            if not 0 <= k <= n <= 1000:
                raise CalculationError('Choose requires 0 <= k <= n <= 1000')
            result = math.comb(n, k)
        return bounded(result)

    value = visit(tree, 0)
    result = {'numerator': str(value.numerator), 'denominator': str(value.denominator),
              'exact': str(value), 'nodes': visited}
    if len(json.dumps(result).encode('utf-8')) > MAX_OUTPUT_BYTES:
        raise CalculationError('Result exceeds output byte bound')
    return result


def invoke(arguments):
    """Return a bounded tool result, retaining errors for the model to handle."""
    try:
        if not isinstance(arguments, dict) or set(arguments) != {'tree'}:
            raise CalculationError('Expected exactly the tree argument')
        return {'ok': True, **calculate(arguments['tree'])}
    except CalculationError as error:
        return {'ok': False, 'error': str(error)}


if __name__ == '__main__':
    print(json.dumps(invoke(json.load(sys.stdin))))
