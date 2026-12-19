import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db('init')
        self.db('add', 'Сергей Кузнецов')
        self.before = self.db('show')
        self.assertEqual(self.before, '1 Сергей Кузнецов\nСтрок: 1')

    def db(self, *args, keep=5, failure=None):
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name('db.py')), *args],
            env=dict(os.environ, V6_ROOT=str(self.root), KEEP=str(keep)),
            capture_output=True, text=True, timeout=15)
        if failure:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(failure, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_restore_selected_version(self):
        first = self.db('backup')
        self.db('add', 'Вера')
        self.db('backup')
        self.db('clear', '--confirm')
        self.assertEqual(self.db('show'), 'Строк: 0')
        for _ in range(2):
            self.db('restore', first)
            self.assertEqual(self.db('show'), self.before)

    def test_rejections(self):
        self.db('clear', failure='--confirm')
        self.db('restore', 'backup_20000101T000000_000000Z', failure='Нет такой версии')
        self.db('backup', keep=0, failure='KEEP')
        version = self.db('backup')
        with (self.root / 'backups' / version / 'app.sqlite').open('ab') as f:
            f.write(b'damage')
        self.db('restore', version, failure='SHA-256')
        self.assertEqual(self.db('show'), self.before)

    def test_rotation(self):
        versions = [self.db('backup') for _ in range(6)]
        self.assertEqual(self.db('list').splitlines(), versions[-5:])
        for version in versions[-5:]:
            self.db('verify', version)


if __name__ == '__main__':
    unittest.main()
