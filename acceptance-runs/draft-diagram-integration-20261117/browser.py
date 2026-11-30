"""Desktop UI renders persisted synthetic figures served by a real session-scoped API."""
import asyncio,json
from pathlib import Path
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
CHROME='/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'
async def main():
    f=json.loads((HERE/'fixture.json').read_text());sid=f['sid'];errors=[];requests=[]
    for item in f['snapshot']['files']:
        item['download_url']='http://127.0.0.1:8017'+item['download_url']
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=CHROME,headless=True)
        page=await browser.new_page(viewport={'width':1440,'height':1000})
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:requests.append(r.method) if '/v1/' in r.url else None)
        async def route(r):
            req=r.request
            if req.method not in ('GET','HEAD','OPTIONS'):
                await r.abort();raise AssertionError('no business mutation expected')
            if '/draft-diagrams/' in req.url:return await r.continue_()
            if req.url.endswith('/sessions/'+sid+'/paper'):return await r.fulfill(json=f['paper'])
            if req.url.endswith('/sessions/'+sid):return await r.fulfill(json=f['snapshot'])
            if req.url.endswith('/sessions'):return await r.fulfill(json={'items':[]})
            await r.continue_()
        await page.route('**/v1/**',route)
        for attempt in range(2):
            await page.goto('http://localhost:3000/?session='+sid,wait_until='networkidle')
            await page.get_by_text('编辑',exact=True).first.click()
            img=page.locator('img[src*="draft-diagrams"]').first
            await img.wait_for()
            await img.scroll_into_view_if_needed()
            assert await page.get_by_text('q3_fig',exact=True).count()==0
            await page.get_by_role('button',name='图片内容',exact=True).click()
            assert await page.get_by_role('button',name='图片内容',exact=True).get_attribute('aria-pressed')=='true'
            await page.wait_for_function('Array.from(document.images).some(i=>i.src.includes("draft-diagrams")&&i.complete&&i.naturalWidth===320)')
            await page.screenshot(path=str(HERE/f'desktop-{attempt}.png'))
            assert await img.evaluate('(i)=>i.naturalWidth')==320
        assert not errors,errors
        assert not any(m=='POST' for m in requests)
        (HERE/'browser.json').write_text(json.dumps({'viewport':[1440,1000],'role':'teacher','fixture':'isolated persisted paper, real image HTTP','refresh_image_loaded':True,'image_width':320,'page_errors':errors,'posts':0},indent=2))
        await browser.close()
asyncio.run(main())
