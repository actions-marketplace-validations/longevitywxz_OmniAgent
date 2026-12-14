"""Run the recurring-report journey against a temporary Studio with synthetic inputs."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import sys
from docx import Document
from playwright.sync_api import sync_playwright, expect

url=sys.argv[1]
out=Path(sys.argv[2])
out.mkdir(parents=True)
errors=[]


def sheet(*rows):
    raw='地区,季度,销售额,单位\n'+'\n'.join(f'{r},一季度,{v},万元' for r,v in rows)
    return dict(name='period.csv',mimeType='text/csv',buffer=raw.encode())


def draft(lines):
    doc=Document()
    for r,v,i in lines:
        doc.add_paragraph().add_run(f'{r}一季度销售额为{v}万元[R{i}]。').bold=True
    buf=BytesIO()
    doc.save(buf)
    return dict(name='report.docx',mimeType='application/octet-stream',buffer=buf.getvalue())


with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge')
    page=browser.new_page(viewport={'width':1366,'height':768},locale='zh-CN',accept_downloads=True)
    page.set_default_timeout(6400)
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    q=page.locator

    def ready():
        page.wait_for_selector('body:not([inert])')
        assert not errors,errors
        assert not q('#live.bad:visible').count(),q('#live').inner_text()

    def click(prefix):
        q(f'[data-act^="{prefix}"]:visible').first.click()
        ready()

    def snap(name):
        page.screenshot(path=out/(name+'.png'))

    def get(action,file):
        with page.expect_download() as ev:click(action)
        b=ev.value.path().read_bytes()
        (out/file).write_bytes(b)
        return b

    def reopen():
        page.goto(url+'#history')
        page.reload(wait_until='networkidle')
        click('open:')
        expect(q('#results')).to_be_visible()

    def begin(source,name):
        click('periodNew:')
        q('#periodName').fill(name)
        q('#periodFile').set_input_files(source)

    try:
        page.goto(url+'#check',wait_until='networkidle')
        q('#pick').set_input_files(sheet(('华东','120'),('华南','80')))
        expect(q('#source')).to_be_visible()
        q('#word').set_input_files(draft([('华东','120',1),('华南','80',2)]))
        ready()
        click('check')
        expect(q('.summaryline')).to_contain_text('待处理 0')
        click('periodTime')
        expect(q('[data-timed]').first).to_contain_text('0:')
        click('periodTime')
        begin(sheet(('华东','120'),('华南','80')),'unchanged')
        click('periodRun')
        expect(q('#periodError')).to_contain_text('未变')
        click('cancel')
        begin(sheet(('华东','120'),('华南','85')),'月报二')
        q('#periodDoc').set_input_files(draft([('华南','80',2),('华东','120',1)]))
        q('#periodText').fill('duplicate input')
        click('periodRun')
        expect(q('#periodError')).to_contain_text('只能选择')
        q('#periodText').fill('')
        click('periodRun')
        expect(q('#results h1')).to_have_text('月报二')
        expect(q('#review')).to_contain_text('85')
        q('.impact summary').first.click()
        expect(q('.impact table tr')).to_have_count(2)
        row=q('.impact table tr').nth(1)
        for k in (1,2):expect(row.locator('td').nth(k)).to_contain_text('华南')
        click('advance')
        reopen()
        expect(q('.summaryline')).to_contain_text('待处理 0')
        begin(sheet(('华南','90'),('华东','120')),'月报三')
        snap('form')
        click('periodRun')
        expect(q('#results h1')).to_have_text('月报三')
        expect(q('.summaryline')).to_contain_text('待处理 2')
        z=ZipFile(BytesIO(get('bundle','before.zip')))
        doc=Document(BytesIO(z.read('原始报告.docx')))
        assert '华南一季度销售额为85' in doc.paragraphs[0].text
        assert doc.paragraphs[0].runs[0].bold
        reopen()
        click('periodPanel:')
        expect(q('.period-item')).to_have_count(3)
        snap('chain')
        r=json.loads(get('periodExport','cycles.json'))
        assert len(r['periods'])==3
        assert r['periods'][0]['checked_ms']>0 and r['periods'][1]['checked_ms'] is None
        assert [i['affected'] for i in r['periods']]==[None,1,2]
        assert '华南' not in json.dumps(r,ensure_ascii=False)
        assert all(r['periods'][i]['source_sha']==r['periods'][i+1]['previous_source_sha'] for i in [0,1])
        click('cancel')
        begin(sheet(('华南','90'),('华东','120')),'月报四')
        q('#periodText').fill('华南一季度销售额为90万元[R1]。')
        click('periodRun')
        q('.impact summary').first.click()
        expect(q('.impact')).to_contain_text('上期有，本期未列')
        expect(q('#results')).to_contain_text('请确认本期范围')
        expect(q('[data-act="bundle"]')).to_contain_text('待复核稿')
        zip4=ZipFile(BytesIO(get('bundle','omitted.zip')))
        meta=json.loads(zip4.read('核验结果.json'))['metadata']
        assert meta['scopeGap']['claims']==1 and not meta['complete']
        snap('omitted')
        click('filter')
        click('periodScope:')
        expect(q('#modal')).to_contain_text('华东一季度销售额')
        click('cancel')
        page.goto(url+'#issues')
        expect(q('#view')).to_contain_text('范围变化 · 1')
        click('periodScope:')
        expect(q('#modal')).to_contain_text('华东一季度销售额')
        snap('gap-review')
        click('cancel')
        reopen()
        for width in (390,320):
            page.set_viewport_size(dict(width=width,height=840))
            click('periodPanel:')
            expect(q('.period-item')).to_have_count(4)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert q('#modal').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
            snap('cycles-'+str(width))
            click('cancel')
        print('PASS paired Word, reorder, restart, carry, missing claim, opt-in timing, local summary, mobile')
    except BaseException:
        print(errors, q('body').inner_text()[-520:])
        snap('failed')
        raise
    finally:
        browser.close()
