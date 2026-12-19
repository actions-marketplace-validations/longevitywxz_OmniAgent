from io import BytesIO
from pathlib import Path
from hashlib import sha256
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from omniagent.delivery import bind_task, inspect_delivery
from omniagent.verified_zip import prepare, main

ROOT=Path(__file__).resolve().parents[1]/'examples/delivery'
POLICY=ROOT/'policy.json'
SOURCE={k:(ROOT/f'{k}.csv').read_bytes() for k in ('orders','rates')}


class PackageChecks(unittest.TestCase):
    def test_zip_exact_bytes(self):
        pin=bind_task(POLICY.read_bytes(),SOURCE)
        verdict,data=prepare(POLICY,ROOT/'bundle',expected_task_sha=pin)
        self.assertEqual(sha256(data).hexdigest(),verdict['archive_sha'])
        with ZipFile(BytesIO(data)) as archive:
            self.assertEqual({name:sha256(archive.read(name)).hexdigest() for name in archive.namelist()},verdict['files_sha'])
        self.assertIsNone(prepare(POLICY,ROOT/'bundle',expected_task_sha='0'*64)[1])

    def test_stale_decision_and_no_overwrite(self):
        pin=bind_task(POLICY.read_bytes(),SOURCE)
        decision=inspect_delivery(POLICY,ROOT/'bundle')
        decision['files_sha']['report.md']='a'*64
        with patch('omniagent.verified_zip.inspect_delivery',return_value=decision):
            self.assertIsNone(prepare(POLICY,ROOT/'bundle',expected_task_sha=pin)[1])
        with TemporaryDirectory() as d:
            dest=Path(d)/'existing.zip'
            dest.write_bytes(b'previous')
            args=['--policy',str(POLICY),'--bundle',str(ROOT/'bundle'),'--expected-task-sha',pin,'--out',str(dest)]
            self.assertEqual(main(args),1)
            self.assertEqual(dest.read_bytes(),b'previous')
