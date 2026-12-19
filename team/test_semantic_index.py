import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from team import semantic_index as si


def fake(strings):
    return [[1.0, *([0.0]*511)] for _ in strings]


class SemanticTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'test.sqlite3'
        scope = patch.dict(os.environ, OA_INDEX_PATH=str(path), OA_EMBED_DIR='mock')
        scope.start()
        self.addCleanup(scope.stop)
        mock = patch.object(si, '_encoder', return_value=fake)
        self.encoder = mock.start()
        self.addCleanup(mock.stop)
        self.docs = [dict(id='id', title='Doc', text='订单须在一天内发货。')]

    def check(self, owner='a', q='订单'):
        return si.search_indexed(owner, self.docs, q)

    def test_persistent_scope(self):
        self.assertEqual(self.check()['retrieval']['indexed'],1)
        self.assertEqual(self.check()['retrieval']['reused'],1)
        self.assertEqual(self.check('b')['retrieval']['indexed'],1)
        self.assertTrue(si.purge('a','id'))
        self.assertEqual(self.check('b')['retrieval']['reused'],1)
        self.assertEqual(self.check()['retrieval']['indexed'],1)
        self.docs[0]['text']='订单即日送达。'
        changed=self.check()
        self.assertEqual(changed['retrieval']['indexed'],1)
        self.assertIn('即日',changed['answer'])
        self.assertNotIn('发货',changed['answer'])

    def test_similar_not_confirmed(self):
        result=self.check(q='宇航员')
        self.assertTrue(result['related'])
        self.assertFalse(result['hits'])
        self.assertNotIn('订单',result['answer'])
        self.assertFalse(si.search_indexed('a',[],'订单')['related'])

    def test_model_fallback(self):
        self.encoder.side_effect=ImportError()
        result=self.check()
        self.assertEqual(result['retrieval']['mode'],'lexical')
        self.assertTrue(result['hits'])
        self.assertFalse(result['related'])

    def test_limits(self):
        with self.assertRaises(ValueError):
            self.check(owner='')
        with self.assertRaises(ValueError):
            self.check(q=' ')
        self.docs = [dict(id=str(i), title='large', text='X'*32000) for i in range(3)]
        self.assertEqual(self.check()['retrieval']['mode'],'lexical')
        self.encoder.assert_not_called()
