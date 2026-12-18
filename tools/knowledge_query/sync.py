"""Trusted-owner synchronization primitive; not an authentication boundary.

No CLI is exposed. A verifier must authenticate the owner independently.
Tests inject synthetic verification; production consumers must enforce isolation.
"""
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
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

    def _git(self, *args):
        env = {'PATH': os.defpath, 'GIT_CONFIG_NOSYSTEM': '1',
               'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_TERMINAL_PROMPT': '0',
               'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_NO_LAZY_FETCH': '1'}
        result = subprocess.run(['git', '-C', str(self.cache / 'objects.git'),
                                 *args], env=env, capture_output=True, timeout=20)
        if result.returncode:
            raise Denied('snapshot operation failed')
        return result.stdout.decode().strip()

    def read(self, paths, allowlist, *, refresh=False, public=False, budget=8192):
        if public:
            raise Denied('public purpose denies private source')
        self._verify()  # Never return cached content when authorization is unknown.
        self.cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.cache / 'lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            binding = [self.remote, self.branch, self.repository_id, self.full_name]
            state_path = self.cache / 'state.json'
            state = json.loads(state_path.read_text()) if state_path.exists() else {}
            if state and state['binding'] != binding:
                raise Denied('cache source mismatch')
            objects = self.cache / 'objects.git'
            if not objects.exists():
                objects.mkdir(mode=0o700)
                self._git('init', '--bare')
            freshness = 'stale'
            if refresh:
                try:
                    self._git('-c', 'core.hooksPath=/dev/null', 'fetch', '--no-tags',
                              '--no-write-fetch-head', '--', self.remote,
                              '+refs/heads/' + self.branch + ':refs/knowledge/candidate')
                    commit = self._git('rev-parse', 'refs/knowledge/candidate^{commit}')
                    self._verify()
                    state = {'binding': binding, 'commit': commit,
                             'verified_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
                    temporary = self.cache / 'state.tmp'
                    temporary.write_text(json.dumps(state))
                    temporary.replace(state_path)
                    freshness = 'fresh'
                except (Denied, subprocess.TimeoutExpired):
                    freshness = 'unknown'
            self._verify()
            if not state:
                raise Denied('no verified snapshot')
            result = query(objects, state['commit'], paths, allowlist, budget=budget)
            self._verify()  # Recheck before releasing any body to the trusted owner.
            result.update(freshness=freshness, verified_at=state['verified_at'])
            return result
