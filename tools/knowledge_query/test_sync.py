from concurrent.futures import ThreadPoolExecutor
import json
import test_query
import unittest
from sync import Source
from query import Denied


class SyncTests(unittest.TestCase):
    def setUp(self):
        test_query.QueryTests.setUp(self)
        self.metadata = dict(id=123, full_name='synthetic/memory', private=True, authorized=True)
        self.cache = self.repo / 'cache'
        self.source = Source(self.cache, str(self.repo), self.git('branch', '--show-current'),
                             123, 'synthetic/memory', lambda: self.metadata)

    def read_private(self, **kw):
        return self.source.read(['MEMORY.md'], ['MEMORY.md'], **kw)

    def test_refresh_dirty_and_metadata_only(self):
        (self.repo / 'MEMORY.md').write_text('dirty owner text')
        result = self.read_private(refresh=True)
        self.assertEqual(result['freshness'], 'fresh')
        self.assertIn('SYNTHETIC_PRIVATE_CANARY', result['files'][0]['text'])
        self.assertEqual((self.repo / 'MEMORY.md').read_text(), 'dirty owner text')
        self.assertNotIn('CANARY', (self.cache / 'state.json').read_text())
        self.assertEqual(self.read_private()['freshness'], 'stale')

    def test_two_synthetic_sessions_concurrent(self):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.read_private(refresh=True), range(2)))
        self.assertEqual(results[0]['commit'], results[1]['commit'])
        self.assertEqual(results[0]['files'], results[1]['files'])

    def test_offline_preserves_snapshot(self):
        original = self.read_private(refresh=True)
        git = self.source._git
        def offline(*args):
            if 'fetch' in args:
                raise Denied('synthetic offline')
            return git(*args)
        self.source._git = offline
        result = self.read_private(refresh=True)
        self.assertEqual(result['commit'], original['commit'])
        self.assertEqual(result['freshness'], 'unknown')

    def test_revocation_rename_visibility_and_id(self):
        self.read_private(refresh=True)
        for key, value in [('authorized', False), ('private', False),
                           ('full_name', 'synthetic/renamed'), ('id', 456)]:
            old = self.metadata[key]
            self.metadata[key] = value
            with self.assertRaises(Denied):
                self.read_private()
            self.metadata[key] = old

    def test_unknown_permission_denies_cache(self):
        self.read_private(refresh=True)
        self.source.verifier = lambda: None
        with self.assertRaises(Denied):
            self.read_private()

    def test_public_denies_before_cache(self):
        with self.assertRaises(Denied):
            self.read_private(public=True)
        self.assertFalse(self.cache.exists())
