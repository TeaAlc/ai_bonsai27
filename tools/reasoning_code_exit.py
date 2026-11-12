"""Public syntax candidate detector, never a semantic correctness verifier."""
import sys
sys.dont_write_bytecode = True
import ast
import hashlib
import re

VERSION = 2
MIN_REASONING_CHARACTERS = 256


def detect_code(reasoning, visible_answer='', required_names=()):
    """A complete non-stub Python function is a candidate, not a proven solution.

    Never execute generated text here. Only a completed, explicitly Python
    fenced block qualifies. Trigger offsets refer to received Unicode text.
    No benchmark labels, expected answers or hidden tests enter this function.
    """
    if visible_answer or len(reasoning) < MIN_REASONING_CHARACTERS:
        return None
    for block in re.finditer(r'```(?:python|py)[ \t]*\r?\n(.*?)```', reasoning, re.S):
        code = block[1]
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError, RecursionError):
            continue
        functions = [node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
        if not set(required_names).issubset({node.name for node in functions}):
            continue
        if not functions:
            continue
        statements = [node for function in functions for node in function.body
                      if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                              and isinstance(node.value.value, str))]
        if (not statements or any(isinstance(node, ast.Pass) or
                isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                    and node.value.value is Ellipsis for node in statements)):
            continue
        if any(isinstance(node, ast.Name) and node.id == 'NotImplementedError' for node in ast.walk(tree)):
            continue
        return {'version': VERSION, 'reason': 'complete_python_candidate_syntax_only',
                'received_reasoning_characters': len(reasoning),
                'block_start': block.start(), 'block_end': block.end(),
                'code_sha256': hashlib.sha256(code.encode()).hexdigest(),
                'function_names': [node.name for node in functions],
                'semantic_correctness': 'unknown'}
    return None


def code_contract(request):
    """Conservative public instruction/name recognizer, independent of task IDs."""
    messages = request.get('messages', [])
    if len(messages) != 1 or messages[0].get('role') != 'user':
        return None
    text = messages[0].get('content')
    if not isinstance(text, str):
        return None
    explicit = re.search(r'\b(?:complete|implement|write|define|return)\b[^.\n]{0,160}\bPython\b', text, re.I)
    if explicit is None:
        return None
    names = sorted(set(re.findall(r'^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(', text, re.M)))
    if len(names) > 1:
        return None
    return {'required_function_names': names, 'scope': 'public Python instruction only'}


def make_detector(request):
    contract = code_contract(request)
    if contract is None:
        return lambda reasoning, answer='': None
    return lambda reasoning, answer='': detect_code(reasoning, answer, contract['required_function_names'])
