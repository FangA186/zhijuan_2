"""GET-only error replay verifies the known auth message; no retry/generation."""
import asyncio,json,re
from pathlib import Path
from playwright.async_api import async_playwright
HERE=Path(__file__).parent
SID='e5b9cb5e-6ab3-537c-b2ca-8ee6a4c01e4c'
CHROME='/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'
MESSAGE='模型服务认证失败，请检查服务端模型配置；已有内容和材料保留。'
async def main():
 rows=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=CHROME,headless=True)
  for w,h in [(1440,900),(390,844)]:
   page=await browser.new_page(viewport={'width':w,'height':h})
   posts=[];errors=[]
   page.on('request',lambda r:posts.append(r.url) if r.method=='POST' else None)
   page.on('pageerror',lambda e:errors.append(str(e)))
   async def replay(route):
    res=await route.fetch();data=await res.json()
    data['task']['error']=MESSAGE
    data['task']['public_error'].update(code='DSH_PROVIDER_AUTH_FAILED',message=MESSAGE)
    if data.get('material_understanding'):
     data['material_understanding']['error']=data['task']['public_error']
    await route.fulfill(response=res,json=data)
   await page.route('**/sessions/'+SID,replay)
   await page.goto('http://localhost:3000/?session='+SID,wait_until='networkidle')
   await page.get_by_role('button', name=re.compile('教材与要求')).first.click()
   await page.locator('p:visible').filter(has_text=MESSAGE).first.wait_for()
   await page.locator('p:visible').filter(has_text=MESSAGE).first.scroll_into_view_if_needed()
   await page.screenshot(path=str(HERE/f'error-{w}.png'))
   assert not posts and not errors
   rows.append({'width':w,'message_visible':True,'posts':posts,'page_errors':errors,'mode':'GET response replay'})
   await page.close()
  await browser.close()
 (HERE/'browser.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
 print(json.dumps(rows,ensure_ascii=False))
asyncio.run(main())
