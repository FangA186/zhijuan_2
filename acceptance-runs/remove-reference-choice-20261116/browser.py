"""Real UI and intercepted save payload; never save user settings or call models."""
import asyncio,json,re
from pathlib import Path
from urllib.request import urlopen
from playwright.async_api import async_playwright,expect
HERE=Path(__file__).parent
SID='e5b9cb5e-6ab3-537c-b2ca-8ee6a4c01e4c'
API='http://127.0.0.1:8000/v1/workbench/sessions/'+SID
CHROME='/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'
async def main():
 before=json.load(urlopen(API));rows=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=CHROME,headless=True)
  for width,height in [(1440,1000),(390,844)]:
   ctx=await browser.new_context(viewport={'width':width,'height':height});page=await ctx.new_page()
   submitted=[];unexpected=[];errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   async def guard(route):
    request=route.request
    if request.method=='POST':
     if request.url.endswith('/preparation/settings'):
      body=request.post_data_json;submitted.append(body['values']['reference_question_policy'])
      await route.fulfill(status=422,json={'detail':'验收请求已拦截，未写入设置。'})
     else:
      unexpected.append(request.url);await route.abort()
    else:await route.continue_()
   await page.route('**/v1/**',guard)
   await page.goto('http://localhost:3000/?session='+SID,wait_until='networkidle')
   await page.get_by_role('button',name=re.compile('考试设置')).first.click()
   await page.get_by_label('试卷标题',exact=True).wait_for()
   assert await page.get_by_label('参考卷用途',exact=True).count()==0
   await page.get_by_label('目标地区省份',exact=True).select_option(label='福建省')
   await page.get_by_label('目标地区城市',exact=True).select_option(label='泉州市')
   await page.get_by_label('试卷难度',exact=True).select_option(label='困难')
   await page.get_by_label('作答方式',exact=True).select_option('separate')
   save=page.get_by_role('button',name='保存并继续 →',exact=True)
   await expect(save).to_be_enabled()
   await page.wait_for_timeout(350)
   await page.screenshot(path=str(HERE/f'{width}-ready.png'),full_page=True)
   await save.click()
   await page.get_by_role('alert').filter(has_text='验收请求已拦截').wait_for()
   assert submitted==['strict'],submitted
   await page.reload(wait_until='networkidle')
   await page.get_by_role('button',name=re.compile('考试设置')).first.click()
   await expect(page.get_by_role('button',name='保存并继续 →',exact=True)).to_be_enabled()
   assert await page.get_by_label('参考卷用途',exact=True).count()==0
   overflow=await page.evaluate('document.documentElement.scrollWidth-innerWidth')
   assert not unexpected and not errors and overflow==0
   rows.append({'width':width,'selector_absent':True,'save_enabled':True,'submitted_policy':submitted,'refresh':True,'unexpected_posts':unexpected,'page_errors':errors,'overflow':overflow})
   await ctx.close()
  await browser.close()
 after=json.load(urlopen(API))
 for key in ['version','spec','material_understanding','files']:assert before.get(key)==after.get(key)
 (HERE/'browser.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));print(json.dumps(rows))
asyncio.run(main())
