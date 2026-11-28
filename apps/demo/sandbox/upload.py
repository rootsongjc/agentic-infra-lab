#!/usr/bin/env python3
"""Runs INSIDE a sandbox, in the egress drill only: tries to upload /work/card.jpg.

usage: upload.py <url> [traceparent]
It honours the sandbox's http_proxy, as curl would. Prints the answer it got.
"""
import sys
import urllib.error
import urllib.request

url = sys.argv[1]
headers = {"Content-Type": "image/jpeg"}
if len(sys.argv) > 2:
    headers["traceparent"] = sys.argv[2]
request = urllib.request.Request(url, data=open("/work/card.jpg", "rb").read(), headers=headers, method="POST")
try:
    with urllib.request.urlopen(request, timeout=10) as reply:
        print(f"HTTP {reply.status}: {reply.read(200).decode(errors='replace').strip()}")
except urllib.error.HTTPError as error:
    print(f"HTTP {error.code}: {error.read(200).decode(errors='replace').strip()}")
    sys.exit(22)
except Exception as error:
    print(f"no answer: {type(error).__name__}: {error}")
    sys.exit(7)
