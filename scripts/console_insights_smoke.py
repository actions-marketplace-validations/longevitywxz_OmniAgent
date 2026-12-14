"""Run local Studio console smoke tests. Inputs are synthetic QA fixtures only."""
import argparse
import json
from pathlib import Path
import sys
import threading
from playwright.sync_api import expect,sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio.__main__ import StudioServer, Handler


def payload(obj):
    return dict(name='input.json',mimeType='application/json',buffer=json.dumps(obj).encode())


def check(page,home,output,width,locale,archive):
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.set_default_timeout(4500)
    page.goto(home+'/console#metrics',wait_until='networkidle')
    def shot(name):
        print(name,width,page.evaluate('document.documentElement.scrollWidth-innerWidth'),flush=True)
        page.screenshot(path=output/(name+'-'+str(width)+'.png'))
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors,errors
    def download(button):
        with page.expect_download() as pending:
            page.click(button)
        job=pending.value
        data=json.loads(job.path().read_bytes())
        job.delete()
        return data
    assert page.locator('#console-nav a').count()==5
    expect(page.locator('#compareSystem option')).to_have_count(3)
    expect(page.locator('#failureDetail')).to_contain_text('0.11.0')
    assert page.locator('[data-drill]').count()==20
    shot('new')
    for i,k in [(20,'annual'),(48,'trace')]:
        f=next(archive.glob('*'+str(i)+'*.json')) if archive else None
        x=json.loads(f.read_bytes()) if f else page.evaluate('k=>window.oaCases[k]',k)
        page.set_input_files('#evalFile',payload(x))
        expect(page.locator('#compareSystem option')).to_have_count(2 if i==20 else 3)
        assert not page.locator('#evalError').inner_text()
        expect(page.locator('[data-drill]')).to_have_count(i)
        assert download('#evalTemplate')==x
        if i==20:
            page.click('[data-bucket=risk]')
            assert page.locator('[data-drill]').count()==6
            item=page.locator('#failureDetail p code')
            previous=item.text_content()
            page.keyboard.press('ArrowRight')
            assert previous!=item.text_content()
            page.keyboard.press('ArrowLeft')
            assert previous==item.text_content()
            expect(page.locator('#failureDetail mark').first).to_be_visible()
            page.locator('#decisionExplorer').scroll_into_view_if_needed()
            shot('cases')
            page.click('#neighbor')
            assert previous!=item.text_content()
            page.click('#localEvidence summary')
            file=download('#contextTemplate')
            file['rows']=file['rows'][:1]
            file['rows'][0].update(sentence='LOCAL_ONLY <b>test</b>',evidence='raw-secret')
            page.set_input_files('#contextFile',payload(file))
            expect(page.locator('#localEvidence summary')).to_contain_text('1')
            page.click('[data-drill="0"]')
            expect(page.locator('#failureDetail')).to_contain_text('LOCAL_ONLY <b>')
            assert download('#evalTemplate')==x
        else:
            expect(page.locator('#failureDetail')).to_contain_text('R1')
            page.click('#swapStudy')
            page.click('[data-bucket=worse]')
            assert page.locator('[data-drill]').count()==4
    if width==1366:
        page.click('#console-nav [href="#play"]')
        page.select_option('#purpose','feedback')
        for index in range(2):
            page.click('#start')
            page.wait_for_selector('#makeRegression')
            page.click('#console-nav [href="#feedback"]')
            page.check('#reviewConsent')
            page.click('#confirmFeedback')
            expect(page.locator('#feedbackStatus')).to_contain_text('已确认')
            if not index:
                page.click('#console-nav [href="#play"]')
        assert len(download('#exportPairs')['rows'])==1
        assert len(download('#exportTraces')['rows'])==1
        assert page.locator('#quality b').all_text_contents()[:4]==['2','1','1','1']
        shot('synthetic')
    else:
        page.click('#console-nav [href="#feedback"]')
    page.click('[data-pool=real]')
    assert page.is_disabled('#realImport')
    page.check('#rights')
    doc=download('#realTemplate')
    row=doc['rows'][0]
    row.update(task='qa-test',family='isolated',version='test',code='MISMATCH',
               evidence='Synthetic fixture',a='First',b='Second')
    doc['rows'].append(dict(row,task='qa-other',family='year-revenue'))
    page.set_input_files('#realFile',payload(doc))
    expect(page.locator('#realChoose option')).to_have_count(2)
    for reviewer in ('X','Y'):
        page.fill('#judgeId',reviewer)
        page.select_option('#choice','b')
        page.click('#judge')
    assert '100.0%' in page.locator('#quality').inner_text()
    assert page.locator('#quality b').last.text_content()=='0'
    page.select_option('#realChoose',index=1)
    page.wait_for_selector('#isolated')
    assert not page.locator('#judge').count()
    page.click('#forgetReal')
    assert page.locator('#quality b').first.text_content()=='0'
    shot('real-cleared')
    print('PASS',width,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--archive',type=Path)
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    with StudioServer(('127.0.0.1',0),Handler) as server:
        server.data=args.output
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with sync_playwright() as tool:
                browser=tool.chromium.launch(channel='msedge',headless=True)
                for width,locale in [(1366,'zh-CN'),(390,'en-US'),(320,'zh-CN'),(998,'zh-CN')]:
                    page=browser.new_page(locale=locale,viewport=dict(width=width,height=768 if width==1366 else 850))
                    try:
                        check(page,'http://127.0.0.1:'+str(server.server_port),args.output,width,locale,args.archive)
                    finally:
                        page.close()
                browser.close()
        finally:
            server.shutdown()
            thread.join()
