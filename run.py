"""Start the Smart Notes Assistant server (web UI + /classify API).

    python run.py              -> http://localhost:8000
    python run.py --port 8080

Why not just `uvicorn app:app`? On Windows, "localhost" is tried as IPv6 (::1)
first. Plain uvicorn listens on IPv4 only, so every request to
http://localhost:... waited ~2 s for the IPv6 attempt to fail before falling
back to IPv4 (measured: 2.05 s vs 0.03 s for 127.0.0.1). This script opens one
dual-stack socket that accepts both IPv4 and IPv6, so localhost is fast too.
"""
import argparse
import socket

import uvicorn


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    port = p.parse_args().port

    if socket.has_dualstack_ipv6():
        sock = socket.create_server(("::", port), family=socket.AF_INET6, dualstack_ipv6=True)
    else:
        sock = socket.create_server(("0.0.0.0", port))
    print(f"Smart Notes Assistant: open http://localhost:{port}  (API: POST http://localhost:{port}/classify)")
    config = uvicorn.Config("app:app", log_level="info")
    uvicorn.Server(config).run(sockets=[sock])


if __name__ == "__main__":
    main()
