import errno
import os
import tempfile
import unittest
from unittest.mock import patch

from dtl import cli


class _FakeTree:
    def __init__(self, text: str = '', error: Exception | None = None) -> None:
        self._text = text
        self._error = error

    def format(self) -> str:
        if self._error is not None:
            raise self._error
        return self._text


class TestWriteFile(unittest.TestCase):
    def test_writes_formatted_content_and_cleans_temp(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            target = os.path.join(tmpdir, 'notes.dtl')
            with open(target, 'w') as f:
                f.write('old content\n')

            cli.write_file(target, _FakeTree('new content\n'))

            with open(target, 'r') as f:
                self.assertEqual(f.read(), 'new content\n')
            self.assertEqual(os.listdir(tmpdir), ['notes.dtl'])

    def test_preserves_original_file_on_enospc(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            target = os.path.join(tmpdir, 'notes.dtl')
            original = '@2026 January 1st\n    @12:00 [Important entry]\n'
            with open(target, 'w') as f:
                f.write(original)

            real_ntf = tempfile.NamedTemporaryFile

            class _FullDiskTempFile:
                def __init__(self, *args, **kwargs):
                    self._file = real_ntf(*args, **kwargs)
                    self.name = self._file.name

                def __enter__(self):
                    return self

                def __exit__(self, exc_type, exc, tb):
                    self._file.close()

                def write(self, data):
                    raise OSError(errno.ENOSPC, 'No space left on device')

            with patch.object(cli.tempfile, 'NamedTemporaryFile', _FullDiskTempFile):
                with self.assertRaises(OSError) as ctx:
                    cli.write_file(target, _FakeTree('updated content\n'))

            self.assertEqual(ctx.exception.errno, errno.ENOSPC)
            with open(target, 'r') as f:
                self.assertEqual(f.read(), original)
            self.assertEqual(os.listdir(tmpdir), ['notes.dtl'])

    def test_preserves_original_file_when_format_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            target = os.path.join(tmpdir, 'notes.dtl')
            with open(target, 'w') as f:
                f.write('original\n')

            with self.assertRaises(RuntimeError):
                cli.write_file(target, _FakeTree(error=RuntimeError('format boom')))

            with open(target, 'r') as f:
                self.assertEqual(f.read(), 'original\n')
            self.assertEqual(os.listdir(tmpdir), ['notes.dtl'])

    def test_preserves_original_file_when_replace_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            target = os.path.join(tmpdir, 'notes.dtl')
            with open(target, 'w') as f:
                f.write('original\n')

            with patch.object(cli.os, 'replace', side_effect=OSError(errno.EIO, 'I/O error')):
                with self.assertRaises(OSError) as ctx:
                    cli.write_file(target, _FakeTree('updated\n'))

            self.assertEqual(ctx.exception.errno, errno.EIO)
            with open(target, 'r') as f:
                self.assertEqual(f.read(), 'original\n')
            self.assertEqual(os.listdir(tmpdir), ['notes.dtl'])

    def test_relative_file_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            prev_cwd = os.getcwd()
            os.chdir(tmpdir)
            try:
                with open('notes.dtl', 'w') as f:
                    f.write('old\n')

                cli.write_file('notes.dtl', _FakeTree('new\n'))

                with open('notes.dtl', 'r') as f:
                    self.assertEqual(f.read(), 'new\n')
                self.assertEqual(os.listdir(tmpdir), ['notes.dtl'])
            finally:
                os.chdir(prev_cwd)


if __name__ == '__main__':
    unittest.main()
