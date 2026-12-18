"""Trusted-owner synchronization primitive; not an authentication boundary.

No CLI is exposed. A verifier must authenticate the owner independently.
Tests inject synthetic verification; production consumers must enforce isolation.
"""
import datetime
from pathlib import Path
import re
from query import Denied, query


class Source:
    def __init__(self, cache, remote, branch, repository_id, full_name, verifier):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch) or '..' in branch:
            raise Denied('invalid branch')
        self.cache = Path(cache)
        self.remote, self.branch = remote, branch
        self.repository_id, self.full_name = repository_id, full_name
        self.verifier = verifier

    def _verify(self):
        try:
            value = self.verifier()
            if (value['id'] != self.repository_id or value['full_name'] != self.full_name
                    or value['private'] is not True or value['authorized'] is not True):
                raise Denied('source verification denied')
        except Exception:
            raise Denied('source verification unavailable') from None

    def read(self, paths, allowlist, *, commit, refresh=False, public=False, budget=8192):
        if public or refresh:
            raise Denied("public purpose or refresh unavailable")
        self._verify()
        result = query(self.cache, commit, paths, allowlist, budget=budget)
        self._verify()
        result.update(freshness="unknown", verified_at=datetime.datetime.now(
            datetime.timezone.utc).isoformat())
        return result
