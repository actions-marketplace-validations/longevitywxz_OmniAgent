"""Browser regression for the local and the fully inlined Pages demo."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright,expect

docs=Path(__file__).resolve().parents[1]/'docs'
out=Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True,parents=True)
html=(docs/'index.html').read_text('utf8')
for file in ('oa-browser.js','local-csv.js'):
    html=html.replace(f'<script src="{file}"></script>','<script>'+(docs/file).read_text('utf8')+'</script>')
offline=out/'offline.html'
offline.write_text(html,'utf8')

with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for locale,width in [('zh-CN',390),('en-US',320),('zh-CN',1366),('en-US',1366)]:
        page=browser.new_page(locale=locale,viewport={'width':width,'height':844 if width<600 else 768})
        page.set_default_timeout(3000)
        errors=[]
        network=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:network.append(r.url) if not r.url.startswith('file:') else None)
        q=page.locator
        try:
            page.goto((offline if width<600 else docs/'index.html').as_uri(),wait_until='networkidle')
            assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
            if width==1366:assert q('#acceptSale').bounding_box()['y']<726
            page.screenshot(path=out/f'{locale}-{width}.png')
            q('#trySale').click()
            q('#acceptSale').click()
            expect(q('#whySale')).to_contain_text('C3')
            q('#undoSale').click()
            expect(q('#salesText')).to_contain_text('R3')
            q('#checkSale').click()
            expect(q('#salesText')).to_contain_text('R1')
            expect(q('#salesText')).to_contain_text('80')
            q('#acceptSale').click()
            with page.expect_download() as event:q('#saveSale').click()
            assert 'R1' in event.value.path().read_text('utf8')
            q('#editSale').click()
            q('#salesText textarea').nth(0).fill('华东一季度销售额为137万元[R1]。')
            q('#editSale').click()
            expect(q('#changeSale')).to_contain_text('137')
            q('#test').click();q('#test').click();expect(q('#result')).to_have_class('output pass')
            q('#load').click();q('#fix').click();expect(q('#counts')).to_contain_text('3')
            page.locator('a[href="#local"]').first.click()
            expect(q('#demo')).to_be_hidden()
            with page.expect_download() as event:q('#csv-sourcetemplate').click()
            assert '120' in event.value.path().read_text('utf-8-sig')
            def paste(k,text):
                q('#csv-'+k+'text').fill(text)
                q('#csv-'+k+'paste').click()
            paste('source','地区,季度,销售额,单位\n华东,一季度,120,万元\n华南,一季度,80,万元\n华东,二季度,120,万元')
            partial='地区,季度,Revenue,单位,引用\n华东,一季度,120,万元,R1'
            paste('claims',partial)
            result=q('#csv-result')
            q('#csv-run').click();expect(result).to_contain_text('1/3')
            expect(result).to_contain_text('1/1');expect(result).to_contain_text('华南 · 一季度')
            q('#csv-all').check();q('#csv-run').click()
            expect(result).to_contain_text('MISSING_ITEM')
            page.screenshot(path=out/f'{locale}-{width}-partial.png',full_page=True)
            q('#csv-all').uncheck()
            text=partial.replace('Revenue','营收').replace('R1','R3')+'\n华南,一季度,90,万元,R2\n华东,二季度,120,万元,R3'
            q('#csv-claims').set_input_files(dict(name='demo.csv',mimeType='text/csv',buffer=text.encode()))
            q('#csv-run').click();expect(result).to_contain_text('CITATION_KEY_MISMATCH')
            expect(result).to_contain_text('VALUE_MISMATCH')
            assert 'R3 → R3' not in result.inner_text()
            assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
            assert result.evaluate('e=>e.scrollWidth<=e.clientWidth')
            page.screenshot(path=out/f'{locale}-{width}-csv.png',full_page=True)
            q('#lang').click();expect(result).to_contain_text('1/3')
            paste('claims','地区,季度,Revenue,单位,引用,营收\n华东,一季度,120,万元,R1,100')
            assert q('#csv-map2').input_value()==''
            q('#csv-map2').select_option('2')
            q('#csv-run').click();expect(result).to_contain_text('1/1')
            assert not network and not errors,(network,errors)
            print('PASS',locale,width,flush=True)
        except Exception:
            print(errors,network,flush=True)
            page.screenshot(path=out/'failure.png',full_page=True)
            raise
        finally:page.close()
    browser.close()
