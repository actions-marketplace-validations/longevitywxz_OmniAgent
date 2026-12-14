"""Optional Edge regression smoke. Local Studio, generated data, ephemeral port."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio.__main__ import StudioServer,Handler


def save(page,selector,file):
    with page.expect_download() as event:
        page.click(selector)
    event.value.save_as(file)
    data=file.read_text('utf8')
    assert 'PRIVATE' not in data and 'private' not in data.lower()
    return json.loads(data) if file.suffix=='.json' else data


def smoke(page,base,out,locale,width):
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda msg:print(msg.type,msg.text[:110]) if msg.type=='error' else None)
    page.set_default_timeout(4500)
    page.goto(base+'/console',wait_until='networkidle')
    page.wait_for_selector('#makeRegression')
    expect(page.locator('#runStates')).to_contain_text('成功' if locale=='zh-CN' else 'Completed')
    print('render',locale,width,page.locator('#runStates').inner_text(),flush=True)
    def snap(group):
        over=page.evaluate('document.documentElement.scrollWidth-window.innerWidth')
        page.screenshot(path=out/f'{group}-{width}-{locale}.png')
        assert over<=1,(group,over)
        assert not errors,errors
    def route(key):
        page.evaluate('(key)=>{location.hash=key}',key)
        page.wait_for_selector('#'+key)
    snap('play')
    for mode in ('log','review','block'):
        page.click('[data-mode='+mode+']')
        print(mode,page.locator('#hostRoute').inner_text())
    page.select_option('#purpose','feedback')
    page.fill('#task','PRIVATE-task')
    for field in ['src','policy','draft','final']:
        value=page.input_value('#'+field).replace('Model A','PRIVATE-company').replace('91','798233.44')
        page.fill('#'+field,value)
    page.click('#start')
    page.click('#makeRegression')
    page.click('#runAssertions')
    page.wait_for_selector('.lab-steps .good')
    assert page.locator('.lab-steps .good').count()==3
    snap('regression')
    if width==1440:
        bundle=save(page,'#saveRegression',out/'regression.json')
        assert '798233' not in json.dumps(bundle)
        save(page,'#savePython',out/'test_fixture.py')
        subprocess.run([sys.executable,'-B','-c',
                       "import runpy; runpy.run_path("+repr(str(out/'test_fixture.py'))+")"],
                       cwd=ROOT,check=True)
        page.set_input_files('#regFile',out/'regression.json')
        page.click('#runAssertions')
        page.wait_for_selector('.lab-steps .good')
        bundle['unexpected']='PRIVATE'
        page.set_input_files('#regFile',dict(name='bad.json',mimeType='application/json',
                              buffer=json.dumps(bundle).encode()))
        expect(page.locator('#assertStatus')).to_contain_text('拒绝')
    route('play')
    page.click('#correct')
    page.wait_for_selector('#result .ok')
    route('feedback')
    assert page.is_disabled('#confirmFeedback')
    page.check('#reviewConsent')
    page.click('#confirmFeedback')
    page.select_option('#feedbackChoice',index=1)
    page.check('#reviewConsent')
    page.click('#confirmFeedback')
    expect(page.locator('#exportPairs')).to_be_enabled()
    snap('feedback')
    traces=save(page,'#exportTraces',out/f'traces-{width}.json')
    pairs=save(page,'#exportPairs',out/f'pairs-{width}.json')
    assert len(traces['rows'])==2 and len(pairs['rows'])==1
    assert '798233' not in json.dumps([pairs,traces])
    route('metrics')
    page.locator('#evalReset').evaluate("button=>button.parentElement.open=true")
    page.click('#evalReset')
    page.select_option('#compareSystem',index=2)
    page.click('[data-drill="3"]')
    assert 'RUN_ERROR' in page.locator('#failureDetail').inner_text()
    snap('evaluation')
    sample=save(page,'#evalTemplate',out/f'evaluation-{width}.json')
    page.set_input_files('#evalFile',out/f'evaluation-{width}.json')
    expect(page.locator('#evalLab .tier')).to_contain_text('导入' if locale=='zh-CN' else 'import')
    page.set_input_files('#evalFile',out/f'traces-{width}.json')
    expect(page.locator('#evalError')).not_to_be_empty()
    sample['rows'][0]['purpose']='feedback'
    page.set_input_files('#evalFile',dict(name='mix.json',mimeType='application/json',buffer=json.dumps(sample).encode()))
    page.wait_for_load_state('networkidle')
    route('play')
    page.select_option('#purpose','evaluation')
    page.click('#start')
    page.wait_for_selector('#result .ok')
    route('feedback')
    page.wait_for_selector('#ineligible')
    assert page.is_disabled('#confirmFeedback')
    page.click('#language')
    assert page.is_disabled('#confirmFeedback')
    assert not errors,errors
    print('PASS',width,locale,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    with StudioServer(('127.0.0.1',0),Handler) as server:
        server.data=args.output
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with sync_playwright() as tool:
                browser=tool.chromium.launch(channel='msedge',headless=True)
                for locale,width in [('zh-CN',1440),('en-US',390),('zh-CN',320)]:
                    page=browser.new_page(locale=locale,viewport=dict(width=width,height=900))
                    try:
                        smoke(page,'http://127.0.0.1:'+str(server.server_port),args.output,locale,width)
                    finally:
                        page.close()
                browser.close()
        finally:
            server.shutdown()
            thread.join()
