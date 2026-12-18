"""Trusted-owner synchronization primitive; not an authentication boundary.

No CLI is exposed. A verifier must authenticate the owner independently.
Tests inject synthetic verification; production consumers must enforce isolation.
"""
import datetime
import fcntl
import os
import subprocess
from pathlib import Path
import re
from query import Denied, query


class Source:
    def __init__(self, cache, remote, branch, repository_id, full_name, verifier,
                 *, approved_commit=None, body_enabled=False):
        if type(repository_id) is not int or repository_id <= 0:
            raise Denied('invalid repository ID')
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch) or '..' in branch:
            raise Denied('invalid branch')
        self.cache = Path(cache)
        self.remote, self.branch = remote, branch
        self.repository_id, self.full_name = repository_id, full_name
        self.verifier = verifier
        self.approved_commit = approved_commit
        self.body_enabled = body_enabled

    def _binding(self, commit):
        canonical = 'https://github.com/' + self.full_name + '.git'
        if (not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', self.full_name)
                or self.remote != canonical
                or self._git('remote', 'get-url', 'origin') != canonical
                or commit != self.approved_commit):
            raise Denied('source binding mismatch')
        target = 'refs/knowledge-query/' + str(self.repository_id) + '/snapshot'
        if self._git('rev-parse', target + '^{commit}') != commit:
            raise Denied('unapproved snapshot')
        # Any URL rewrite makes the effective transport identity ambiguous.
        result = subprocess.run(['git', '-C', str(self.cache), 'config', '--get-regexp',
                                 r'^url\..*\.(insteadof|pushinsteadof)$'],
                                capture_output=True, timeout=10,
                                env={'PATH': os.defpath, 'GIT_CONFIG_NOSYSTEM': '1',
                                     'GIT_CONFIG_GLOBAL': os.devnull})
        if result.returncode != 1:
            raise Denied('URL rewrites denied')

    def _git(self, *args):
        env = {'PATH': os.defpath, 'GIT_CONFIG_NOSYSTEM': '1',
               'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_TERMINAL_PROMPT': '0',
               'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_NO_LAZY_FETCH': '1'}
        result = subprocess.run(['git', '-C', str(self.cache),
                                 '-c', 'core.hooksPath=/dev/null', *args],
                                env=env, capture_output=True, timeout=30)
        if result.returncode:
            raise Denied('Git operation failed')
        return result.stdout.decode().strip()

    def refresh_owner(self, *, enabled=False, expected_commit):
        """Opt-in cooperative owner operation; only synthetic repositories tested.

        The dedicated ref must be absent or equal expected_commit. Caller must
        reserve this namespace and serialize external maintenance separately.
        """
        if not enabled:
            raise Denied('refresh disabled')
        if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', expected_commit):
            raise Denied('full starting commit required')
        self._verify()
        self._binding(expected_commit)
        self._git('check-ref-format', 'refs/heads/' + self.branch)
        if self._git('remote', 'get-url', 'origin') != self.remote:
            raise Denied('origin mismatch')
        common = Path(self._git('rev-parse', '--path-format=absolute', '--git-common-dir'))
        target = 'refs/knowledge-query/' + str(self.repository_id) + '/snapshot'
        with (common / 'knowledge-query.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self._verify()
            self._binding(expected_commit)
            refs = self._git('for-each-ref', '--format=%(objectname)', target).splitlines()
            if refs and refs != [expected_commit]:
                raise Denied('snapshot changed')
            self._git('cat-file', '-e', expected_commit + '^{commit}')
            candidate = target + '-candidate'
            self._git('fetch', '--atomic', '--no-tags', '--no-prune',
                      '--no-recurse-submodules', '--no-write-fetch-head',
                      '--no-auto-maintenance', '--no-write-commit-graph', '--refmap=',
                      '--', self.remote, '+refs/heads/' + self.branch + ':' + candidate)
            commit = self._git('rev-parse', candidate + '^{commit}')
            self._verify()
            self._git('update-ref', target, commit,
                      expected_commit if refs else '0' * len(expected_commit))
            self.approved_commit = commit
            return {'commit': commit, 'freshness': 'fresh',
                    'verified_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}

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
        self._binding(commit)
        if not self.body_enabled:
            raise Denied('body delivery disabled')
        result = query(self.cache, commit, paths, allowlist, budget=budget)
        self._verify()
        self._binding(commit)
        result.update(freshness="unknown", verified_at=datetime.datetime.now(
            datetime.timezone.utc).isoformat())
        return result
