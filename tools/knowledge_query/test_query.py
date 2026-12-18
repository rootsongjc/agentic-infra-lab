import pathlib
import subprocess
import tempfile
import unittest
from query import query, Denied


class QueryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = pathlib.Path(self.temp.name)
        def git(*args):
            return subprocess.check_output(['git', '-C', str(self.repo), *args], stderr=subprocess.DEVNULL).decode().strip()
        self.git = git
        git('init')
        (self.repo / 'index.md').write_text('Synthetic index: architecture.md\n')
        (self.repo / 'architecture.md').write_text('Synthetic runtime evidence\n')
        (self.repo / 'MEMORY.md').write_text('SYNTHETIC_PRIVATE_CANARY\n')
        (self.repo / 'link.md').symlink_to('MEMORY.md')
        git('add', '.')
        git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            '-c', 'core.hooksPath=/dev/null', 'commit', '-m', 'Fixture')
        self.commit = git('rev-parse', 'HEAD')

    def read(self, paths=None, **kw):
        paths = paths or ['index.md']
        return query(self.repo, self.commit, paths, paths, **kw)

    def test_snapshot_and_provenance(self):
        (self.repo / 'index.md').write_text('uncommitted change')
        result = self.read()
        self.assertIn('Synthetic index', result['files'][0]['text'])
        self.assertEqual(result['commit'], self.commit)
        self.assertIn('unverified', result['freshness'])

    def test_private_denied(self):
        with self.assertRaises(Denied):
            self.read(['MEMORY.md'], domain='private')

    def test_allowlist(self):
        with self.assertRaises(Denied):
            query(self.repo, self.commit, ['MEMORY.md'], ['index.md'])

    def test_symlink(self):
        with self.assertRaises(Denied):
            self.read(['link.md'])

    def test_budget(self):
        with self.assertRaises(Denied):
            self.read(budget=1)

    def test_traversal(self):
        with self.assertRaises(Denied):
            self.read(['../MEMORY.md'])

    def test_missing_snapshot(self):
        with self.assertRaises(Denied):
            query(self.repo, '0' * 40, ['index.md'], ['index.md'])

    def test_same_source(self):
        self.assertEqual(self.read()['files'], self.read()['files'])

    def test_no_network_or_sync(self):
        self.git('remote', 'add', 'origin', 'https://example.invalid/unavailable.git')
        self.assertEqual(self.read()['commit'], self.commit)


if __name__ == '__main__':
    unittest.main()
