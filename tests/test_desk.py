import unittest
from omniagent import claims


def table(rows=None):
    return dict(columns=['地区','季度','销售额'],rows=rows or [['华东','一季度','120'],['华东','二季度','120'],['华南','一季度','80']],name='sales.csv',sheet='',sha='example',lines=[2,3,4])


class Desk(unittest.TestCase):
    def test_click_does_not_attest(self):
        for u in ['元','万元','亿元','箱']:
            f=table()
            a=claims.extract_claims(f,'华东一季度销售额为120'+u+' [R2]。')
            c=a['candidates'][0]
            self.assertEqual(claims.review(f,a['rule'],[c])[0]['suggestion'],0)
            c.update(ref='R1',confirmed=True)
            self.assertEqual(claims.review(f,a['rule'],[c])[0]['code'],'SEMANTIC_REVIEW')

    def test_fix_and_reopen(self):
        from studio.desk import check
        d=dict(source=table(),text='华东一季度销售额为120万元 [R2]。华南一季度销售额为90万元 [R3]。整体表现良好。')
        a=check(d)
        x,y=a['entries']
        self.assertEqual(x['code'],'CITATION_KEY_MISMATCH')
        self.assertEqual(y['code'],'VALUE_MISMATCH')
        self.assertEqual(x['suggested_ref'],'R1')
        self.assertIsNone(y['suggested_ref'])
        self.assertEqual(len(a['unparsed']),1)
        self.assertEqual(check(dict(d,mode='auto'))['revised'],d['text'])
        changes={'0':dict(original=x['original'],accept=True),'1':dict(original=y['original'],accept=True)}
        b=check(dict(d,edits=changes))
        self.assertIn('80万元 [R3]',b['revised'])
        cold=check(dict(d,text=b['revised']))
        self.assertEqual([r['status'] for r in b['entries']],['SEMANTIC_REVIEW']*2)
        self.assertEqual([r['status'] for r in cold['entries']],['SEMANTIC_REVIEW']*2)
        changes['0'].update(unit='元',reviewer='审阅人',note='原件附注')
        self.assertEqual(check(dict(d,edits=changes))['human'],0)
        changes['0']['unit']='万元'
        manual=check(dict(d,edits=changes))
        self.assertEqual(manual['human'],1)
        self.assertFalse(manual['complete'])
        self.assertEqual(check(dict(d,edits=changes,mode='check'))['revised'],d['text'])

    def test_multi_and_auto(self):
        from studio.desk import check
        d=dict(source=table(),text='华东一季度销售额为120 [R2]。华南一季度销售额为90 [R3]。',mode='auto')
        a=check(d)
        self.assertTrue(a['complete'],a['entries'])
        self.assertEqual(a['revised'],'华东一季度销售额为120 [R1]。华南一季度销售额为80 [R3]。')
        alt=table([['华东','一季度','150']])
        d.update(others=[dict(alt,name='extra.csv')])
        r=check(d)
        self.assertEqual(r['entries'][0]['status'],'SOURCE_CONFLICT')
        self.assertFalse(r['complete'])
        self.assertFalse(r['entries'][0]['changed'])
        review={'0':dict(original=r['entries'][0]['original'],choose=True,accept=True,note='v2',reviewer='A')}
        self.assertEqual(check(dict(d,edits=review))['entries'][0]['status'],'MANUAL')

    def test_exact_fields_and_origins(self):
        from studio.desk import check
        a=table(); a['columns'].append('单位')
        for r in a['rows']:r.append('万元')
        def first(s,others=None):
            return check({'text':s,'source':a,'others':others or [],'mode':'auto'})['entries'][0]
        e=first('华东一季度销售额低于 90万元 [R1]。')
        self.assertEqual(e['status'],'SEMANTIC_REVIEW')
        self.assertEqual(e['fields'][2]['state'],'DIFF')
        b=dict(a,rows=[['华东','一季度','120.00','万元']],name='b.csv')
        e=first('华东一季度销售额为120万元 [R1]。',[b])
        self.assertEqual(e['status'],'MATCH')
        self.assertFalse(e['automatic'])
        self.assertEqual(e['dependencies'][1]['relation'],'SUPPORTS')
        c=dict(b,rows=[['华北','一季度','120.00','万元']])
        alt=first('华北一季度销售额为120万元 [R1]。',[c])
        self.assertFalse(alt['changed'])
        self.assertNotEqual(alt['status'],'MATCH')
        self.assertEqual(alt['dependencies'][0]['relation'],'ALTERNATIVE')

    def test_unit_with_linked_passage(self):
        from studio.desk import check
        s='华东一季度销售额为120万元 [R1]。'
        request=dict(text=s,source=table(),documentMap=[-1,0],
            others=[dict(name='notes.txt',text='说明\n单位为万元',rows=[],sha='b')],
            edits={'0':dict(original=s,unit='万元',note='说明',reviewer='A',context=dict(file=1,line=1))})
        self.assertEqual(check(request)['human'],0)
        request['edits']['0']['context']['line']=2
        a=check(request)['entries'][0]
        self.assertEqual((a['context']['line'],a['status'],a['context']['sha']),(2,'MANUAL','b'))
        request['edits']['0']['context']['line']=9
        with self.assertRaises(ValueError):check(request)
