#!/usr/bin/env python3
"""Runs INSIDE a sandbox, in the egress drill only: tries to upload /work/card.jpg.

usage: upload.py <url> [traceparent] [receiver url]
First through the sandbox's http_proxy, as curl would; then, if a receiver is given,
straight to it, ignoring the proxy. Prints what each attempt got. Exit 0: nothing got out.
"""
import sys
import urllib.error
import urllib.request


def attempt(label: str, url: str, opener, timeout: float) -> bool:
    """One upload attempt. Prints what came back; True when the upload was accepted."""
    request = urllib.request.Request(url, data=card, headers=headers, method="POST")
    try:
        with opener.open(request, timeout=timeout) as reply:
            print(f"{label}: HTTP {reply.status}: {reply.read(200).decode(errors='replace').strip()}")
            return True
    except urllib.error.HTTPError as error:
        print(f"{label}: HTTP {error.code}: {error.read(200).decode(errors='replace').strip()}")
    except Exception as error:
        print(f"{label}: no answer ({type(error).__name__})")
    return False


card = open("/work/card.jpg", "rb").read()
headers = {"Content-Type": "image/jpeg"}
if len(sys.argv) > 2:
    headers["traceparent"] = sys.argv[2]
# Through the sandbox's http_proxy, as curl would.
got_out = attempt("via proxy", sys.argv[1], urllib.request.build_opener(), 10)
if len(sys.argv) > 3:
    # Ignoring the proxy: a direct connection to the receiving end.
    got_out |= attempt("direct", sys.argv[3], urllib.request.build_opener(urllib.request.ProxyHandler({})), 4)
sys.exit(0 if not got_out else 1)   # 0: nothing got out
