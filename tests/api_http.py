"""Direct API transport with useful errors for multi-address LAN hosts."""
import sys
sys.dont_write_bytecode = True
import http.client
import os
import socket
import urllib.error
import urllib.request


def connect(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
    # Prefer IPv4 for hostnames even when localhost resolves
    # to ::1 first: an unrelated IPv6 listener/port forward can accept TCP and
    # then reset HTTP, too late for connection-level address fallback.
    # Keep IPv6 fallback for endpoints that are reachable only over IPv6.
    host, port = address
    failures = []
    endpoints = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    endpoints.sort(key=lambda endpoint: endpoint[0] != socket.AF_INET)
    for family, kind, protocol, _, endpoint in endpoints:
        connection = socket.socket(family, kind, protocol)
        try:
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                connection.settimeout(timeout)
            if source_address:
                connection.bind(source_address)
            connection.connect(endpoint)
            return connection
        except OSError as error:
            connection.close()
            resolved_host = f'[{endpoint[0]}]' if family == socket.AF_INET6 else endpoint[0]
            failures.append(f'{resolved_host}:{port}: {error}')
    raise OSError('Cannot connect to API host ' + host + ': ' +
                  ('; '.join(failures) or 'no usable addresses'))


class DirectConnection(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = connect


class DirectHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = connect


class HTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, request):
        return self.do_open(DirectConnection, request)


class HTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, request):
        return self.do_open(DirectHTTPSConnection, request,
                            context=self._context)


# These clients target a directly accessible API, including LAN hosts.
# Ignore inherited HTTP(S)_PROXY settings; keep normal TLS verification enabled.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                     HTTPHandler(), HTTPSHandler())


def urlopen(request, timeout):
    try:
        return _opener.open(request, timeout=timeout)
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError as error:
        raise urllib.error.URLError(
            f'{error.reason}. Check server listening address, published port, '
            'firewall and network route; remote access requires a server port '
            'bound to a LAN address rather than localhost.') from None


def api_root(url):
    return url.rstrip('/').removesuffix('/v1')


def select_llm(response):
    models = {model['id'] for model in response['data']
              if model['id'] != 'bonsai-image-4b'}
    selected = os.environ.get('BONSAI_LLM_MODEL')
    if selected:
        if selected not in models:
            raise ValueError(f'The API does not advertise requested model {selected!r}')
        return selected
    if len(models) != 1:
        raise ValueError(f'Expected one language model, found {sorted(models)}. Set BONSAI_LLM_MODEL.')
    return models.pop()


def decode_timing(timings, use_native_rate):
    tokens = timings.get('predicted_n')
    milliseconds = timings.get('predicted_ms')
    if not isinstance(tokens, (int, float)) or not isinstance(milliseconds, (int, float)):
        return 0, 0
    # Weight a backend's native decode rate by its measured duration. This
    # respects engines that count the first output token in prompt latency.
    rate = timings.get('predicted_per_second')
    if use_native_rate and isinstance(rate, (int, float)) and rate >= 0:
        tokens = rate * milliseconds / 1000
    return tokens, milliseconds


def prefill_metrics(timings):
    tokens = timings.get('prompt_n')
    milliseconds = timings.get('prompt_ms')
    if type(tokens) is not int or tokens < 0 or type(milliseconds) not in (int, float) or milliseconds < 0:
        return {'prefill_tokens': None, 'prefill_ms': None, 'prefill_tokens_per_second': None}
    return {'prefill_tokens': tokens, 'prefill_ms': milliseconds,
            'prefill_tokens_per_second': round(1000 * tokens / milliseconds, 2) if milliseconds > 0 else None}


def total_prefill_metrics(timings):
    samples = [prefill_metrics(timing) for timing in timings]
    known = samples and all(sample['prefill_tokens'] is not None for sample in samples)
    if not known:
        return prefill_metrics({})
    return prefill_metrics({'prompt_n': sum(sample['prefill_tokens'] for sample in samples),
                            'prompt_ms': sum(sample['prefill_ms'] for sample in samples)})
