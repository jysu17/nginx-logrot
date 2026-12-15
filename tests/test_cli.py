'''Command line behaviour for logrot.'''
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from logrot.cli import build_parser, main


class CliTest(unittest.TestCase):
    def test_parser_defaults(self):
        args = build_parser().parse_args(['--dir', '/tmp/logs'])
        self.assertEqual(args.max_bytes, 10 * 1024 * 1024)
        self.assertEqual(args.keep, 7)
        self.assertEqual(args.pattern, '*.log')
        self.assertFalse(args.dry_run)

    def test_main_rotates_large_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / 'access.log'
            log.write_bytes(b'line\n' * 100)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(['--dir', tmp, '--max-bytes', '100', '--keep', '1'])
            self.assertEqual(code, 0)
            self.assertEqual(log.read_bytes(), b'')
            self.assertIn('rotated access.log', stdout.getvalue())
            self.assertEqual(len(list(root.glob('access.log.*.gz'))), 1)

    def test_main_rejects_negative_keep(self):
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(['--dir', tmp, '--keep', '-1'])
            self.assertEqual(code, 2)
            self.assertIn('keep must be zero or greater', stderr.getvalue())

    def test_dry_run_leaves_log_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / 'access.log'
            log.write_bytes(b'x' * 200)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(['--dir', tmp, '--max-bytes', '100', '--dry-run'])
            self.assertEqual(code, 0)
            self.assertEqual(log.stat().st_size, 200)
            self.assertEqual(list(root.glob('*.gz')), [])
            self.assertIn('dry run: no files were changed', stdout.getvalue())


if __name__ == '__main__':
    unittest.main()
