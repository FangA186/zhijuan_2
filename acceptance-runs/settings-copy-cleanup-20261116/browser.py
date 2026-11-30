"""Real settings UI, local edits only; no save, upload, generation or model requests."""
import asyncio,json,re
from pathlib import Path
from urllib.request import urlopen
from playwright.async_api import async_playwright, expect
HERE=Path(__file__).parent
SID='e5b9cb5e-6ab3-537c-b2ca-8ee6a4c01e4c'
URL='http://localhost:3000/?session='+SID
API='http://127.0.0.1:8000/v1/workbench/sessions/'+SID
CHROME='/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'
BAD=['仅提供试卷模板','资料未说明','查看来源','模板与版式说明','上传不调用','还需完成','未提供／待确认','按A4宽度','设置用于下一次出题']
async def main():
 before=json.load(urlopen(API));rows=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=CHROME,headless=True)
  for w,h in [(1440,1000),(390,844)]:
   context=await browser.new_context(viewport={'width':w,'height':h})
   page=await context.new_page();posts=[];errors=[]
   page.on('request',lambda r: posts.append(r.url) if r.method=='POST' else None)
   page.on('pageerror',lambda e:errors.append(str(e)))
   await page.goto(URL,wait_until='networkidle')
   await page.get_by_role('button',name=re.compile('考试设置')).first.click()
   await page.get_by_label('参考卷用途',exact=True).wait_for()
   await page.wait_for_timeout(350)
   stage=page.locator('.six-stage').filter(has=page.get_by_role('heading',name='考试设置',exact=True))
   text=await stage.inner_text()
   assert not any(s in text for s in BAD),text
   save=page.get_by_role('button',name='保存并继续 →',exact=True)
   assert await save.is_disabled()
   await page.screenshot(path=str(HERE/f'{w}-initial.png'),full_page=True)
   await page.get_by_label('目标地区省份',exact=True).select_option(label='福建省')
   await page.get_by_label('目标地区城市',exact=True).select_option(label='泉州市')
   await page.get_by_label('试卷难度',exact=True).select_option(label='困难')
   await page.get_by_label('参考卷用途',exact=True).select_option('strict')
   await page.get_by_label('作答方式',exact=True).select_option('separate')
   await expect(save).to_be_enabled(timeout=5000)
   await page.get_by_label('作答方式',exact=True).select_option('combined')
   check=page.get_by_role('checkbox',name=re.compile('题卡合一参考卷'))
   await check.check()
   await expect(save).to_be_enabled(timeout=5000)
   combined_text=await stage.inner_text()
   assert not any(s in combined_text for s in BAD)
   await page.get_by_label('作答方式',exact=True).select_option('separate')
   assert await page.get_by_label('上传答题卡模板',exact=True).count()==1
   await page.reload(wait_until='networkidle')
   await page.get_by_role('button',name=re.compile('考试设置')).first.click()
   await page.get_by_label('参考卷用途',exact=True).wait_for()
   await page.wait_for_timeout(350)
   assert await page.get_by_label('参考卷用途',exact=True).input_value()=='strict'
   await page.screenshot(path=str(HERE/f'{w}-edited.png'),full_page=True)
   overflow=await page.evaluate('document.documentElement.scrollWidth-innerWidth')
   assert overflow==0 and not posts and not errors
   rows.append({'width':w,'required_gate':True,'options_operable':True,'unsaved_refresh':True,'overflow':overflow,'posts':posts,'page_errors':errors})
   await context.close()
  await browser.close()
 after=json.load(urlopen(API))
 for key in ['version','spec','curriculum_selection','material_understanding','files']:
  assert before.get(key)==after.get(key),key
 (HERE/'browser.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));print(json.dumps(rows))
asyncio.run(main())
