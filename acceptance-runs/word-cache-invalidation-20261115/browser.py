"""Real UI: old release regenerates once, refresh/current release reuse, both widths/roles."""
import asyncio
import json
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
SID = '4058bcab-da02-5c69-81f9-35cd8015309c'
API = 'http://127.0.0.1:8000/v1/workbench/sessions/' + SID + '/paper'
CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')


def job():
    return json.load(urlopen(API))['layout']['job']


async def open_dialog(page):
    await page.goto('http://localhost:3000/?session=' + SID, wait_until='networkidle')
    await page.get_by_text('编辑', exact=True).first.click()
    await page.get_by_role('button', name='打印预览', exact=True).click()
    await page.get_by_role('button', name='Word 预览').wait_for()


async def main():
    old = job()
    assert old['renderer_current'] is False, 'API must reject old release after reload'
    rows = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True)
        for width, height in [(1440, 900), (390, 844)]:
            ctx = await browser.new_context(viewport={'width': width, 'height': height}, accept_downloads=True)
            page = await ctx.new_page()
            posts, errors = [], []
            page.on('request', lambda r: posts.append({'method': r.method, 'url': r.url})
                    if r.method == 'POST' else None)
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
            await open_dialog(page)
            for attempt in range(2):
                start = len(posts)
                async with page.expect_download(timeout=120000) as info:
                    await page.get_by_role('button', name='Word 预览').click()
                download = await info.value
                path = HERE / f'{width}-{attempt}.docx'
                await download.save_as(str(path))
                latest = job()
                current_posts = posts[start:]
                expected_posts = 1 if width == 1440 and attempt == 0 else 0
                assert len(current_posts) == expected_posts, current_posts
                if current_posts:
                    assert current_posts[0]['url'].endswith('/layout-jobs')
                assert latest['job_id'] != old['job_id'] and latest['renderer_current']
                assert sha256(path.read_bytes()).hexdigest() == latest['candidate_sha256']
                overflow = await page.evaluate('document.documentElement.scrollWidth-innerWidth')
                assert overflow == 0
                rows.append({'width': width, 'attempt': attempt, 'posts': len(current_posts),
                             'job_id': latest['job_id'], 'sha256': latest['candidate_sha256'],
                             'renderer_current': latest['renderer_current'], 'overflow': overflow})
                await page.screenshot(path=str(HERE / f'{width}-{attempt}.png'))
                if attempt == 0:
                    await open_dialog(page)
            await page.keyboard.press('Escape')
            await page.get_by_label('当前角色视图').select_option('reviewer')
            await page.get_by_role('button', name='打印预览', exact=True).click()
            assert await page.get_by_role('button', name='Word 预览').is_disabled()
            assert '只读' in await page.locator('dialog[open]').inner_text()
            await page.screenshot(path=str(HERE / f'{width}-readonly.png'))
            assert errors == [], errors
            rows.append({'width': width, 'readonly_disabled': True, 'console_errors': errors})
            await ctx.close()
        await browser.close()
    (HERE / 'browser.json').write_text(json.dumps({'old_job': old['job_id'], 'results': rows}, ensure_ascii=False, indent=2))
    print(json.dumps(rows, ensure_ascii=False))


asyncio.run(main())
