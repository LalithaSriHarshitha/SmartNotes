"""Start the Smart Notes Assistant server (web UI + /classify API).

    python run.py                  -> http://localhost:8000   (1 process)
    python run.py --port 8080
    python run.py --workers 4      -> http://127.0.0.1:8000   (4 processes)

Why not just `uvicorn app:app`? On Windows, "localhost" is tried as IPv6 (::1)
first. Plain uvicorn listens on IPv4 only, so every request to
http://localhost:... waited ~2 s for the IPv6 attempt to fail before falling
back to IPv4 (measured: 2.05 s vs 0.03 s for 127.0.0.1). The single-process
mode opens one dual-stack socket that accepts both, so localhost is fast.

--workers N (Version 2): runs N server processes that share the port, so N
requests can be handled at the same time. This is safe because notes are in
SQLite, which handles several writers; the Version 1 JSON file was not. Each
process loads its own copy of the model (~0.2 MB). In this mode use
http://127.0.0.1:PORT (uvicorn's multi-process mode binds IPv4 only).
"""
import argparse
import socket

import uvicorn


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()

    if a.workers > 1:
        print(f"Smart Notes Assistant ({a.workers} workers): open http://127.0.0.1:{a.port}")
        uvicorn.run("app:app", host="127.0.0.1", port=a.port, workers=a.workers, log_level="info")
        return

    if socket.has_dualstack_ipv6():
        sock = socket.create_server(("::", a.port), family=socket.AF_INET6, dualstack_ipv6=True)
    else:
        sock = socket.create_server(("0.0.0.0", a.port))
    print(f"Smart Notes Assistant: open http://localhost:{a.port}  (API: POST http://localhost:{a.port}/classify)")
    uvicorn.Server(uvicorn.Config("app:app", log_level="info")).run(sockets=[sock])


if __name__ == "__main__":
    main()
