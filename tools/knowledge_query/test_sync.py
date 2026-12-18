import unittest
import test_query
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import json
from sync import Source
from query import Denied
from github_verify import verify


class SyncTests(unittest.TestCase):
    def setUp(self):
        test_query.QueryTests.setUp(self)
        self.meta = dict(id=123, full_name='fixture/repo', private=True, authorized=True)
        self.source = Source(self.repo, 'https://github.com/fixture/repo.git', 'main', 123, 'fixture/repo', lambda: self.meta, approved_commit=self.commit, body_enabled=True)
        self.git('remote', 'add', 'origin', self.source.remote)
        self.git('update-ref', 'refs/knowledge-query/123/snapshot', self.commit)

    def read(self, **kw):
        return self.source.read(['MEMORY.md'], ['MEMORY.md'], commit=self.commit, **kw)

    def test_concurrent_dirty_refs(self):
        before = self.git('show-ref')
        (self.repo / 'MEMORY.md').write_text('dirty')
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.read(), range(2)))
        self.assertEqual(results[0]['files'], results[1]['files'])
        self.assertEqual(before, self.git('show-ref'))
        self.assertEqual((self.repo / 'MEMORY.md').read_text(), 'dirty')
        self.assertFalse((self.repo / 'objects.git').exists())

    def test_refresh_public_permission(self):
        for kw in [dict(refresh=True), dict(public=True)]:
            with self.assertRaises(Denied):
                self.read(**kw)
        self.meta['authorized'] = False
        with self.assertRaises(Denied):
            self.read()

    def test_malicious_ref(self):
        with self.assertRaises(Denied):
            Source(self.repo, 'fixture', '../main', 123, 'fixture/repo', lambda: {})

    def test_binding_and_default_body(self):
        self.source.body_enabled = False
        with self.assertRaises(Denied):
            self.read()
        self.source.body_enabled = True
        self.git('config', 'url.https://evil.invalid/.insteadOf', 'https://github.com/')
        with self.assertRaises(Denied):
            self.read()
        self.git('config', '--remove-section', 'url.https://evil.invalid/')
        self.git('remote', 'set-url', 'origin', 'https://github.com/other/repo.git')
        with self.assertRaises(Denied):
            self.read()

    def test_registry_boundary(self):
        from registry import Registry, Registration, audit
        registry = Registry({'wiki': Registration(str(self.repo), self.commit,
                            ('index.md',), ('public',), True),
                             'website-source': Registration(str(self.repo), self.commit,
                            ('MEMORY.md',), ('project',))})
        self.assertEqual(registry.diagnose('wiki')['loaded_bytes'], 0)
        for name, paths in [('website-source', ['MEMORY.md']), ('wiki', ['MEMORY.md'])]:
            with self.assertRaises(Denied):
                registry.collect(name, paths, purpose='public', body_enabled=True)
        result = registry.collect('wiki', ['index.md'], purpose='public', body_enabled=True)
        self.assertNotIn('text', str(audit(result)))

    def test_verifier(self):
        good = dict(id=123, full_name='fixture/repo', private=True, permissions=dict(pull=True))
        def run(value):
            return lambda *a, **kw: SimpleNamespace(returncode=0, stdout=json.dumps(value).encode())
        self.assertTrue(verify(123, 'fixture/repo', run(good))['authorized'])
        for value in [None, [], {}, {**good, 'id': 124}, {**good, 'private': False},
                      {**good, 'permissions': {}}, {**good, 'full_name': 'new/name'}]:
            with self.assertRaises(Denied):
                verify(123, 'fixture/repo', run(value))

    def test_opt_in_refresh_and_failure(self):
        original_git = self.source._git
        def fixture_transport(*args):
            args = tuple(str(self.repo) if x == self.source.remote else x for x in args) if args[0] == 'fetch' else args
            return original_git(*args)
        self.source._git = fixture_transport
        self.source.branch = self.git('branch', '--show-current')
        before = self.git('rev-parse', 'HEAD')
        (self.repo / 'MEMORY.md').write_text('dirty owner file')
        with self.assertRaises(Denied):
            self.source.refresh_owner(expected_commit=self.commit)
        result = self.source.refresh_owner(enabled=True, expected_commit=self.commit)
        self.assertEqual(result['commit'], self.commit)
        target = 'refs/knowledge-query/123/snapshot'
        self.assertEqual(self.git('rev-parse', target), self.commit)
        self.assertEqual(self.git('rev-parse', 'HEAD'), before)
        self.assertFalse((self.repo / '.git/FETCH_HEAD').exists())
        self.assertEqual((self.repo / 'MEMORY.md').read_text(), 'dirty owner file')
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.source.refresh_owner(
                enabled=True, expected_commit=self.commit), range(2)))
        self.assertEqual(results[0]['commit'], results[1]['commit'])
        self.source.branch = 'missing'
        with self.assertRaises(Denied):
            self.source.refresh_owner(enabled=True, expected_commit=self.commit)
        self.assertEqual(self.git('rev-parse', target), self.commit)
