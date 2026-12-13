import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.verify_wheel import verify


class ReleaseWheel(unittest.TestCase):
    def test_manifest_line_endings_and_identity(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            wheel = folder/'omniagent_evidence-1.2.3-py3-none-any.whl'
            wheel.write_bytes(b'fixture')
            manifest = folder/'SHA256SUMS.txt'
            line = hashlib.sha256(b'fixture').hexdigest() + '  ' + wheel.name
            for end in ('\r\n', '\n', ''):
                manifest.write_bytes((line + end).encode())
                verify(folder, 'v1.2.3')
            for text in (line + '\n' + line, '0'*64 + line[64:], ''):
                manifest.write_bytes(text.encode())
                with self.assertRaises(ValueError):
                    verify(folder, 'v1.2.3')
            manifest.write_bytes(line.encode())
            with self.assertRaises(ValueError):
                verify(folder, 'v1.2.4')
            (folder/'extra.whl').write_bytes(b'fixture')
            with self.assertRaises(ValueError):
                verify(folder, 'v1.2.3')
