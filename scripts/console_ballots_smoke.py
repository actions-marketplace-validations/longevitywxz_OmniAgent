"""Offline Edge smoke. All host data are fictional. No votes from people or training."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import threading

from playwright.sync_api import expect,sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio.__main__ import StudioServer,Handler


def as_file(data):
    return dict(name='input.json',mimeType='application/json',buffer=json.dumps(data).encode())


def fake():
    return dict(kind='real-traces',rows=[
        dict(task='private-task-'+str(i),family='private-family',author='author',purpose='feedback',
             permission='local-only',version='private-model-42',code='MODEL_VERDICT_PRIVATE',
             evidence='private evidence '+str(i),a='private first '+str(i),b='private second '+str(i),
             reviews=[dict(reviewer='old',choice='unsure')])
        for i in range(4)])


def run(browser,home,out):
    errors=[]
    def open_panel(width=1366,locale='zh-CN'):
        page=browser.new_page(locale=locale,viewport={'width':width,'height':900})
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_default_timeout(4500)
        page.goto(home+'/console#feedback',wait_until='networkidle')
        page.click('[data-pool=real]')
        expect(page.locator('#reviewDemo')).to_be_enabled()
        return page

    def load(page,doc=None):
        if doc:
            page.check('#rights')
            page.set_input_files('#realFile',as_file(doc))
        else:
            page.click('#reviewDemo')
        page.wait_for_selector('#realChoose')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert 'MODEL_VERDICT_PRIVATE' not in page.locator('#realPanel').inner_html()
        assert 'old' not in page.locator('#realPanel').inner_text().split()
        if page.locator('#isolated').count():
            assert not page.locator('#choice').count()
        else:
            assert not page.locator('#choice').input_value()

    def download(page):
        with page.expect_download() as job:
            page.click('#exportVotes')
        raw=job.value.path().read_text('utf8')
        job.value.delete()
        assert all(s not in raw.lower() for s in ('private','model_verdict','author','practice-','north','latency'))
        return json.loads(raw)

    def vote(name,width,doc=None,reverse=False):
        p=open_panel(width,'en-US' if width==390 else 'zh-CN')
        load(p,doc)
        assert p.is_disabled('#exportVotes')
        if doc:
            for bad in ['AUTHOR','Old','bad alias']:
                p.fill('#judgeId',bad)
                p.select_option('#choice','a')
                p.click('#judge')
                expect(p.locator('#reviewWarn')).not_to_be_empty()
        p.fill('#judgeId',name)
        for i in range(4 if doc else 2):
            if reverse:
                before=p.inner_text('#candidateA')
                p.click('#swapAB')
                assert before==p.inner_text('#candidateB')
            if i==0 and not doc:
                p.locator('#reviewEvidence').scroll_into_view_if_needed()
                p.screenshot(path=out/f'review-{width}.png')
            pick='a' if p.inner_text('#candidateA').startswith('private first') else 'b'
            if doc:
                choice=[pick,'both_bad','equal','unsure'][i]
            else:
                choice='b' if reverse else 'a'
                if i==1:choice='a'
            p.select_option('#choice',choice)
            p.click('#judge')
            assert p.input_value('#choice')==''
        assert p.is_disabled('#judge')
        p.click('#mergeMode')
        expect(p.locator('#realError')).not_to_be_empty()
        assert not p.locator('#voteFiles').count()
        p.check('#voteRights')
        data=download(p)
        expect(p.locator('#receiptSig')).to_be_visible()
        p.check('#voteRights')
        assert download(p)==data
        p.close()
        return data

    def rejected(p,vote):
        p.set_input_files('#voteFiles',as_file(vote))
        expect(p.locator('#realError')).not_to_be_empty()
        assert not p.locator('#mergedDecisions').count()

    def reconcile(doc,first,second):
        p=open_panel(320)
        load(p,doc)
        p.click('#mergeMode')
        p.set_input_files('#voteFiles',as_file(first))
        expect(p.locator('#voteReceipts p')).to_have_count(1)
        assert not p.locator('#mergedDecisions').count()
        rejected(p,first)
        rejected(p,dict(second,reviewer=first['reviewer'].upper()))
        rejected(p,dict(second,reviewer='author'))
        rejected(p,dict(second,version='0.0.1'))
        rejected(p,dict(second,purpose='evaluation'))
        rejected(p,dict(second,batch='0'*64))
        rejected(p,dict(second,votes=list(reversed(second['votes']))))
        rejected(p,dict(second,votes=second['votes'][:-1]))
        rejected(p,dict(second,alien='unrecognized'))
        changed=deepcopy(second)
        changed['votes'][0]['choice']='equal'
        rejected(p,changed)
        changed=deepcopy(second)
        changed['votes'][0]['order']='BA' if changed['votes'][0]['order']=='AB' else 'AB'
        rejected(p,changed)
        expect(p.locator('#voteReceipts p')).to_have_count(1)
        p.set_input_files('#voteFiles',as_file(second))
        expect(p.locator('#mergedDecisions details')).to_have_count(len(first['votes']))
        assert p.locator('#mergedDecisions .bad').count()==1
        assert p.locator('#quality b').last.text_content()=='0'
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert p.is_disabled('#reviewMode')
        if not doc:
            p.locator('#mergedDecisions').scroll_into_view_if_needed()
            p.screenshot(path=out/'merge-320.png')
        p.click('#resetVotes')
        assert p.is_disabled('#reviewMode')
        p.set_input_files('#voteFiles',[as_file(first),as_file(second)])
        expect(p.locator('#mergedDecisions')).to_be_visible()
        p.close()

    one=vote('R1',1366)
    two=vote('R2',390,reverse=True)
    reconcile(None,one,two)
    print('PASS two fictional demo tasks, swapped display order and one disagreement',flush=True)
    doc=fake()
    first=vote('X',1366,doc)
    second=vote('Y',390,doc,True)
    reconcile(doc,first,second)
    print('PASS four constructed records, both poor, equivalent and insufficient evidence',flush=True)
    p=open_panel()
    variants=[dict(doc,rows=list(reversed(doc['rows'])))]
    for field,value in [('evidence','different'),('permission','redistribution'),('version','x'),
                        ('code','DIFFERENT'),('author','someone'),('a','different')]:
        changed=deepcopy(doc)
        changed['rows'][0][field]=value
        variants.append(changed)
    for changed in variants:
        load(p,changed)
        if changed['rows'][0]['permission']=='redistribution':
            assert p.locator('#isolated').count()==1
            p.click('#forgetReal')
            for r in changed['rows']:
                r['permission']='redistribution'
            load(p,changed)
        p.click('#mergeMode')
        rejected(p,first)
        p.click('#forgetReal')
    load(p,doc)
    p.click('#mergeMode')
    rejected(p,one)
    p.close()
    assert not errors,errors
    print('PASS wrong batch, purpose, scope, aliases, version, signature changes, prior reviewer and duplicate rejection',flush=True)


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('out',type=Path)
    out=args.parse_args().out
    out.mkdir(exist_ok=True,parents=True)
    with StudioServer(('127.0.0.1',0),Handler) as server:
        server.data=out
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with sync_playwright() as driver:
                browser=driver.chromium.launch(channel='msedge',headless=True)
                run(browser,'http://127.0.0.1:'+str(server.server_port),out)
                browser.close()
        finally:
            server.shutdown()
            thread.join()
