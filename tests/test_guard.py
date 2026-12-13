import asyncio
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from omniagent.guard import EvidenceGuard


SOURCE=Path('examples/guard_fixtures/results.csv')
def report(wrong=False):return [dict(model='Model A',version='v1',accuracy='91',ref='2' if wrong else '1'),dict(model='Model A',version='v2',accuracy='91',ref='2')]
def guard(**kw):
    options=dict(keys=['model','version'],value='accuracy');options.update(kw)
    return EvidenceGuard.from_file(SOURCE,**options)


class GuardChecks(unittest.TestCase):
    def test_default_complete_coverage_and_final_output_copy(self):
        candidate=report();g=guard();result=g.run(lambda task:candidate,'Report both versions')
        self.assertTrue(result.allowed);self.assertEqual(result.evidence['scope'],'complete-source-key-groups')
        candidate[0]['ref']='2';self.assertEqual(result.report[0]['ref'],'1')
        output=result.report;output.clear();self.assertEqual(len(result.report),2)
        failed=g.run(lambda task:report()[:1],'Report both',max_retries=0)
        self.assertFalse(failed.allowed);self.assertIsNone(failed.report);self.assertEqual(failed.verification['code'],'MISSING_ITEM')
    def test_limited_correction_actual_last_output_and_attempt_count(self):
        calls=[]
        def agent(prompt):calls.append(json.loads(prompt));return report(len(calls)==1)
        result=guard().run(agent,'Report all',max_retries=2)
        self.assertTrue(result.allowed);self.assertEqual(result.attempts,2);self.assertEqual(calls[1]['feedback']['code'],'CITATION_KEY_MISMATCH')
        failed=guard().run(lambda task:report(True),'Report all',max_retries=2)
        self.assertFalse(failed.allowed);self.assertLessEqual(failed.attempts,3)
    def test_tool_result_or_stale_structured_response_cannot_authorize_final(self):
        for state in [dict(messages=[dict(role='assistant',content=json.dumps(report())),dict(role='tool',content=json.dumps(report()))]),
                      dict(structured_response=report(),messages=[dict(role='assistant',content=json.dumps(report(True)))])]:
            result=guard().run(lambda task:state,'Final only',max_retries=0)
            self.assertFalse(result.allowed);self.assertEqual(result.verification['code'],'INVALID_HOST_OUTPUT')
    def test_prose_unknown_fields_and_wrong_reference_block(self):
        for value in ['Here is a verified report: '+json.dumps(report()),[dict(report()[0],extra='unchecked')],report(True)]:
            result=guard().run(lambda task:value,'Check actual final',max_retries=0)
            self.assertFalse(result.allowed);self.assertIsNone(result.report)
    def test_file_and_expected_mutation_do_not_change_host_snapshot(self):
        expected=[dict(model='Model A',version='v1')];g=guard(expected=expected);expected.clear()
        result=g.run(lambda prompt:report()[:1],'Only v1',max_retries=0)
        self.assertTrue(result.allowed);self.assertEqual(result.evidence['sha'],sha256(SOURCE.read_bytes()).hexdigest())
    def test_conflict_requires_review_without_repair(self):
        runtime=Path('examples/guard_fixtures/.runtime');runtime.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=runtime) as temp:
            file=Path(temp)/'s.csv';file.write_text(SOURCE.read_text()+'Model A,v1,92\n',encoding='utf-8')
            calls=[];g=EvidenceGuard.from_file(file,keys=['model','version'],value='accuracy')
            result=g.run(lambda task:(calls.append(1) or report()),'Report',max_retries=2)
            self.assertEqual(result.verification['code'],'GROUP_CONFLICT');self.assertEqual(len(calls),1)
    def test_csv_multiline_source_positions(self):
        runtime=Path('examples/guard_fixtures/.runtime');runtime.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=runtime) as temp:
            file=Path(temp)/'s.csv';file.write_text('id,value\nA,"line1\nline2"\nB,text\n',encoding='utf-8')
            g=EvidenceGuard.from_file(file,keys=['id'],value='value');self.assertEqual(g.evidence['lines'],[2,4])
    def test_invalid_configuration_and_retry_limit(self):
        with self.assertRaises(ValueError):guard(keys=[])
        for value in (-1,True,11):
            with self.assertRaises(ValueError):guard().run(lambda prompt:report(),'Task',max_retries=value)
    @unittest.skipUnless(importlib.util.find_spec('openpyxl'),'Optional XLSX')
    def test_real_xlsx_reader_and_multiple_sheet_selection(self):
        import openpyxl
        runtime=Path('examples/guard_fixtures/.runtime');runtime.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=runtime) as temp:
            file=Path(temp)/'s.xlsx';book=openpyxl.Workbook();ws=book.active;ws.title='Results';ws.append(['model','version','accuracy']);ws.append(['Model A','v1',91]);ws.append(['Model A','v2',91]);book.save(file);book.close()
            g=EvidenceGuard.from_file(file,keys=['model','version'],value='accuracy');result=g.run(lambda prompt:report(),'All')
            self.assertTrue(result.allowed);self.assertEqual(result.evidence['sheet'],'Results');self.assertNotEqual(result.evidence['sha'],result.evidence['table_sha'])
            book=openpyxl.load_workbook(file);book.create_sheet('Other').append(['id','value']);book['Other'].append(['x','1']);book.save(file);book.close()
            with self.assertRaises(ValueError):EvidenceGuard.from_file(file,keys=['model','version'],value='accuracy')
            self.assertTrue(EvidenceGuard.from_file(file,keys=['model','version'],value='accuracy',sheet='Results').run(lambda prompt:report(),'All').allowed)


class AsyncChecks(unittest.IsolatedAsyncioTestCase):
    async def test_ainvoke_messages_and_running_loop_guidance(self):
        class Host:
            async def ainvoke(self,payload):return {'messages':[{'role':'assistant','content':json.dumps(report())}]}
        self.assertTrue((await guard().arun(Host(),'Report')).allowed)
        with self.assertRaises(RuntimeError):guard().run(Host(),'Report')
    async def test_host_timeout_and_cancellation_cleanup_are_bounded(self):
        class Slow:
            async def ainvoke(self,payload):
                try:await asyncio.sleep(1)
                except asyncio.CancelledError:await asyncio.sleep(.1)
                return report()
        result=await guard().arun(Slow(),'Report',timeout=.02)
        self.assertEqual(result.verification['code'],'HOST_TIMEOUT');self.assertIsNone(result.report)

class DeadlineChecks(unittest.TestCase):
    def test_blocking_host_does_not_delay_run_or_publish_late(self):
        import time
        from threading import Event
        release=Event()
        calls=[]
        def slow(_):
            calls.append(1)
            release.wait(1.2)
            return report()
        verifier=guard()
        start=time.monotonic()
        try:
            result=verifier.run(slow,'Review',timeout=.04)
            elapsed=time.monotonic()-start
        finally:
            release.set()
        self.assertLess(elapsed,.6)
        self.assertLess(abs(result.elapsed_ms-elapsed*1000),200)
        self.assertEqual(result.verification['code'],'HOST_TIMEOUT')
        self.assertIsNone(result.report)
        self.assertEqual(len(calls),1)
