"""Desktop teacher Word preview, real local services; only non-model Word POST allowed."""
import asyncio,json
from pathlib import Path
from urllib.request import urlopen
from hashlib import sha256
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
SID='e5b9cb5e-6ab3-537c-b2ca-8ee6a4c01e4c'
URL='http://localhost:3000/?session='+SID
API='http://localhost:8000/v1/workbench/sessions/'+SID+'/paper'
CHROME='/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'
async def main():
    rows=[]; errors=[]; posts=[]; responses=[]
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=CHROME,headless=True)
        ctx=await browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True)
        async def guard(route):
            r=route.request
            if r.method not in ('GET','HEAD','OPTIONS'):
                body=r.post_data_json
                assert r.url.endswith('/layout-jobs') and body.get('output_format')=='word' and body.get('authorize_model') is False, 'unexpected mutation'
                posts.append({'url':r.url,'body':body})
            await route.continue_()
        await ctx.route('**/v1/**',guard)
        page=await ctx.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
        page.on('response',lambda r:responses.append({'url':r.url,'status':r.status}) if '/v1/' in r.url and r.status>=400 else None)
        for attempt in range(2):
            await page.goto(URL,wait_until='networkidle')
            await page.get_by_text('编辑',exact=True).first.click()
            await page.get_by_role('button',name='打印预览',exact=True).click()
            button=page.get_by_role('button',name='Word 预览')
            assert await button.is_enabled()
            start=len(posts)
            try:
                async with page.expect_download(timeout=60000) as info:
                    await button.click()
                download=await info.value
                path=HERE/f'preview-{attempt}.docx';await download.save_as(str(path))
                latest=json.load(urlopen(API))['layout']['job']
                assert latest['status']=='COMPLETED' and latest['word_only'] and latest['renderer_current']
                assert sha256(path.read_bytes()).hexdigest()==latest['candidate_sha256']
                assert len(posts)-start==(1 if attempt==0 else 0)
                rows.append({'attempt':attempt,'posts':len(posts)-start,'job_id':latest['job_id'],'status':latest['status'],'download_bytes':path.stat().st_size,'hash_match':True})
                await page.screenshot(path=str(HERE/f'desktop-{attempt}.png'))
            except Exception:
                await page.screenshot(path=str(HERE/'failure.png'))
                (HERE/'browser-failure.json').write_text(json.dumps({'posts':posts,'http_errors':responses,'errors':errors,'alerts':await page.get_by_role('alert').all_text_contents()},ensure_ascii=False,indent=2))
                raise
        assert not errors and not responses,(errors,responses)
        await browser.close()
    (HERE/'browser.json').write_text(json.dumps({'role':'teacher','viewport':[1440,1000],'results':rows,'errors':errors,'http_errors':responses,'posts':posts},ensure_ascii=False,indent=2))
    print(rows)
asyncio.run(main())
