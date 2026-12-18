"""Bounded public Git-object reader. Private retrieval is deliberately disabled."""
import argparse
import datetime
import json
import os
from pathlib import PurePosixPath
import re
import subprocess


class Denied(ValueError):
    pass


def query(repo, commit, paths, allowlist, *, domain="project", budget=8192):
    """Read explicit regular Markdown/YAML blobs from an immutable snapshot.

    repo and allowlist are trusted owner inputs, never inferred from source text.
    No network, fetch, checkout, cache, instructions or identity claims are used.
    """
    if domain not in ("public", "project"):
        raise Denied("private retrieval unavailable")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise Denied("full commit object ID required")
    if not isinstance(budget, int) or not 0 < budget <= 65536:
        raise Denied("invalid budget")
    if not paths or len(paths) > 16 or len(set(paths)) != len(paths):
        raise Denied("invalid path count")
    for path in paths:
        p = PurePosixPath(path)
        if (path not in allowlist or p.is_absolute() or str(p) != path
                or any(part in (".", "..", ".git") for part in p.parts)
                or p.suffix not in (".md", ".yaml", ".yml")
                or any(ord(c) < 32 for c in path) or "\\" in path):
            raise Denied("path denied")
    env = {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_REPLACE_OBJECTS": "1",
           "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}

    def git(*args):
        result = subprocess.run(["git", "--no-pager", "-C", str(repo), *args],
                                env=env, capture_output=True, timeout=10)
        if result.returncode:
            raise Denied("Git snapshot unavailable")
        return result.stdout

    if git("cat-file", "-t", commit).strip() != b"commit":
        raise Denied("commit required")
    selected = []
    total = 0
    for path in paths:
        # Resolve each tree component separately; never follow a symlink or gitlink.
        tree = commit
        parts = PurePosixPath(path).parts
        for i, part in enumerate(parts):
            entries = git("ls-tree", "-z", tree, "--", ":(literal)" + part).split(b"\0")
            entries = [e for e in entries if e]
            if len(entries) != 1:
                raise Denied("path unavailable")
            header, name = entries[0].split(b"\t", 1)
            mode, kind, oid = header.split()
            if name.decode() != part:
                raise Denied("path mismatch")
            if i < len(parts) - 1:
                if mode != b"040000" or kind != b"tree":
                    raise Denied("non-tree ancestor")
                tree = oid.decode()
            elif mode not in (b"100644", b"100755") or kind != b"blob":
                raise Denied("nonregular file")
        size = int(git("cat-file", "-s", oid.decode()))
        total += size
        if total > budget:
            raise Denied("budget exceeded")
        selected.append((path, oid.decode(), size))
    files = []
    for path, oid, size in selected:
        body = git("cat-file", "blob", oid)
        if len(body) != size:
            raise Denied("object size mismatch")
        files.append({"path": path, "commit": commit, "bytes": size,
                      "text": body.decode("utf-8")})
    return {"commit": commit, "observed_at": datetime.datetime.now(
        datetime.timezone.utc).isoformat(), "freshness": "local snapshot; remote unverified",
        "loaded_bytes": total, "files": files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("commit")
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--allow", action="append", required=True)
    parser.add_argument("--domain", choices=["public", "project", "private"], default="project")
    parser.add_argument("--budget", type=int, default=8192)
    args = parser.parse_args()
    try:
        print(json.dumps(query(args.repo, args.commit, args.paths, args.allow,
                               domain=args.domain, budget=args.budget)))
    except (Denied, UnicodeError, subprocess.TimeoutExpired):
        parser.exit(1, "query denied or snapshot unavailable\n")


if __name__ == "__main__":
    main()
