#!/usr/bin/env python3
"""Validate host bindings and print concrete service URLs without DNS lookups."""
import sys
sys.dont_write_bytecode = True
import ipaddress
import json
import subprocess


def binding(value):
    if value == 'all':
        return ''
    address = ipaddress.ip_address(value)
    return f'[{address}]:' if address.version == 6 else f'{address}:'


def urls(value, api_port, images_enabled, mcp_port):
    addresses = []
    if value == 'all' or ipaddress.ip_address(value).is_unspecified:
        versions = (4, 6) if value == 'all' else (ipaddress.ip_address(value).version,)
        addresses = [ipaddress.ip_address(v) for v in ('127.0.0.1', '::1')
                     if ipaddress.ip_address(v).version in versions]
        try:
            result = subprocess.run(['ip', '-j', 'address', 'show'], check=True,
                                    capture_output=True, text=True)
            for interface in json.loads(result.stdout):
                for info in interface.get('addr_info', []):
                    address = ipaddress.ip_address(info['local'])
                    if address.version in versions and not address.is_loopback and not address.is_link_local:
                        addresses.append(address)
        except (OSError, ValueError, subprocess.CalledProcessError):
            pass
    else:
        addresses = [ipaddress.ip_address(value)]
    print('Published endpoints (available after service startup):')
    for label, port, path in [('OpenAI-compatible API', api_port, '/v1'),
                              ('MCP', mcp_port, '/mcp')]:
        if label == 'MCP' and images_enabled != '1':
            print('  MCP: disabled (image service disabled)')
            continue
        print(f'  {label} (port {port}):')
        for address in dict.fromkeys(addresses):
            literal = str(address).replace('%', '%25')
            host = f'[{literal}]' if address.version == 6 else literal
            print(f'    http://{host}:{port}{path}')
    if value == 'all':
        print('  Bind: all IPv4 (0.0.0.0) and IPv6 (::) interfaces.')
        print('  Remote clients use a reachable server address; routing and host firewall rules still apply.')


if __name__ == '__main__':
    try:
        if sys.argv[1] == 'binding':
            print(binding(sys.argv[2]))
        elif sys.argv[1] == 'urls':
            urls(*sys.argv[2:])
    except ValueError:
        print('BONSAI_BIND_ADDRESS must be all or an IPv4/IPv6 address.', file=sys.stderr)
        raise SystemExit(2)
