#!/usr/bin/env -S python3 -B
"""Extract a bounded subset of public Python examples without executing a prompt.

Only literal arguments/results and a direct call to the declared function are
supported. Passing these examples never establishes general correctness.
"""
import sys
sys.dont_write_bytecode = True
import ast
import doctest
import hashlib
import re

VERSION = 1
MAX_PROMPT_CHARACTERS = 65536
MAX_DOCSTRING_CHARACTERS = 32768
MAX_EXAMPLES = 8
MAX_LITERAL_CHARACTERS = 4096
MAX_LITERAL_NODES = 512
MAX_LITERAL_DEPTH = 8


def bounded_literal(node):
    if sum(1 for _ in ast.walk(node)) > MAX_LITERAL_NODES:
        raise ValueError('Literal node limit')
    value = ast.literal_eval(node)

    def check(item, depth=0):
        if depth > MAX_LITERAL_DEPTH:
            raise ValueError('Literal nesting limit')
        if item is None or type(item) is bool:
            return
        if type(item) is int and abs(item) <= 10**18:
            return
        if type(item) is str and len(item) <= MAX_LITERAL_CHARACTERS:
            return
        if type(item) in (list, tuple, dict) and len(item) <= 64:
            children = list(item.items()) if type(item) is dict else item
            for child in children:
                check(child, depth + 1)
            return
        raise ValueError('Unsupported literal type or size')

    check(value)
    return value


def extract_examples(prompt):
    result = {'version': VERSION, 'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
              'status': 'unsupported', 'function': None, 'examples': [],
              'unsupported_examples': 0, 'limitations': 'Only the extracted public examples are checked.'}
    if len(prompt) > MAX_PROMPT_CHARACTERS:
        result['reason'] = 'Prompt length limit'
        return result
    start = re.search(r'^def\s+[A-Za-z_]\w*\s*\(', prompt, re.MULTILINE)
    if start is None:
        result['reason'] = 'No unambiguous function declaration'
        return result
    try:
        module = ast.parse(prompt[start.start():])
        if len(module.body) != 1 or not isinstance(module.body[0], ast.FunctionDef):
            raise ValueError('Expected one declared function')
        function = module.body[0]
        if function.name.startswith('__'):
            raise ValueError('Special function names are unsupported')
        docstring = ast.get_docstring(function, clean=False)
        if not docstring or len(docstring) > MAX_DOCSTRING_CHARACTERS:
            raise ValueError('Missing or oversized public docstring')
        examples = doctest.DocTestParser().get_examples(docstring)
        if len(examples) > MAX_EXAMPLES:
            raise ValueError('Example count limit')
    except (ValueError, SyntaxError, RecursionError) as error:
        result['reason'] = str(error)
        return result
    result['function'] = function.name
    result['function_prompt_line'] = prompt[:start.start()].count('\n') + 1
    for example in examples:
        try:
            if example.exc_msg or example.options or not example.want.strip():
                raise ValueError('Exception, option or missing expected result')
            if max(len(example.source), len(example.want)) > MAX_LITERAL_CHARACTERS:
                raise ValueError('Example length limit')
            expression = ast.parse(example.source, mode='eval').body
            if not isinstance(expression, ast.Call) or not isinstance(expression.func, ast.Name) or expression.func.id != function.name:
                raise ValueError('Expected a direct call to the requested function')
            if len(expression.args) + len(expression.keywords) > 16:
                raise ValueError('Argument count limit')
            for argument in expression.args:
                bounded_literal(argument)
            for keyword in expression.keywords:
                if keyword.arg is None:
                    raise ValueError('Keyword expansion is unsupported')
                bounded_literal(keyword.value)
            expected = bounded_literal(ast.parse(example.want.strip(), mode='eval').body)
            result['examples'].append({'docstring_line_zero_based': example.lineno,
                'source': example.source, 'expected_source': example.want,
                'assertion': 'assert ' + ast.unparse(expression) + ' == ' + repr(expected)})
        except (ValueError, SyntaxError, TypeError, RecursionError, MemoryError):
            result['unsupported_examples'] += 1
    if result['examples']:
        result['status'] = 'supported_subset' if result['unsupported_examples'] else 'supported'
    else:
        result['reason'] = 'No supported direct-call literal examples'
    return result
