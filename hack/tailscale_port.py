#!/usr/bin/env python3
"""What this machine's `tailscale serve` does with one HTTPS port. Read-only.

    hack/tailscale_port.py PORT TARGET     e.g. 8446 http://127.0.0.1:8088
    hack/tailscale_port.py --name          this machine's tailnet name, if it serves anything

Prints one line and exits with:
  0  free     nothing is served on PORT
  0  ours     PORT already proxies / to TARGET, and nothing else
  3  taken    PORT serves something else: `tailscale serve --https=PORT ...` would replace it
  4  unknown  no tailscale command here, or its status could not be read
For `taken` it also prints the next port that is free. It never changes what is served:
the one `tailscale serve` command is the owner's to run (docs/runbook.md).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys


def served(status: dict) -> dict[int, dict[str, str]]:
    """port -> {path: what it is proxied to}, from `tailscale serve status --json`."""
    ports: dict[int, dict[str, str]] = {int(port): {} for port in (status.get("TCP") or {})}
    for name, site in (status.get("Web") or {}).items():
        port = int(name.rsplit(":", 1)[1]) if ":" in name else 443
        handlers = (site or {}).get("Handlers") or {}
        ports.setdefault(port, {}).update({path: next(iter(h.values()), "?") if h else "?" for path, h in handlers.items()})
    return ports


def judge(ports: dict[int, dict[str, str]], port: int, target: str) -> tuple[str, str]:
    if port not in ports:
        return "free", f"nothing is served on {port}"
    if ports[port] == {"/": target.rstrip("/")}:
        return "ours", f"{port} already proxies to {target}"
    what = ", ".join(f"{path} -> {to}" for path, to in sorted(ports[port].items())) or "a TCP forward"
    free = next(p for p in range(port + 1, port + 200) if p not in ports)
    return "taken", f"{port} already serves something else ({what}); free: {free}"


def name(status: dict) -> str:
    """This machine's tailnet name, when the status names it."""
    for site in status.get("Web") or {}:
        return site.rsplit(":", 1)[0]
    return ""


def main() -> int:
    binary = shutil.which("tailscale")
    if not binary:
        print("unknown no tailscale command on this machine")
        return 4
    try:
        status = json.loads(subprocess.run([binary, "serve", "status", "--json"], capture_output=True, text=True,
                                           timeout=10, check=True).stdout or "{}")
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        print(f"unknown tailscale serve status could not be read ({type(exc).__name__})")
        return 4
    if sys.argv[1] == "--name":
        print(name(status))
        return 0
    port, target = int(sys.argv[1]), sys.argv[2]
    verdict, text = judge(served(status), port, target)
    print(verdict, text)
    return 3 if verdict == "taken" else 0


if __name__ == "__main__":
    sys.exit(main())
