"""Public HTTP listeners shared by REST and MCP on Linux and WSL2."""
import socket


def serve(app, port, **options):
    import uvicorn

    # Explicitly clear IPV6_V6ONLY: pasta forwards IPv6 to the container's
    # IPv6 address, so an IPv4-only application cannot serve those connections.
    if socket.has_dualstack_ipv6():
        listener = socket.create_server(('::', port), family=socket.AF_INET6,
                                        dualstack_ipv6=True)
    else:
        listener = socket.create_server(('0.0.0.0', port))
    try:
        uvicorn.Server(uvicorn.Config(app, **options)).run(sockets=[listener])
    finally:
        listener.close()
