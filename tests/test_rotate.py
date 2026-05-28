'''Tests for size-based log rotation.'''
import gzip
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from logrot.rotate import rotate_directory, rotate_file


FIXED_NOW = datetime(2024, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
STAMP = '20240102T030405Z'


def write_gzip(path: Path, payload: bytes = b'old\n') -> None:
    with gzip.open(path, 'wb') as handle:
        handle.write(payload)


class RotateFileTest(unittest.TestCase):
    def test_small_file_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'access.log'
            log.write_bytes(b'small\n')
            result = rotate_file(log, max_bytes=100, keep=7, now=FIXED_NOW)
            self.assertEqual(result.rotated, ())
            self.assertEqual(result.skipped, (log,))
            self.assertEqual(log.read_bytes(), b'small\n')

    def test_large_file_is_compressed_and_truncated(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'access.log'
            log.write_bytes(b'line\n' * 100)
            result = rotate_file(log, max_bytes=100, keep=7, now=FIXED_NOW)
            self.assertEqual(len(result.rotated), 1)
            self.assertEqual(result.rotated[0].name, f'access.log.{STAMP}.gz')
            self.assertEqual(gzip.decompress(result.rotated[0].read_bytes()), b'line\n' * 100)
            self.assertEqual(log.read_bytes(), b'')

    def test_retention_removes_oldest_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / 'access.log'
            log.write_bytes(b'x' * 200)
            for index in range(3):
                write_gzip(root / f'access.log.20240101T00000{index}Z.gz')
            result = rotate_file(log, max_bytes=100, keep=2, now=FIXED_NOW)
            self.assertEqual(len(result.removed), 2)
            archives = sorted(root.glob('access.log.*.gz'))
            self.assertEqual(len(archives), 2)
            self.assertIn(f'access.log.{STAMP}.gz', [path.name for path in archives])

    def test_dry_run_leaves_files_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / 'access.log'
            log.write_bytes(b'x' * 200)
            old = root / 'access.log.20240101T000000Z.gz'
            write_gzip(old)
            result = rotate_file(log, max_bytes=100, keep=1, dry_run=True, now=FIXED_NOW)
            self.assertTrue(result.changed)
            self.assertEqual(log.stat().st_size, 200)
            self.assertTrue(old.exists())
            self.assertFalse((root / f'access.log.{STAMP}.gz').exists())

    def test_invalid_limits_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'access.log'
            log.write_bytes(b'x')
            with self.assertRaises(ValueError):
                rotate_file(log, max_bytes=0, keep=1)
            with self.assertRaises(ValueError):
                rotate_file(log, max_bytes=100, keep=-1)


class RotateDirectoryTest(unittest.TestCase):
    def test_directory_uses_pattern_and_rotates_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            access = root / 'access.log'
            other = root / 'notes.txt'
            access.write_bytes(b'x' * 200)
            other.write_bytes(b'y' * 200)
            result = rotate_directory(root, max_bytes=100, keep=7, pattern='*.log', now=FIXED_NOW)
            self.assertEqual(len(result.rotated), 1)
            self.assertEqual(access.read_bytes(), b'')
            self.assertEqual(other.read_bytes(), b'y' * 200)

    def test_missing_directory_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / 'missing'
            with self.assertRaises(NotADirectoryError):
                rotate_directory(missing)


if __name__ == '__main__':
    unittest.main()
