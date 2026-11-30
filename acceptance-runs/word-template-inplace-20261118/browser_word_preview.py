"""Desktop teacher flow: open draft, click Word preview, download the template-preserving file."""
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
SID = '2e357637-4118-5615-88a9-f0777268d4d4'
HERE = Path(__file__).resolve().parent


async def main():
    errors, posts, failed = [], [], []
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True)
        context = await browser.new_context(accept_downloads=True, viewport={'width': 1440, 'height': 1000})
        page = await context.new_page()
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('request', lambda r: posts.append((r.method, r.url))
                if '/v1/' in r.url and r.method not in ('GET', 'HEAD', 'OPTIONS') else None)
        page.on('requestfailed', lambda r: failed.append(r.url) if '/v1/' in r.url else None)
        await page.goto(f'http://127.0.0.1:3000/?session={SID}', wait_until='networkidle', timeout=45000)
        await page.wait_for_timeout(1500)
        await page.get_by_text('打印预览', exact=True).click()
        await page.wait_for_timeout(800)
        async with page.expect_download(timeout=60000) as info:
            await page.get_by_text('Word 预览', exact=True).click()
        download = await info.value
        target = HERE / 'template-preview.docx'
        await download.save_as(str(target))
        await page.wait_for_timeout(800)
        status = await page.locator('[role="status"]').all_inner_texts()
        await page.screenshot(path=str(HERE / 'word-preview-ui.png'))
        await browser.close()
    report = {'file': str(target), 'bytes': target.stat().st_size,
              'status_texts': status, 'page_errors': errors,
              'non_get_v1_requests': posts, 'failed_v1_requests': failed}
    (HERE / 'browser-result.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, ensure_ascii=False, indent=1))


asyncio.run(main())
