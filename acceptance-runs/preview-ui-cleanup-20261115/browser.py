"""Verify simplified real UI; controlled GET replay only for restored failure display."""
import asyncio
import json
from pathlib import Path
from urllib.request import urlopen
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
SID = '4058bcab-da02-5c69-81f9-35cd8015309c'
URL = 'http://localhost:3000/?session=' + SID
API = 'http://127.0.0.1:8000/v1/workbench/sessions/' + SID + '/paper'
CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
FORBIDDEN = ['Word-only', 'WPS', '本轮', '原位换题', '未做 PDF', '复核用量']


async def open_preview(page):
    await page.goto(URL, wait_until='networkidle')
    await page.get_by_text('编辑', exact=True).first.click()
    assert await page.get_by_role('button', name='卷头署名', exact=True).count() == 0
    await page.get_by_role('button', name='打印预览', exact=True).click()
    await page.get_by_role('button', name='Word 预览').wait_for()
    await page.wait_for_timeout(400)  # Wait for the existing dialog entrance animation.


async def main():
    before = json.load(urlopen(API))
    rows = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True)
        for width, height in [(1440,900),(390,844)]:
            ctx = await browser.new_context(viewport={'width':width,'height':height},accept_downloads=True)
            page = await ctx.new_page()
            errors, posts = [], []
            page.on('console',lambda m: errors.append(m.text) if m.type=='error' else None)
            page.on('request',lambda r: posts.append(r.url) if r.method=='POST' else None)
            await open_preview(page)
            dialog = page.locator('dialog[open]')
            text = await dialog.inner_text()
            assert not any(value in text for value in FORBIDDEN),text
            assert await page.get_by_role('button',name='PDF 预览').is_disabled()
            assert '暂不可用' in text
            await page.screenshot(path=str(HERE/f'{width}-preview.png'))
            async with page.expect_download() as info:
                await page.get_by_role('button',name='Word 预览').click()
            download = await info.value
            await download.save_as(str(HERE/f'{width}.docx'))
            await page.get_by_text('已发起下载。',exact=True).wait_for()
            await open_preview(page)
            assert '已发起下载。' not in await dialog.inner_text()
            # Concurrent workspace change removed the role switch; do not restore it.
            assert not errors,errors
            assert not posts,posts
            rows.append({'width':width,'initial_text':text,'download':True,'refresh':True,
                         'role_scope':'teacher; role switch concurrently removed','console_errors':errors,'posts':posts,
                         'overflow':await page.evaluate('document.documentElement.scrollWidth-innerWidth')})
            await ctx.close()
        ctx = await browser.new_context(viewport={'width':390,'height':844})
        page = await ctx.new_page()
        async def failed(route):
            response = await route.fetch()
            data = await response.json()
            data['layout']['job'].update(status='FAILED',error='文件生成失败，请重新尝试。')
            await route.fulfill(response=response,json=data)
        await page.route('**/sessions/'+SID+'/paper',failed)
        await open_preview(page)
        assert '文件生成失败' in await page.get_by_role('alert').inner_text()
        await page.screenshot(path=str(HERE/'failure-replay.png'))
        rows.append({'failure_replay':'GET response only; real error remains visible'})
        await browser.close()
    after = json.load(urlopen(API))
    assert before['spec'].get('paper_header') == after['spec'].get('paper_header')
    assert before['content'] == after['content']
    (HERE/'browser.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print(json.dumps(rows,ensure_ascii=False))


asyncio.run(main())
