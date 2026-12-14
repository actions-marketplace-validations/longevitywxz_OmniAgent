"""Acceptance checks against a local Studio process with synthetic files."""
import io,sys,json,zipfile,tempfile
from pathlib import Path
from docx import Document
from openpyxl import Workbook
from playwright.sync_api import sync_playwright,expect
url=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:18771/'
out=Path(sys.argv[2]) if len(sys.argv)>2 else Path(tempfile.mkdtemp())
out.mkdir(exist_ok=True,parents=True)
errors=[]
def file(name,content):
 return dict(name=name,mimeType='application/octet-stream',buffer=content if type(content)==bytes else content.encode())
csv='地区,季度,销售额,单位\n华东,一季度,120,万元\n华南,一季度,80,万元\n'
multi='地区,季度,销售额,利润,单位\n华东,一季度,120,25,万元\n华南,一季度,80,12,万元\n'
natural='一季度，华东销售额达到120万元，华南为90万元。整体表现良好。'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge')
 def start(locale='zh-CN',w=1430):
  global p,q
  p=b.new_page(locale=locale,viewport={'width':w,'height':888},accept_downloads=True)
  p.on('pageerror',lambda err:errors.append(str(err)))
  p.set_default_timeout(4400)
  p.goto(url,wait_until='networkidle')
  q=p.locator
 def button(name):return q('[data-act="'+name+'"]').first
 def ready():
  q("body:not([inert])").wait_for(state="attached")
  if q('#live.bad:visible').count():raise AssertionError(q('#live').inner_text())
  assert not errors,errors
 def click(name):button(name).click();ready()
 def snap(name):
  p.screenshot(path=out/(name+'.png'),animations='disabled')
 def add(f,text=None):
  q('#pick').set_input_files(f);p.wait_for_url('**/#check');expect(q('#source')).to_be_visible()
  if text:q('#text').fill(text)
  click('check');expect(q('#results')).to_be_visible()
 def nav(name):
  p.goto(url+'#'+name)
  expect(q('#head b')).to_have_text({'home':'工作台','updates':'定期检查','internal':'内部一致性','history':'我的项目','issues':'问题中心','evidence':'证据库','reports':'报告中心'}[name])
 def save(fmt):
  q('#format').select_option(fmt)
  with p.expect_download() as ev:click('bundle')
  data=ev.value.path().read_bytes()
  (out/ev.value.suggested_filename).write_bytes(data)
  return data
 try:
  start()
  snap('home')
  click('tour')
  for _ in range(3):click('tourNext')
  expect(q('#results')).to_contain_text('引用条件错误')
  click('advance');expect(q('#review')).to_contain_text('数值错误')
  click('accept');expect(q('#results')).to_contain_text('2 项已核验')
  expect(q('.tour')).to_contain_text('第一次核验完成')
  expect(q('.summaryline')).to_contain_text('待处理 1')
  with p.expect_download() as ev:click('focusList')
  checklist=json.loads(ev.value.path().read_bytes())
  assert checklist['pending']==len(checklist['uncovered'])==1 and checklist['pending_entries']==0
  for name in ('home','history'):
   nav(name)
   entry=q('[data-act^="open:"]').first
   expect(entry).to_contain_text('待处理 1')
   expect(entry).to_contain_text('其中未覆盖 1')
  entry.click();ready();expect(q('#gapWho')).to_be_visible()
  print('tour PASS',flush=True)
  click('new');nav('home');click('tour')
  for _ in range(3):click('tourNext')
  click('accept');expect(q('#review')).to_contain_text('数值错误')
  click('accept');expect(q('.tour')).to_contain_text('第一次核验完成')
  print('tour with default accept twice PASS',flush=True)
  click('new');add(file('销售.csv',csv),natural)
  expect(q('#results')).to_contain_text('缺少引用')
  expect(q('#results')).to_contain_text('数值错误')
  assert '缺少条件' not in q('#results').inner_text()
  click('item:1');expect(q('#review')).to_contain_text('80')
  snap('sales')
  click('inheritOff');expect(q('#results')).to_contain_text('缺少条件');click('inheritAll')
  click('batchEdit');expect(q('[data-batch]')).to_have_count(2);click('applyBatch')
  expect(q('.report')).to_contain_text('80万元')
  click('undo');expect(q('.report')).to_contain_text('90万元')
  print('quarter and undo PASS',flush=True)
  click('new')
  doc=Document();doc.add_paragraph('华东一季度销售额为120万元。华东一季度利润为26万元。');buf=io.BytesIO();doc.save(buf)
  xls=Workbook();xls.active.title='备用';xls.active.append(['其他','数量']);xls.active.append(['x',4])
  sh=xls.create_sheet('一季度')
  for row in multi.splitlines():sh.append(row.split(','))
  buf2=io.BytesIO();xls.save(buf2)
  add([file('销售.xlsx',buf2.getvalue()),file('报告.docx',buf.getvalue())])
  expect(q('#review')).to_contain_text('销售额')
  click('item:1');expect(q('#review')).to_contain_text('利润');expect(q('#review')).to_contain_text('25')
  expect(q('#facts')).to_contain_text('D2')
  snap('profit');click('batchEdit');click('applyBatch')
  expect(q('.report')).to_contain_text('25万元')
  print('xlsx/docx multi PASS',flush=True)
  for fmt in ['docx','tracked','xlsx','zip','pdf','json']:
   data=save(fmt)
   if fmt=='pdf':assert data.startswith(b'%PDF')
   elif fmt=='json':assert json.loads(data)['entries'][1]['metric']=='利润'
   else:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
     assert z.testzip() is None
     if fmt=='tracked':assert b'w:ins' in z.read('word/document.xml')
     if fmt=='zip':assert z.read('原始报告.docx')==buf.getvalue()
   print('download',fmt,len(data),flush=True)
  click('new');add(file('sales.csv',csv),'华南一季度销售额为80万元 [R2]。')
  q('#replaceSource').count()
  with p.expect_file_chooser() as fc: click(q('[data-act^="update:"]').first.get_attribute('data-act'))
  fc.value.set_files(file('new.csv',csv.replace('80','85')))
  expect(q('#results')).to_contain_text('原表已更新')
  expect(q('#review')).to_contain_text('85')
  for action,amount,status in [('advance','85','已核验'),('undo','80','数值错误')]:
   click(action);click('deliveryPreview')
   q('#modal details summary').first.click()
   changed=q('#modal table tr').nth(1)
   expect(changed.locator('td').nth(2)).to_contain_text(amount+'万元')
   expect(changed.locator('td').nth(3)).to_contain_text(status)
   click('cancel')
  print('updated preview and undo PASS',flush=True)
  nav('issues');expect(q('#view')).to_contain_text('数值错误')
  nav('history');click('versions');expect(q('#versionDiff')).to_contain_text('85')
  nav('reports');expect(q('#view')).to_contain_text('tracked')
  nav('evidence');expect(q('#view')).to_contain_text('new.csv')
  nav('home');expect(q('#view')).to_contain_text('欢迎回来')
  print('update, compare, reports PASS',flush=True)
  nav('internal');click('insideDemo');click('insideCheck')
  expect(q('#insideResult')).to_contain_text('内部不一致')
  click('new');add(file('年度.csv','年份,收入,单位\n2024,100,万元\n2025,120,万元'),'2025年收入达到120万元，同比增长30%。')
  expect(q('#review')).to_contain_text('计算或方向不符')
  expect(q('#results')).not_to_contain_text('单位错误')
  expect(q('#results')).to_contain_text('20')
  print('consistency & growth PASS',flush=True)
  for locale in ['zh-CN','en-US']:
   start(locale,390)
   for key in ['home','templates','settings','internal','updates','help','history','tools','issues','reports','evidence']:
    p.goto(url+'#'+key);q('#rail a[href="#'+key+'"].active').wait_for(state="attached")
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (locale,key)
   p.goto(url+'#templates')
   click('try:1');expect(q('#results')).to_be_visible()
   assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"),(locale,'results')
   snap(locale);ready()
  print('mobile zh/en PASS',flush=True)
 except BaseException:
  print('errors',errors, q('body').inner_text()[:1260],flush=True)
  snap('failed')
  raise
 finally:b.close()
